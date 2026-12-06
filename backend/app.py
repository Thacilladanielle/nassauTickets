"""nassauTickets - Backend (etapa 2: MySQL)

API Flask para emissão de senhas, fila com regras de prioridade,
chamadas, atendimento e painel. Banco: MySQL 8.0 (esquema em docs/mer/schema.sql).

Configuração (variáveis de ambiente ou arquivo backend/.env):
  DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
  EXPEDIENTE_ATIVO   "true" (padrão) valida o horário 7h-17h; "false" desativa (útil em testes)
"""
import os
from contextlib import contextmanager
from datetime import datetime

import pymysql
import pymysql.cursors
from flask import Flask, g, jsonify, request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def carregar_env():
    """Lê backend/.env (CHAVE=valor) sem sobrescrever variáveis já definidas."""
    caminho = os.path.join(BASE_DIR, ".env")
    if not os.path.exists(caminho):
        return
    with open(caminho, encoding="utf-8") as arquivo:
        for linha in arquivo:
            linha = linha.strip()
            if not linha or linha.startswith("#") or "=" not in linha:
                continue
            chave, _, valor = linha.partition("=")
            os.environ.setdefault(chave.strip(), valor.strip().strip('"').strip("'"))


carregar_env()

DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
DB_PORT = int(os.environ.get("DB_PORT", "3306"))
DB_USER = os.environ.get("DB_USER", "root")
DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
DB_NAME = os.environ.get("DB_NAME", "nassau_tickets")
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


@app.errorhandler(pymysql.MySQLError)
def tratar_erro_banco(e):
    app.logger.error("Erro no banco de dados: %s", e)
    return jsonify({"erro": "Banco de dados indisponível. Tente novamente em instantes."}), 503


# ---------------------------------------------------------------- banco

_inicializado = False


def conectar():
    return pymysql.connect(
        host=DB_HOST,
        port=DB_PORT,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
        autocommit=True,
        connect_timeout=5,
    )


def executar(db, sql, params=()):
    cur = db.cursor()
    cur.execute(sql, params)
    return cur


def garantir_inicializacao(db):
    """Cria a tabela de controle e os dados iniciais, se ainda não existirem.
    As demais tabelas vêm de docs/mer/schema.sql."""
    global _inicializado
    if _inicializado:
        return
    executar(
        db,
        """CREATE TABLE IF NOT EXISTS controle (
             chave VARCHAR(50) PRIMARY KEY,
             valor VARCHAR(100) NOT NULL
           )""",
    )
    executar(db, "INSERT IGNORE INTO controle (chave, valor) VALUES ('ultimo_tipo', '')")
    if executar(db, "SELECT COUNT(*) AS total FROM guiche").fetchone()["total"] == 0:
        executar(db, "INSERT INTO guiche (numero) VALUES (1), (2), (3)")
    if executar(db, "SELECT COUNT(*) AS total FROM usuario").fetchone()["total"] == 0:
        # Usuário provisório; o login real (com hash) será feito na etapa de autenticação.
        executar(
            db,
            "INSERT INTO usuario (nome, login, senha_hash, perfil) "
            "VALUES ('Atendente Padrão', 'atendente1', 'PROVISORIO', 'ATENDENTE')",
        )
    _inicializado = True


def get_db():
    if "db" not in g:
        g.db = conectar()
        garantir_inicializacao(g.db)
    return g.db


@app.teardown_appcontext
def fechar_db(_erro):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transacao(db):
    """Transação: junto com os bloqueios de linha (FOR UPDATE), serializa
    operações concorrentes, como dois atendentes chamando a próxima senha."""
    db.begin()
    try:
        yield
        db.commit()
    except Exception:
        db.rollback()
        raise


# ---------------------------------------------------------------- utilidades

def agora():
    return datetime.now().replace(microsecond=0)


def dentro_do_expediente():
    if not EXPEDIENTE_ATIVO:
        return True
    return HORA_INICIO <= datetime.now().hour < HORA_FIM


def corpo_json():
    return request.get_json(silent=True) or {}


def registrar_estado(db, senha_id, anterior, novo):
    executar(
        db,
        "INSERT INTO historico_estado (senha_id, estado_anterior, estado_novo, alterado_em) "
        "VALUES (%s, %s, %s, %s)",
        (senha_id, anterior, novo, agora()),
    )
    executar(db, "UPDATE senha SET estado = %s WHERE id = %s", (novo, senha_id))


def buscar_senha(db, senha_id, travar=False):
    sufixo = " FOR UPDATE" if travar else ""
    senha = executar(db, "SELECT * FROM senha WHERE id = %s" + sufixo, (senha_id,)).fetchone()
    if senha is None:
        raise ApiError(404, "Senha não encontrada.")
    return senha


def ultima_chamada(db, senha_id):
    return executar(
        db, "SELECT * FROM chamada WHERE senha_id = %s ORDER BY id DESC LIMIT 1", (senha_id,)
    ).fetchone()


