# Modelo Entidade-Relacionamento (MER) - nassauTickets

Banco de dados: **MySQL 8.0**. O script de criação está em `schema.sql`, na mesma pasta.

## 1. Diagrama

```mermaid
erDiagram
    USUARIO ||--o{ ATENDIMENTO : realiza
    USUARIO ||--o{ CHAMADA : aciona
    GUICHE ||--o{ ATENDIMENTO : recebe
    GUICHE ||--o{ CHAMADA : indica
    SENHA ||--o{ CHAMADA : possui
    SENHA ||--o| ATENDIMENTO : gera
    SENHA ||--o{ HISTORICO_ESTADO : registra

    USUARIO {
        int id PK
        varchar nome
        varchar login UK
        varchar senha_hash
        enum perfil
        boolean ativo
        datetime criado_em
    }
    GUICHE {
        int id PK
        int numero UK
        boolean ativo
    }
    SENHA {
        int id PK
        varchar numero UK
        enum tipo
        int sequencia
        date data_emissao
        datetime emitida_em
        enum estado
    }
    CHAMADA {
        int id PK
        int senha_id FK
        int usuario_id FK
        int guiche_id FK
        tinyint numero_chamada
        datetime chamada_em
    }
    ATENDIMENTO {
        int id PK
        int senha_id FK
        int usuario_id FK
        int guiche_id FK
        datetime iniciado_em
        datetime finalizado_em
    }
    HISTORICO_ESTADO {
        int id PK
        int senha_id FK
        enum estado_anterior
        enum estado_novo
        datetime alterado_em
    }
    CONTADOR_SENHA {
        date data_ref PK
        enum tipo PK
        int ultimo_sequencial
    }
```

## 2. Dicionário de dados

### USUARIO
Atendentes e gestor. O cliente é anônimo e não é cadastrado.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | INT, PK | Identificador |
| nome | VARCHAR(100) | Nome do usuário |
| login | VARCHAR(50), único | Login de acesso |
| senha_hash | VARCHAR(255) | Hash da senha (nunca texto puro) |
| perfil | ENUM('ATENDENTE','GESTOR') | Perfil de acesso |
| ativo | BOOLEAN | Usuário ativo |
| criado_em | DATETIME | Data de cadastro |

### GUICHE
| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | INT, PK | Identificador |
| numero | INT, único | Número do guichê exibido no painel |
| ativo | BOOLEAN | Guichê em operação |

### SENHA
| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | INT, PK | Identificador |
| numero | VARCHAR(12), único | Numeração no formato `YYMMDD-PPSQ` (ex.: `260506-SP001`) |
| tipo | ENUM('SP','SG','SE') | Tipo da senha |
| sequencia | INT | Sequencial por tipo, reiniciado diariamente |
| data_emissao | DATE | Dia da emissão |
| emitida_em | DATETIME | Data e hora da emissão |
| estado | ENUM | EMITIDA, AGUARDANDO, CHAMADA, CHAMADA_NOVAMENTE, EM_ATENDIMENTO, ATENDIDA, NAO_COMPARECEU, DESCARTADA |

> O estado `DESCARTADA` cobre as senhas que sobram na fila ao fim do expediente (regra do PDF). O estado `NAO_COMPARECEU` é gravado como `NAO_COMPARECEU` (sem til) no banco, para evitar problemas de codificação. Na interface, exibir "NÃO_COMPARECEU".

### CHAMADA
Cada chamada da senha. Uma senha tem no máximo 2 chamadas.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | INT, PK | Identificador |
| senha_id | INT, FK | Senha chamada |
| usuario_id | INT, FK | Atendente que chamou |
| guiche_id | INT, FK | Guichê indicado ao cliente |
| numero_chamada | TINYINT (1 ou 2) | Primeira ou segunda chamada |
| chamada_em | DATETIME | Horário da chamada |

### ATENDIMENTO
Existe somente para senhas em que o cliente compareceu.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | INT, PK | Identificador |
| senha_id | INT, FK, único | Senha atendida |
| usuario_id | INT, FK | Atendente responsável |
| guiche_id | INT, FK | Guichê do atendimento |
| iniciado_em | DATETIME | Início do atendimento |
| finalizado_em | DATETIME, nulo | Fim do atendimento |

### HISTORICO_ESTADO
Registro de toda mudança de estado da senha (auditoria).

| Campo | Tipo | Descrição |
|-------|------|-----------|
| id | INT, PK | Identificador |
| senha_id | INT, FK | Senha |
| estado_anterior | ENUM, nulo | Estado antes da mudança |
| estado_novo | ENUM | Estado depois da mudança |
| alterado_em | DATETIME | Horário da mudança |

### CONTADOR_SENHA
Controla o sequencial diário de cada tipo de senha.

| Campo | Tipo | Descrição |
|-------|------|-----------|
| data_ref | DATE, PK | Dia de referência |
| tipo | ENUM('SP','SG','SE'), PK | Tipo da senha |
| ultimo_sequencial | INT | Último sequencial emitido no dia |

## 3. Relacionamentos

| Relacionamento | Cardinalidade | Observação |
|----------------|---------------|------------|
| SENHA - CHAMADA | 1 para N (0 a 2) | Uma senha pode ser chamada até duas vezes |
| SENHA - ATENDIMENTO | 1 para 0..1 | Só há atendimento se o cliente compareceu |
| SENHA - HISTORICO_ESTADO | 1 para N | Cada mudança de estado gera um registro |
| USUARIO - CHAMADA / ATENDIMENTO | 1 para N | Um atendente realiza várias chamadas e atendimentos |
| GUICHE - CHAMADA / ATENDIMENTO | 1 para N | Qualquer guichê atende qualquer tipo de senha |

## 4. Como o modelo atende as regras do projeto

| Regra | Como é atendida |
|-------|-----------------|
| Numeração `YYMMDD-PPSQ` com reinício diário | Tabela `CONTADOR_SENHA` com chave (data, tipo); o campo `numero` é único |
| Máquina de estados | Campo `estado` em `SENHA` e histórico em `HISTORICO_ESTADO` |
| Duas chamadas e abandono | Tabela `CHAMADA` com `numero_chamada` (1 ou 2) e estado `NAO_COMPARECEU` |
| Painel com as 5 últimas senhas | Consulta em `CHAMADA` ordenada por `chamada_em` decrescente, limitada a 5 |
| Relatório detalhado | `SENHA` + `ATENDIMENTO` + `GUICHE`; campos de atendimento em branco quando não há atendimento |
| Relatório de auditoria | `CHAMADA` (1ª e 2ª chamada) + `ATENDIMENTO` (início e fim) + `USUARIO` + `GUICHE` |
| Relatório de TM | Média de `finalizado_em - iniciado_em` em `ATENDIMENTO`, agrupada por `tipo` da senha |
| Concorrência entre atendentes | Seleção da próxima senha em transação com `SELECT ... FOR UPDATE SKIP LOCKED` (MySQL 8.0) |
| Perfis e login | `USUARIO.perfil` (ATENDENTE ou GESTOR); a regra de um único gestor é validada no backend |
| LGPD | Nenhum dado pessoal do cliente é armazenado |
