"""nassauTickets - Backend (etapa 3: relatórios)

API Flask para emissão de senhas, fila com regras de prioridade,
chamadas, atendimento, painel e autenticação.

Banco: SQLite (arquivo local). O esquema segue o MER em docs/mer/.
Variáveis de ambiente:
  DB_PATH            caminho do arquivo do banco (padrão: backend/nassau_tickets.db)
  EXPEDIENTE_ATIVO   "true" (padrão) valida o horário 7h-17h; "false" desativa (útil em testes)
  SECRET_KEY         chave que assina os tokens de login (defina uma própria em uso real)

Usuários criados na primeira execução (troque as senhas em uso real):
  atendente1 / atendente123  (perfil ATENDENTE)
  gestor     / gestor123     (perfil GESTOR: atende e acessa cadastros e relatórios)
"""
import os
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime
from functools import wraps

from flask import Flask, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "nassau_tickets.db"))
EXPEDIENTE_ATIVO = os.environ.get("EXPEDIENTE_ATIVO", "true").lower() == "true"
SECRET_KEY = os.environ.get("SECRET_KEY", "chave-de-desenvolvimento-troque-em-uso-real")
HORA_INICIO = 7
HORA_FIM = 17

TOKEN_VALIDADE_S = 10 * 60 * 60   # 10 horas (um expediente)
MAX_TENTATIVAS = 5                # tentativas de login erradas...
JANELA_TENTATIVAS_S = 5 * 60      # ...dentro desta janela bloqueiam o login

TIPOS = ("SP", "SG", "SE")
ESTADOS_EM_ABERTO = ("CHAMADA", "CHAMADA_NOVAMENTE", "EM_ATENDIMENTO")

USUARIOS_INICIAIS = [
    ("Atendente Padrão", "atendente1", "atendente123", "ATENDENTE"),
    ("Gestor", "gestor", "gestor123", "GESTOR"),
]

app = Flask(__name__)
app.json.ensure_ascii = False  # mantém acentos no JSON
serializador = URLSafeTimedSerializer(SECRET_KEY, salt="nassautickets-auth")
_falhas_login = {}  # login -> (quantidade, instante da primeira falha)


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


def gerar_hash(senha):
    return generate_password_hash(senha, method="pbkdf2:sha256")