def senha_para_dict(db, senha_id):
    s = buscar_senha(db, senha_id)
    return {
        "id": s["id"],
        "numero": s["numero"],
        "tipo": s["tipo"],
        "estado": s["estado"],
        "emitida_em": s["emitida_em"].isoformat(timespec="seconds"),
    }


def guiche_ocupado(db, guiche_id):
    marcas = ",".join(["%s"] * len(ESTADOS_EM_ABERTO))
    linha = executar(
        db,
        f"""SELECT 1 AS ocupado FROM senha s
            WHERE s.estado IN ({marcas})
              AND (SELECT c.guiche_id FROM chamada c
                   WHERE c.senha_id = s.id ORDER BY c.id DESC LIMIT 1) = %s
            LIMIT 1""",
        (*ESTADOS_EM_ABERTO, guiche_id),
    ).fetchone()
    return linha is not None


def ordem_de_prioridade(db, hoje):
    """Regra [SP] -> [SE|SG] -> [SP] -> [SE|SG].

    Se a última senha chamada foi SP, a próxima tenta SE e depois SG, e só
    então SP (caso não haja outras). Caso contrário, tenta SP primeiro.
    A linha de controle é bloqueada (FOR UPDATE), o que serializa chamadas
    simultâneas de vários atendentes.
    """
    linha = executar(
        db, "SELECT valor FROM controle WHERE chave = 'ultimo_tipo' FOR UPDATE"
    ).fetchone()
    ultimo = None
    if linha is not None:
        data, _, tipo = linha["valor"].partition("|")
        if data == hoje.isoformat():
            ultimo = tipo
    if ultimo == "SP":
        return ["SE", "SG", "SP"]
    return ["SP", "SE", "SG"]


# ---------------------------------------------------------------- rotas

@app.get("/saude")
def saude():
    executar(get_db(), "SELECT 1")
    return jsonify({"status": "ok", "expediente": dentro_do_expediente()})


@app.get("/guiches")
def listar_guiches():
    linhas = executar(
        get_db(), "SELECT id, numero FROM guiche WHERE ativo = 1 ORDER BY numero"
    ).fetchall()
    return jsonify(linhas)


@app.post("/senhas")
def emitir_senha():
    """Totem: emite uma senha SP, SG ou SE."""
    tipo = str(corpo_json().get("tipo", "")).upper()
    if tipo not in TIPOS:
        raise ApiError(400, "Tipo inválido. Use SP, SG ou SE.")
    if not dentro_do_expediente():
        raise ApiError(403, "Fora do expediente (7h às 17h).")

    db = get_db()
    momento = agora()
    hoje = momento.date()
    with transacao(db):
        executar(
            db,
            "INSERT INTO contador_senha (data_ref, tipo, ultimo_sequencial) VALUES (%s, %s, 1) "
            "ON DUPLICATE KEY UPDATE ultimo_sequencial = ultimo_sequencial + 1",
            (hoje, tipo),
        )
        sequencia = executar(
            db,
            "SELECT ultimo_sequencial FROM contador_senha WHERE data_ref = %s AND tipo = %s",
            (hoje, tipo),
        ).fetchone()["ultimo_sequencial"]
        numero = f"{momento.strftime('%y%m%d')}-{tipo}{sequencia:03d}"
        cur = executar(
            db,
            "INSERT INTO senha (numero, tipo, sequencia, data_emissao, emitida_em, estado) "
            "VALUES (%s, %s, %s, %s, %s, 'EMITIDA')",
            (numero, tipo, sequencia, hoje, momento),
        )
        senha_id = cur.lastrowid
        registrar_estado(db, senha_id, None, "EMITIDA")
        registrar_estado(db, senha_id, "EMITIDA", "AGUARDANDO")
    return jsonify(senha_para_dict(db, senha_id)), 201


