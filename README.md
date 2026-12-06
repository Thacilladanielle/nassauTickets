# nassauTickets

Sistema de Controle de Atendimento para um Laboratório de Análises Clínicas.

## Descrição

O nassauTickets gerencia a emissão, a fila, a chamada e o atendimento de senhas em um laboratório. O cliente retira a senha em um totem, acompanha as chamadas em um painel e é atendido em um guichê por um atendente. O gestor consulta relatórios diários e mensais, com auditoria.

## Objetivo

Organizar o atendimento do laboratório aplicando regras de prioridade, controle de estados das senhas, relatórios e auditoria, e demonstrar boas práticas de desenvolvimento Web, documentação e versionamento.

## Membros

| Nome | Matrícula | Papel |
|------|-----------|-------|
| [Thácilla Danielle] | [01906247] | Scrum Master |
| [Mariane C.dos Santos] | [01905279] | Documentador |
| [Thácilla Danielle] | [01906247] | Desenvolvedor |
| [Sofia Florêncio] | [01848678] | Testador |

### Papéis

- **Scrum Master:** cria e organiza o repositório e coordena as atividades do projeto (apenas um por grupo).
- **Documentador:** produz e organiza a documentação.
- **Desenvolvedor:** implementa e evolui o código.
- **Testador:** verifica o funcionamento, identifica problemas e valida as funcionalidades.

## Tecnologias utilizadas
- **Frontend:** React 19 (Vite)
- **Backend:** Python com Flask
- **Banco de dados:** MySQL 8.0 (acesso pela biblioteca PyMySQL)
- **Versionamento:** Git e GitHub

### Justificativa técnica
O backend foi desenvolvido em Python com Flask por ser leve, simples de organizar em rotas REST e já conhecido pelo grupo. O banco escolhido foi o MySQL 8.0, indicado pela infraestrutura do laboratório, que oferece transações e bloqueio de linha (`FOR UPDATE SKIP LOCKED`). Esses recursos garantem que dois atendentes não recebam a mesma senha quando chamam a próxima ao mesmo tempo.

## Instalação

### Banco de dados (MySQL 8.0)
1. Instale o MySQL 8.0 e crie uma senha para o usuário root.
2. Crie o banco e as tabelas:
```bash
mysql -u root -p < docs/mer/schema.sql
```

### Backend
```bash
cd backend
python -m venv venv
source venv/Scripts/activate   # Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```
Abra o arquivo `backend/.env` e preencha `DB_PASSWORD` com a senha do MySQL.

### Frontend
```bash
cd frontend
npm install
```

## Visão geral do sistema

```
 Cliente (AC)           Atendente (AA)           Gestor
     |                       |                      |
  Totem  Painel         Tela do atendente      Relatórios
     \______________________|______________________/
                   Frontend React (Vite)
                            |  HTTP/JSON (/api)
                      Backend Flask (AS)
                            |
                        Banco de dados
```

### Agentes

- **AS (Agente Sistema):** o backend. Emite senhas, aplica as regras de prioridade, registra o histórico e alimenta o painel.
- **AA (Agente Atendente):** chama o próximo cliente e realiza o atendimento no guichê.
- **AC (Agente Cliente):** retira a senha no totem e aguarda a chamada no painel. Interage de forma anônima.

### Tipos de senha

- **SP:** Senha Prioritária
- **SG:** Senha Geral
- **SE:** Senha para retirada de Exames

### Regras de negócio implementadas

- Ordem de atendimento: `[SP] → [SE|SG] → [SP] → [SE|SG]`. Depois de uma SP, tenta-se SE, depois SG, e só então SP novamente. Se uma fila estiver vazia, o sistema segue as regras com as demais.
- Numeração das senhas: `YYMMDD-PPSQ` (exemplo: `261206-SP001`), com sequência por tipo e reinício diário.
- Qualquer guichê atende qualquer tipo de senha.
- A senha tem duas chamadas. Sem comparecimento após a segunda, ela passa para `NAO_COMPARECEU` (abandonada).
- Expediente das 7h às 17h. Ao encerrar, as senhas que sobraram na fila são descartadas (`DESCARTADA`).
- O painel mostra as 5 últimas senhas chamadas e nunca a próxima.

### Estados da senha

```
EMITIDA → AGUARDANDO → CHAMADA → CHAMADA_NOVAMENTE → EM_ATENDIMENTO → ATENDIDA
```

Também é possível chegar a `NAO_COMPARECEU` (após as chamadas) e a `DESCARTADA` (senha que sobrou no fim do expediente). O banco registra cada mudança de estado em `historico_estado`.

## Funcionalidades

- Totem: emissão de senha SP, SG ou SE.
- Painel de chamadas com atualização automática e aviso quando o backend está indisponível.
- Tela do atendente: chamar próxima, chamar novamente, iniciar, finalizar e registrar não comparecimento.
- Áudio na chamada (prioridade, número e guichê). Na segunda chamada, o áudio começa com "Última chamada".
- Login com perfis de atendente e gestor.
- Relatórios diário e mensal: quantitativos gerais e por prioridade, relatório detalhado, tempos médios, indicadores de desempenho e auditoria (somente gestor).

### Concorrência

A emissão e a chamada de senhas rodam em transações exclusivas no banco. Se dois atendentes pedirem a próxima senha ao mesmo tempo, as chamadas são serializadas: cada senha é entregue a um único atendente, e um guichê não recebe duas senhas em andamento.

### Falhas do backend ou do banco

- O backend responde `503` quando o banco está indisponível.
- O painel mantém a última informação recebida e exibe um aviso. Se nunca recebeu dados, orienta o cliente a procurar a recepção.
- As telas do atendente e do totem mostram a mensagem de erro e permitem tentar de novo.