def init_db():
    db = conectar()
    db.executescript(SCHEMA)
    if db.execute("SELECT COUNT(*) FROM guiche").fetchone()[0] == 0:
        db.executemany("INSERT INTO guiche (numero) VALUES (?)", [(1,), (2,), (3,)])
    for nome, login, senha, perfil in USUARIOS_INICIAIS:
        existente = db.execute(
            "SELECT senha_hash FROM usuario WHERE login = ?", (login,)
        ).fetchone()
        if existente is None:
            db.execute(
                "INSERT INTO usuario (nome, login, senha_hash, perfil, criado_em) "
                "VALUES (?, ?, ?, ?, ?)",
                (nome, login, gerar_hash(senha), perfil, datetime.now().isoformat(timespec="seconds")),
            )
        elif existente["senha_hash"] == "PROVISORIO":
            # Banco criado na etapa 1: troca a senha provisória por um hash real.
            db.execute(
                "UPDATE usuario SET senha_hash = ? WHERE login = ?", (gerar_hash(senha), login)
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


# ---------------------------------------------------------------- autenticação

def usuario_para_dict(linha):
    return {
        "id": linha["id"],
        "nome": linha["nome"],
        "login": linha["login"],
        "perfil": linha["perfil"],
    }


def exige_login(*perfis):
    """Protege a rota. Sem argumentos, qualquer usuário autenticado entra.
    Com perfis, só eles entram (ex.: exige_login("GESTOR"))."""
    permitidos = perfis or ("ATENDENTE", "GESTOR")

    def decorador(funcao):
        @wraps(funcao)
        def protegida(*args, **kwargs):
            cabecalho = request.headers.get("Authorization", "")
            if not cabecalho.startswith("Bearer "):
                raise ApiError(401, "Faça login para continuar.")
            try:
                dados = serializador.loads(cabecalho[7:], max_age=TOKEN_VALIDADE_S)
            except SignatureExpired:
                raise ApiError(401, "Sessão expirada. Faça login novamente.")
            except BadSignature:
                raise ApiError(401, "Sessão inválida. Faça login novamente.")
            usuario = get_db().execute(
                "SELECT * FROM usuario WHERE id = ? AND ativo = 1", (dados.get("id"),)
            ).fetchone()
            if usuario is None:
                raise ApiError(401, "Usuário não encontrado ou desativado.")
            if usuario["perfil"] not in permitidos:
                raise ApiError(403, "Você não tem permissão para esta ação.")
            g.usuario = usuario_para_dict(usuario)
            return funcao(*args, **kwargs)

        return protegida

    return decorador


def login_bloqueado(login):
    registro = _falhas_login.get(login)
    if registro is None:
        return False
    quantidade, inicio = registro
    if time.time() - inicio > JANELA_TENTATIVAS_S:
        del _falhas_login[login]
        return False
    return quantidade >= MAX_TENTATIVAS


def registrar_falha_login(login):
    quantidade, inicio = _falhas_login.get(login, (0, time.time()))
    _falhas_login[login] = (quantidade + 1, inicio)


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


def garantir_responsavel(db, senha_id):
    """Só o atendente que chamou a senha pode conduzi-la até o fim."""
    chamada = ultima_chamada(db, senha_id)
    if chamada is None or chamada["usuario_id"] != g.usuario["id"]:
        raise ApiError(403, "Esta senha está sendo conduzida por outro atendente.")
    return chamada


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


# ---------------------------------------------------------------- rotas públicas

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
    """Totem (cliente anônimo): emite uma senha SP, SG ou SE."""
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


# ---------------------------------------------------------------- login

@app.post("/login")
def login():
    dados = corpo_json()
    login_informado = str(dados.get("login", "")).strip().lower()
    senha_informada = str(dados.get("senha", ""))
    if not login_informado or not senha_informada:
        raise ApiError(400, "Informe usuário e senha.")
    if login_bloqueado(login_informado):
        raise ApiError(429, "Muitas tentativas incorretas. Aguarde 5 minutos e tente de novo.")

    usuario = get_db().execute(
        "SELECT * FROM usuario WHERE login = ? AND ativo = 1", (login_informado,)
    ).fetchone()
    if usuario is None or not check_password_hash(usuario["senha_hash"], senha_informada):
        registrar_falha_login(login_informado)
        raise ApiError(401, "Usuário ou senha incorretos.")

    _falhas_login.pop(login_informado, None)
    token = serializador.dumps({"id": usuario["id"]})
    return jsonify({"token": token, "usuario": usuario_para_dict(usuario)})


@app.get("/me")
@exige_login()
def quem_sou_eu():
    return jsonify(g.usuario)


# ---------------------------------------------------------------- rotas do atendente

@app.post("/chamadas/proxima")
@exige_login()
def chamar_proxima():
    """Atendente: chama a próxima senha seguindo as regras de prioridade."""
    guiche_id = corpo_json().get("guiche_id")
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
            (escolhida["id"], g.usuario["id"], guiche_id, agora_iso()),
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
@exige_login()
def chamar_novamente(senha_id):
    """Segunda (e última) chamada. O áudio deve ser precedido de 'Última chamada'."""
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        anterior = garantir_responsavel(db, senha_id)
        if senha["estado"] != "CHAMADA":
            raise ApiError(409, f"Não é possível chamar novamente uma senha no estado {senha['estado']}.")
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
@exige_login()
def nao_compareceu(senha_id):
    """Após a segunda chamada sem comparecimento, a senha é abandonada."""
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        garantir_responsavel(db, senha_id)
        if senha["estado"] != "CHAMADA_NOVAMENTE":
            raise ApiError(409, "A senha só pode ser abandonada após a segunda chamada.")
        registrar_estado(db, senha_id, "CHAMADA_NOVAMENTE", "NAO_COMPARECEU")
    return jsonify(senha_para_dict(db, senha_id))


@app.post("/senhas/<int:senha_id>/iniciar")
@exige_login()
def iniciar_atendimento(senha_id):
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        chamada = garantir_responsavel(db, senha_id)
        if senha["estado"] not in ("CHAMADA", "CHAMADA_NOVAMENTE"):
            raise ApiError(409, f"Não é possível iniciar o atendimento no estado {senha['estado']}.")
        db.execute(
            "INSERT INTO atendimento (senha_id, usuario_id, guiche_id, iniciado_em) VALUES (?, ?, ?, ?)",
            (senha_id, chamada["usuario_id"], chamada["guiche_id"], agora_iso()),
        )
        registrar_estado(db, senha_id, senha["estado"], "EM_ATENDIMENTO")
    return jsonify(senha_para_dict(db, senha_id))


@app.post("/senhas/<int:senha_id>/finalizar")
@exige_login()
def finalizar_atendimento(senha_id):
    db = get_db()
    with transacao(db):
        senha = buscar_senha(db, senha_id)
        garantir_responsavel(db, senha_id)
        if senha["estado"] != "EM_ATENDIMENTO":
            raise ApiError(409, f"Não é possível finalizar o atendimento no estado {senha['estado']}.")
        db.execute(
            "UPDATE atendimento SET finalizado_em = ? WHERE senha_id = ?", (agora_iso(), senha_id)
        )
        registrar_estado(db, senha_id, "EM_ATENDIMENTO", "ATENDIDA")
    return jsonify(senha_para_dict(db, senha_id))


# ---------------------------------------------------------------- rotas do gestor

@app.post("/expediente/encerrar")
@exige_login("GESTOR")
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


# ---------------------------------------------------------------- relatórios (gestor)

def _validar_data(texto, formato, mensagem):
    try:
        datetime.strptime(texto, formato)
    except ValueError:
        raise ApiError(400, mensagem)


def _segundos(inicio, fim):
    return (datetime.fromisoformat(fim) - datetime.fromisoformat(inicio)).total_seconds()


def _media(valores):
    return round(sum(valores) / len(valores), 1) if valores else None


def montar_relatorio(db, inicio, fim, periodo):
    linhas = db.execute(
        """SELECT s.numero, s.tipo, s.estado, s.emitida_em,
                  c1.chamada_em AS primeira_chamada, c2.chamada_em AS segunda_chamada,
                  a.iniciado_em, a.finalizado_em,
                  g.numero AS guiche, u.nome AS atendente
           FROM senha s
           LEFT JOIN chamada c1 ON c1.senha_id = s.id AND c1.numero_chamada = 1
           LEFT JOIN chamada c2 ON c2.senha_id = s.id AND c2.numero_chamada = 2
           LEFT JOIN atendimento a ON a.senha_id = s.id
           LEFT JOIN guiche g ON g.id = c1.guiche_id
           LEFT JOIN usuario u ON u.id = c1.usuario_id
           WHERE s.data_emissao BETWEEN ? AND ?
           ORDER BY s.emitida_em, s.id""",
        (inicio, fim),
    ).fetchall()

    por_tipo = {t: {"emitidas": 0, "atendidas": 0} for t in TIPOS}
    duracoes = {t: [] for t in TIPOS}
    esperas = []
    nao_compareceu = descartadas = 0
    detalhado, auditoria = [], []

    for l in linhas:
        por_tipo[l["tipo"]]["emitidas"] += 1
        if l["estado"] == "ATENDIDA":
            por_tipo[l["tipo"]]["atendidas"] += 1
        nao_compareceu += l["estado"] == "NAO_COMPARECEU"
        descartadas += l["estado"] == "DESCARTADA"
        if l["finalizado_em"]:
            duracoes[l["tipo"]].append(_segundos(l["iniciado_em"], l["finalizado_em"]))
        if l["primeira_chamada"]:
            esperas.append(_segundos(l["emitida_em"], l["primeira_chamada"]))

        # Senhas sem atendimento deixam data/hora e guichê em branco.
        detalhado.append({
            "numero": l["numero"],
            "tipo": l["tipo"],
            "estado": l["estado"],
            "emitida_em": l["emitida_em"],
            "atendimento_em": l["iniciado_em"],
            "guiche": l["guiche"] if l["iniciado_em"] else None,
        })
        if l["primeira_chamada"]:
            auditoria.append({
                "atendente": l["atendente"],
                "guiche": l["guiche"],
                "senha": l["numero"],
                "primeira_chamada": l["primeira_chamada"],
                "segunda_chamada": l["segunda_chamada"],
                "inicio_atendimento": l["iniciado_em"],
                "fim_atendimento": l["finalizado_em"],
            })

    emitidas = sum(v["emitidas"] for v in por_tipo.values())
    atendidas = sum(v["atendidas"] for v in por_tipo.values())
    todas = [d for lista in duracoes.values() for d in lista]
    return {
        "periodo": periodo,
        "resumo": {
            "emitidas": emitidas,
            "atendidas": atendidas,
            "por_tipo": por_tipo,
            "nao_compareceu": nao_compareceu,
            "descartadas": descartadas,
        },
        "desempenho": {
            "taxa_atendimento_pct": round(100 * atendidas / emitidas, 1) if emitidas else None,
            "tempo_medio_atendimento_s": _media(todas),
            "tempo_medio_atendimento_por_tipo_s": {t: _media(v) for t, v in duracoes.items()},
            "tempo_medio_espera_s": _media(esperas),
        },
        "detalhado": detalhado,
        "auditoria": auditoria,
    }


@app.get("/relatorios/diario")
@exige_login("GESTOR")
def relatorio_diario():
    data = request.args.get("data") or datetime.now().date().isoformat()
    _validar_data(data, "%Y-%m-%d", "Data inválida. Use AAAA-MM-DD.")
    return jsonify(montar_relatorio(get_db(), data, data, data))


@app.get("/relatorios/mensal")
@exige_login("GESTOR")
def relatorio_mensal():
    mes = request.args.get("mes") or datetime.now().strftime("%Y-%m")
    _validar_data(mes, "%Y-%m", "Mês inválido. Use AAAA-MM.")
    return jsonify(montar_relatorio(get_db(), f"{mes}-01", f"{mes}-31", mes))


init_db()

if __name__ == "__main__":
    app.run(debug=True)
