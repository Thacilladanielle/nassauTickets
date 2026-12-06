"""nassauTickets - Backend (etapa 1)

API Flask para emissão de senhas, fila com regras de prioridade,
chamadas, atendimento e painel.

Banco: SQLite (arquivo local). O esquema segue o MER em docs/mer/.
Variáveis de ambiente:
  DB_PATH            caminho do arquivo do banco (padrão: backend/nassau_tickets.db)
  EXPEDIENTE_ATIVO   "true" (padrão) valida o horário 7h-17h; "false" desativa (útil em testes)
"""
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from flask import Flask, g, jsonify, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "nassau_tickets.db"))
EXPEDIENTE_ATIVO = os.environ.get("EXPEDIENTE_ATIVO", "true").lower() == "true"
HORA_INICIO = 7
HORA_FIM = 17

TIPOS = ("SP", "SG", "SE")
ESTADOS_EM_ABERTO = ("CHAMADA", "CHAMADA_NOVAMENTE", "EM_ATENDIMENTO")

app = Flask(__name__)
app.json.ensure_ascii = False  # mantém acentos no JSON


# ---------------------------------------------------------------- erros

class ApiError(Exception):
    def __init__(self, status, mensagem):
        super().__init__(mensagem)
        self.status = status
        self.mensagem = mensagem


@app.errorhandler(ApiError)
def tratar_api_error(e):
    return jsonify({"erro": e.mensagem}), e.status


@app.errorhandler(sqlite3.Error)
def tratar_erro_banco(e):
    return jsonify({"erro": "Banco de dados indisponível. Tente novamente em instantes."}), 503


# ---------------------------------------------------------------- banco

SCHEMA = """
CREATE TABLE IF NOT EXISTS usuario (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  nome TEXT NOT NULL,
  login TEXT NOT NULL UNIQUE,
  senha_hash TEXT NOT NULL,
  perfil TEXT NOT NULL DEFAULT 'ATENDENTE' CHECK (perfil IN ('ATENDENTE','GESTOR')),
  ativo INTEGER NOT NULL DEFAULT 1,
  criado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS guiche (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  numero INTEGER NOT NULL UNIQUE,
  ativo INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS senha (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  numero TEXT NOT NULL UNIQUE,
  tipo TEXT NOT NULL CHECK (tipo IN ('SP','SG','SE')),
  sequencia INTEGER NOT NULL,
  data_emissao TEXT NOT NULL,
  emitida_em TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'EMITIDA',
  UNIQUE (data_emissao, tipo, sequencia)
);
CREATE TABLE IF NOT EXISTS contador_senha (
  data_ref TEXT NOT NULL,
  tipo TEXT NOT NULL,
  ultimo_sequencial INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (data_ref, tipo)
);
CREATE TABLE IF NOT EXISTS chamada (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  senha_id INTEGER NOT NULL REFERENCES senha(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  guiche_id INTEGER NOT NULL REFERENCES guiche(id),
  numero_chamada INTEGER NOT NULL CHECK (numero_chamada IN (1,2)),
  chamada_em TEXT NOT NULL,
  UNIQUE (senha_id, numero_chamada)
);
CREATE TABLE IF NOT EXISTS atendimento (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  senha_id INTEGER NOT NULL UNIQUE REFERENCES senha(id),
  usuario_id INTEGER NOT NULL REFERENCES usuario(id),
  guiche_id INTEGER NOT NULL REFERENCES guiche(id),
  iniciado_em TEXT NOT NULL,
  finalizado_em TEXT
);
CREATE TABLE IF NOT EXISTS historico_estado (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  senha_id INTEGER NOT NULL REFERENCES senha(id),
  estado_anterior TEXT,
  estado_novo TEXT NOT NULL,
  alterado_em TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS controle (
  chave TEXT PRIMARY KEY,
  valor TEXT NOT NULL
);
"""