## Estrutura do repositório

```
nassauTickets/
├── backend/
├── docs/
│   ├── branding/
│   ├── mer/
│   ├── mockups/
│   ├── models/
│   │   └── uml/
│   └── requirements/
├── frontend/
├── .gitignore
├── LICENSE
└── README.md
```

## Instalação

Pré-requisitos: **Python 3**, **Node.js** (LTS) e **Git**.

### Backend

```bash
cd backend
python -m venv venv
source venv/Scripts/activate      # Windows (Git Bash). No Linux/Mac: source venv/bin/activate
pip install -r requirements.txt
```

### Frontend

```bash
cd frontend
npm install
```

## Execução

Abra dois terminais.

**Terminal 1: backend** (porta 5000)

```bash
cd backend
source venv/Scripts/activate
EXPEDIENTE_ATIVO=false python app.py
```

`EXPEDIENTE_ATIVO=false` desliga a checagem do horário de 7h às 17h para permitir testes a qualquer hora. Em uso real, omita essa variável.

**Terminal 2: frontend** (porta 5173)

```bash
cd frontend
npm run dev
```

Abra `http://localhost:5173/`.

### Telas

| Endereço | Tela | Acesso |
|----------|------|--------|
| `#totem` | Emissão de senhas | Público |
| `#painel` | Painel de chamadas | Público |
| `#atendente` | Tela do atendente | Login |
| `#relatorios` | Relatórios | Login de gestor |

### Usuários de teste

| Usuário | Senha | Perfil |
|---------|-------|--------|
| `atendente1` | `atendente123` | Atendente |
| `gestor` | `gestor123` | Gestor (também atende) |

Troque essas senhas em uso real.

### Roteiro rápido de teste

1. Em `#totem`, emita uma senha SP e uma SG.
2. Em `#atendente`, entre como `atendente1`, escolha o guichê e clique em **Chamar próxima senha** (a SP sai primeiro, com áudio).
3. Abra `#painel` e confira a chamada.
4. Clique em **Iniciar atendimento** e depois em **Finalizar atendimento**.
5. Entre como `gestor` e abra `#relatorios` para gerar o relatório do dia.

## Configuração
O backend lê as configurações do arquivo `backend/.env` (modelo em `backend/.env.example`):

| Variável | Descrição | Padrão |
|----------|-----------|--------|
| DB_HOST | Servidor do MySQL | 127.0.0.1 |
| DB_PORT | Porta do MySQL | 3306 |
| DB_USER | Usuário do MySQL | root |
| DB_PASSWORD | Senha do MySQL | (sem padrão) |
| DB_NAME | Nome do banco | nassau_tickets |
| EXPEDIENTE_ATIVO | Valida o horário de 7h às 17h | true |

O arquivo `.env` não é enviado ao GitHub.

O frontend usa um proxy do Vite: as chamadas feitas para `/api` são encaminhadas para `http://127.0.0.1:5000`. 
O arquivo do banco é criado automaticamente na primeira execução, junto com 3 guichês e os usuários de teste. Ele não vai para o GitHub (`*.db` está no `.gitignore`).

O frontend chama `/api/...`, e o Vite repassa a requisição para `http://127.0.0.1:5000` (configuração em `frontend/vite.config.js`).

## API

| Método e rota | Acesso | Função |
|---------------|--------|--------|
| `POST /senhas` | Público | Emite senha (`{"tipo": "SP"}`) |
| `GET /fila` | Público | Quantidade de senhas aguardando por tipo |
| `GET /painel` | Público | 5 últimas senhas chamadas |
| `GET /guiches` | Público | Lista de guichês |
| `GET /saude` | Público | Estado do serviço |
| `POST /login` | Público | Autentica e devolve o token |
| `GET /me` | Login | Dados do usuário logado |
| `POST /chamadas/proxima` | Login | Chama a próxima senha pela regra de prioridade |
| `POST /senhas/<id>/chamar-novamente` | Login | Segunda chamada |
| `POST /senhas/<id>/nao-compareceu` | Login | Abandona a senha após a segunda chamada |
| `POST /senhas/<id>/iniciar` | Login | Inicia o atendimento |
| `POST /senhas/<id>/finalizar` | Login | Finaliza o atendimento |
| `POST /expediente/encerrar` | Gestor | Descarta as senhas que sobraram |
| `GET /relatorios/diario?data=AAAA-MM-DD` | Gestor | Relatório do dia |
| `GET /relatorios/mensal?mes=AAAA-MM` | Gestor | Relatório do mês |

## Branches

- `main`: versão estável, recebe o merge da `dev`.
- `dev`: branch de desenvolvimento.

Os códigos são enviados primeiro para a `dev` e depois integrados à `main` por merge (Pull Request).

## Documentação

Os artefatos ficam em `docs/`:

- `docs/requirements/`: requisitos funcionais e não funcionais, regras de negócio e casos de uso.
- `docs/mer/`: modelo entidade-relacionamento e script SQL.
- `docs/models/uml/`: diagramas UML.
- `docs/mockups/`: protótipos das telas.
- `docs/branding/`: identidade visual.

## Vídeo de apresentação

O vídeo de até 1 minuto está na raiz do repositório: [nome-do-arquivo.mp4].

## Limitações e próximos passos

- O banco em execução é o SQLite. O script para MySQL 8.0 está pronto em `docs/mer/schema.sql`, e a troca de conexão é o próximo passo.
- O cadastro de usuários é feito pelo banco. Uma tela de cadastros para o gestor ainda não existe.
- O áudio usa a síntese de voz do navegador (Web Speech API) e depende da voz em português instalada no computador.

## Licença

Distribuído sob a licença MIT. Veja o arquivo `LICENSE`.