@app.get("/fila")
def ver_fila():
    """Quantidade de senhas aguardando por tipo (não revela a próxima senha)."""
    hoje = datetime.now().date()
    linhas = executar(
        get_db(),
        "SELECT tipo, COUNT(*) AS total FROM senha "
        "WHERE data_emissao = %s AND estado = 'AGUARDANDO' GROUP BY tipo",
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
    hoje = datetime.now().date()
    with transacao(db):
        guiche = executar(
            db, "SELECT * FROM guiche WHERE id = %s AND ativo = 1", (guiche_id,)
        ).fetchone()
        if guiche is None:
            raise ApiError(404, "Guichê não encontrado.")

        # Bloqueia a linha de controle primeiro: a partir daqui, só um atendente
        # por vez escolhe a próxima senha.
        ordem = ordem_de_prioridade(db, hoje)

        if guiche_ocupado(db, guiche_id):
            raise ApiError(409, "Este guichê já possui uma senha em andamento.")

        escolhida = None
        for tipo in ordem:
            escolhida = executar(
                db,
                "SELECT * FROM senha WHERE data_emissao = %s AND estado = 'AGUARDANDO' "
                "AND tipo = %s ORDER BY sequencia LIMIT 1 FOR UPDATE SKIP LOCKED",
                (hoje, tipo),
            ).fetchone()
            if escolhida is not None:
                break
        if escolhida is None:
            raise ApiError(404, "Não há senhas aguardando.")

        registrar_estado(db, escolhida["id"], "AGUARDANDO", "CHAMADA")
        executar(
            db,
            "INSERT INTO chamada (senha_id, usuario_id, guiche_id, numero_chamada, chamada_em) "
            "VALUES (%s, %s, %s, 1, %s)",
            (escolhida["id"], usuario_id, guiche_id, agora()),
        )
        executar(
            db,
            "UPDATE controle SET valor = %s WHERE chave = 'ultimo_tipo'",
            (f"{hoje.isoformat()}|{escolhida['tipo']}",),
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
        senha = buscar_senha(db, senha_id, travar=True)
        if senha["estado"] != "CHAMADA":
            raise ApiError(409, f"Não é possível chamar novamente uma senha no estado {senha['estado']}.")
        anterior = ultima_chamada(db, senha_id)
        registrar_estado(db, senha_id, "CHAMADA", "CHAMADA_NOVAMENTE")
        executar(
            db,
            "INSERT INTO chamada (senha_id, usuario_id, guiche_id, numero_chamada, chamada_em) "
            "VALUES (%s, %s, %s, 2, %s)",
            (senha_id, anterior["usuario_id"], anterior["guiche_id"], agora()),
        )
        guiche = executar(
            db, "SELECT numero FROM guiche WHERE id = %s", (anterior["guiche_id"],)
        ).fetchone()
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
        senha = buscar_senha(db, senha_id, travar=True)
        if senha["estado"] != "CHAMADA_NOVAMENTE":
            raise ApiError(409, "A senha só pode ser abandonada após a segunda chamada.")
        registrar_estado(db, senha_id, "CHAMADA_NOVAMENTE", "NAO_COMPARECEU")
    return jsonify(senha_para_dict(db, senha_id))


@app.post("/senhas/<int:senha_id>/iniciar")
def iniciar_atendimento(senha_id):
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id, travar=True)
        if senha["estado"] not in ("CHAMADA", "CHAMADA_NOVAMENTE"):
            raise ApiError(409, f"Não é possível iniciar o atendimento no estado {senha['estado']}.")
        chamada = ultima_chamada(db, senha_id)
        executar(
            db,
            "INSERT INTO atendimento (senha_id, usuario_id, guiche_id, iniciado_em) "
            "VALUES (%s, %s, %s, %s)",
            (senha_id, chamada["usuario_id"], chamada["guiche_id"], agora()),
        )
        registrar_estado(db, senha_id, senha["estado"], "EM_ATENDIMENTO")
    return jsonify(senha_para_dict(db, senha_id))


@app.post("/senhas/<int:senha_id>/finalizar")
def finalizar_atendimento(senha_id):
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id, travar=True)
        if senha["estado"] != "EM_ATENDIMENTO":
            raise ApiError(409, f"Não é possível finalizar o atendimento no estado {senha['estado']}.")
        executar(
            db, "UPDATE atendimento SET finalizado_em = %s WHERE senha_id = %s", (agora(), senha_id)
        )
        registrar_estado(db, senha_id, "EM_ATENDIMENTO", "ATENDIDA")
    return jsonify(senha_para_dict(db, senha_id))


@app.get("/painel")
def painel():
    """As 5 últimas senhas chamadas. Nunca exibe a próxima senha."""
    linhas = executar(
        get_db(),
        """SELECT s.id AS senha_id, s.numero, s.tipo, g.numero AS guiche,
                  c.numero_chamada, c.chamada_em
           FROM chamada c
           JOIN senha s ON s.id = c.senha_id
           JOIN guiche g ON g.id = c.guiche_id
           WHERE c.id IN (SELECT MAX(id) FROM chamada GROUP BY senha_id)
           ORDER BY c.id DESC
           LIMIT 5""",
    ).fetchall()
    for l in linhas:
        l["chamada_em"] = l["chamada_em"].isoformat(timespec="seconds")
    return jsonify({"ultimas": linhas})


@app.post("/expediente/encerrar")
def encerrar_expediente():
    """Descarta as senhas que sobraram na fila. Atendimentos em andamento
    continuam e devem ser finalizados pelo atendente."""
    db = get_db()
    hoje = datetime.now().date()
    with transacao(db):
        restantes = executar(
            db,
            "SELECT id FROM senha WHERE data_emissao = %s AND estado = 'AGUARDANDO' FOR UPDATE",
            (hoje,),
        ).fetchall()
        for r in restantes:
            registrar_estado(db, r["id"], "AGUARDANDO", "DESCARTADA")
    return jsonify({"descartadas": len(restantes)})


if __name__ == "__main__":
    app.run(debug=True)