def conectar():
    db = sqlite3.connect(DB_PATH, timeout=10, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    db = conectar()
    db.executescript(SCHEMA)
    if db.execute("SELECT COUNT(*) FROM guiche").fetchone()[0] == 0:
        db.executemany("INSERT INTO guiche (numero) VALUES (?)", [(1,), (2,), (3,)])
    if db.execute("SELECT COUNT(*) FROM usuario").fetchone()[0] == 0:
        # Usuário provisório; o login real (com hash) será feito na etapa 2.
        db.execute(
            "INSERT INTO usuario (nome, login, senha_hash, perfil, criado_em) "
            "VALUES ('Atendente Padrão', 'atendente1', 'PROVISORIO', 'ATENDENTE', ?)",
            (datetime.now().isoformat(timespec="seconds"),),
        )
    db.close()


def get_db():
    if "db" not in g:
        g.db = conectar()
    return g.db


@app.teardown_appcontext
def fechar_db(_erro):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transacao(db):
    """Transação exclusiva: serializa operações concorrentes (ex.: dois
    atendentes chamando a próxima senha ao mesmo tempo)."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
        db.execute("COMMIT")
    except Exception:
        db.execute("ROLLBACK")
        raise


# ---------------------------------------------------------------- utilidades

def agora_iso():
    return datetime.now().isoformat(timespec="seconds")


def dentro_do_expediente():
    if not EXPEDIENTE_ATIVO:
        return True
    return HORA_INICIO <= datetime.now().hour < HORA_FIM


def corpo_json():
    return request.get_json(silent=True) or {}


def registrar_estado(db, senha_id, anterior, novo):
    db.execute(
        "INSERT INTO historico_estado (senha_id, estado_anterior, estado_novo, alterado_em) "
        "VALUES (?, ?, ?, ?)",
        (senha_id, anterior, novo, agora_iso()),
    )
    db.execute("UPDATE senha SET estado = ? WHERE id = ?", (novo, senha_id))


def buscar_senha(db, senha_id):
    senha = db.execute("SELECT * FROM senha WHERE id = ?", (senha_id,)).fetchone()
    if senha is None:
        raise ApiError(404, "Senha não encontrada.")
    return senha


def ultima_chamada(db, senha_id):
    return db.execute(
        "SELECT * FROM chamada WHERE senha_id = ? ORDER BY id DESC LIMIT 1", (senha_id,)
    ).fetchone()


def senha_para_dict(db, senha_id):
    s = buscar_senha(db, senha_id)
    return {
        "id": s["id"],
        "numero": s["numero"],
        "tipo": s["tipo"],
        "estado": s["estado"],
        "emitida_em": s["emitida_em"],
    }


def guiche_ocupado(db, guiche_id):
    marcas = ",".join("?" for _ in ESTADOS_EM_ABERTO)
    row = db.execute(
        f"""SELECT 1 FROM senha s
            WHERE s.estado IN ({marcas})
              AND (SELECT guiche_id FROM chamada
                   WHERE senha_id = s.id ORDER BY id DESC LIMIT 1) = ?""",
        (*ESTADOS_EM_ABERTO, guiche_id),
    ).fetchone()
    return row is not None


def ordem_de_prioridade(db, hoje):
    """Regra [SP] -> [SE|SG] -> [SP] -> [SE|SG].

    Se a última senha chamada foi SP, a próxima tenta SE e depois SG, e só
    então SP (caso não haja outras). Caso contrário, tenta SP primeiro.
    """
    row = db.execute("SELECT valor FROM controle WHERE chave = 'ultimo_tipo'").fetchone()
    ultimo = None
    if row is not None:
        data, _, tipo = row["valor"].partition("|")
        if data == hoje:
            ultimo = tipo
    if ultimo == "SP":
        return ["SE", "SG", "SP"]
    return ["SP", "SE", "SG"]


# ---------------------------------------------------------------- rotas

@app.get("/saude")
def saude():
    get_db().execute("SELECT 1")
    return jsonify({"status": "ok", "expediente": dentro_do_expediente()})


@app.get("/guiches")
def listar_guiches():
    linhas = get_db().execute("SELECT id, numero FROM guiche WHERE ativo = 1 ORDER BY numero")
    return jsonify([dict(l) for l in linhas])


@app.post("/senhas")
def emitir_senha():
    """Totem: emite uma senha SP, SG ou SE."""
    tipo = str(corpo_json().get("tipo", "")).upper()
    if tipo not in TIPOS:
        raise ApiError(400, "Tipo inválido. Use SP, SG ou SE.")
    if not dentro_do_expediente():
        raise ApiError(403, "Fora do expediente (7h às 17h).")

    db = get_db()
    agora = datetime.now()
    hoje = agora.date().isoformat()
    with transacao(db):
        db.execute(
            "INSERT OR IGNORE INTO contador_senha (data_ref, tipo, ultimo_sequencial) VALUES (?, ?, 0)",
            (hoje, tipo),
        )
        db.execute(
            "UPDATE contador_senha SET ultimo_sequencial = ultimo_sequencial + 1 "
            "WHERE data_ref = ? AND tipo = ?",
            (hoje, tipo),
        )
        sequencia = db.execute(
            "SELECT ultimo_sequencial FROM contador_senha WHERE data_ref = ? AND tipo = ?",
            (hoje, tipo),
        ).fetchone()[0]
        numero = f"{agora.strftime('%y%m%d')}-{tipo}{sequencia:03d}"
        cur = db.execute(
            "INSERT INTO senha (numero, tipo, sequencia, data_emissao, emitida_em, estado) "
            "VALUES (?, ?, ?, ?, ?, 'EMITIDA')",
            (numero, tipo, sequencia, hoje, agora_iso()),
        )
        senha_id = cur.lastrowid
        registrar_estado(db, senha_id, None, "EMITIDA")
        registrar_estado(db, senha_id, "EMITIDA", "AGUARDANDO")
    return jsonify(senha_para_dict(db, senha_id)), 201


@app.get("/fila")
def ver_fila():
    """Quantidade de senhas aguardando por tipo (não revela a próxima senha)."""
    hoje = datetime.now().date().isoformat()
    linhas = get_db().execute(
        "SELECT tipo, COUNT(*) AS total FROM senha "
        "WHERE data_emissao = ? AND estado = 'AGUARDANDO' GROUP BY tipo",
        (hoje,),
    ).fetchall()
    contagem = {t: 0 for t in TIPOS}
    for l in linhas:
        contagem[l["tipo"]] = l["total"]
    return jsonify({"aguardando": contagem, "total": sum(contagem.values())})


@app.post("/chamadas/proxima")
def chamar_proxima():
    """Atendente: chama a próxima senha seguindo as regras de prioridade."""
    dados = corpo_json()
    guiche_id = dados.get("guiche_id")
    usuario_id = dados.get("usuario_id", 1)
    if not guiche_id:
        raise ApiError(400, "Informe o guiche_id.")
    if not dentro_do_expediente():
        raise ApiError(403, "Fora do expediente (7h às 17h).")

    db = get_db()
    hoje = datetime.now().date().isoformat()
    with transacao(db):
        guiche = db.execute(
            "SELECT * FROM guiche WHERE id = ? AND ativo = 1", (guiche_id,)
        ).fetchone()
        if guiche is None:
            raise ApiError(404, "Guichê não encontrado.")
        if guiche_ocupado(db, guiche_id):
            raise ApiError(409, "Este guichê já possui uma senha em andamento.")

        escolhida = None
        for tipo in ordem_de_prioridade(db, hoje):
            escolhida = db.execute(
                "SELECT * FROM senha WHERE data_emissao = ? AND estado = 'AGUARDANDO' "
                "AND tipo = ? ORDER BY sequencia LIMIT 1",
                (hoje, tipo),
            ).fetchone()
            if escolhida is not None:
                break
        if escolhida is None:
            raise ApiError(404, "Não há senhas aguardando.")

        registrar_estado(db, escolhida["id"], "AGUARDANDO", "CHAMADA")
        db.execute(
            "INSERT INTO chamada (senha_id, usuario_id, guiche_id, numero_chamada, chamada_em) "
            "VALUES (?, ?, ?, 1, ?)",
            (escolhida["id"], usuario_id, guiche_id, agora_iso()),
        )
        db.execute(
            "INSERT INTO controle (chave, valor) VALUES ('ultimo_tipo', ?) "
            "ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor",
            (f"{hoje}|{escolhida['tipo']}",),
        )
        resposta = {
            **senha_para_dict(db, escolhida["id"]),
            "guiche": guiche["numero"],
            "numero_chamada": 1,
            "ultima_chamada": False,
        }
    return jsonify(resposta), 201


@app.post("/senhas/<int:senha_id>/chamar-novamente")
def chamar_novamente(senha_id):
    """Segunda (e última) chamada. O áudio deve ser precedido de 'Última chamada'."""
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        if senha["estado"] != "CHAMADA":
            raise ApiError(409, f"Não é possível chamar novamente uma senha no estado {senha['estado']}.")
        anterior = ultima_chamada(db, senha_id)
        registrar_estado(db, senha_id, "CHAMADA", "CHAMADA_NOVAMENTE")
        db.execute(
            "INSERT INTO chamada (senha_id, usuario_id, guiche_id, numero_chamada, chamada_em) "
            "VALUES (?, ?, ?, 2, ?)",
            (senha_id, anterior["usuario_id"], anterior["guiche_id"], agora_iso()),
        )
        guiche = db.execute("SELECT numero FROM guiche WHERE id = ?", (anterior["guiche_id"],)).fetchone()
        resposta = {
            **senha_para_dict(db, senha_id),
            "guiche": guiche["numero"],
            "numero_chamada": 2,
            "ultima_chamada": True,
        }
    return jsonify(resposta)


@app.post("/senhas/<int:senha_id>/nao-compareceu")
def nao_compareceu(senha_id):
    """Após a segunda chamada sem comparecimento, a senha é abandonada."""
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        if senha["estado"] != "CHAMADA_NOVAMENTE":
            raise ApiError(409, "A senha só pode ser abandonada após a segunda chamada.")
        registrar_estado(db, senha_id, "CHAMADA_NOVAMENTE", "NAO_COMPARECEU")
    return jsonify(senha_para_dict(db, senha_id))


@app.post("/senhas/<int:senha_id>/iniciar")
def iniciar_atendimento(senha_id):
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        if senha["estado"] not in ("CHAMADA", "CHAMADA_NOVAMENTE"):
            raise ApiError(409, f"Não é possível iniciar o atendimento no estado {senha['estado']}.")
        chamada = ultima_chamada(db, senha_id)
        db.execute(
            "INSERT INTO atendimento (senha_id, usuario_id, guiche_id, iniciado_em) VALUES (?, ?, ?, ?)",
            (senha_id, chamada["usuario_id"], chamada["guiche_id"], agora_iso()),
        )
        registrar_estado(db, senha_id, senha["estado"], "EM_ATENDIMENTO")
    return jsonify(senha_para_dict(db, senha_id))


@app.post("/senhas/<int:senha_id>/finalizar")
def finalizar_atendimento(senha_id):
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        if senha["estado"] != "EM_ATENDIMENTO":
            raise ApiError(409, f"Não é possível finalizar o atendimento no estado {senha['estado']}.")
        db.execute(
            "UPDATE atendimento SET finalizado_em = ? WHERE senha_id = ?", (agora_iso(), senha_id)
        )
        registrar_estado(db, senha_id, "EM_ATENDIMENTO", "ATENDIDA")
    return jsonify(senha_para_dict(db, senha_id))


@app.get("/painel")
def painel():
    """As 5 últimas senhas chamadas. Nunca exibe a próxima senha."""
    linhas = get_db().execute(
        """SELECT s.id AS senha_id, s.numero, s.tipo, g.numero AS guiche,
                  c.numero_chamada, c.chamada_em
           FROM chamada c
           JOIN senha s ON s.id = c.senha_id
           JOIN guiche g ON g.id = c.guiche_id
           WHERE c.id IN (SELECT MAX(id) FROM chamada GROUP BY senha_id)
           ORDER BY c.id DESC
           LIMIT 5"""
    ).fetchall()
    return jsonify({"ultimas": [dict(l) for l in linhas]})


@app.post("/expediente/encerrar")
def encerrar_expediente():
    """Descarta as senhas que sobraram na fila. Atendimentos em andamento
    continuam e devem ser finalizados pelo atendente."""
    db = get_db()
    hoje = datetime.now().date().isoformat()
    with transacao(db):
        restantes = db.execute(
            "SELECT id FROM senha WHERE data_emissao = ? AND estado = 'AGUARDANDO'", (hoje,)
        ).fetchall()
        for r in restantes:
            registrar_estado(db, r["id"], "AGUARDANDO", "DESCARTADA")
    return jsonify({"descartadas": len(restantes)})


init_db()

if __name__ == "__main__":
    app.run(debug=True)
