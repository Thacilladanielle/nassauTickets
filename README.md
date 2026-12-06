# nassauTickets

Sistema de Controle de Atendimento para um Laboratório de Análises Clínicas.

## Descrição
O nassauTickets gerencia a emissão, a fila, a chamada e o atendimento de senhas em um laboratório. O cliente retira a senha em um totem, acompanha as chamadas em um painel e é atendido em um guichê por um atendente.

## Objetivo
Organizar o atendimento do laboratório, aplicando regras de prioridade, controle de estados das senhas, relatórios e auditoria, e demonstrar boas práticas de desenvolvimento Web, documentação e versionamento.

## Membros

| Nome | Matrícula | Papel |
|------|-----------|-------|
| [Thácilla Danielle] | [01906247] | Scrum Master |
| [Mariane C. dos Santos] | [01905279] | Documentador |
| [Thácilla Danielle] | [01906247] | Desenvolvedor |
| [Sofia Florêncio] | [01848678] | Testador |

### Papéis
- **Scrum Master:** cria e organiza o repositório e coordena as atividades do projeto (apenas um por grupo).
- **Documentador:** produz e organiza a documentação.
- **Desenvolvedor:** implementa e evolui o código.
- **Testador:** verifica o funcionamento, identifica problemas e valida as funcionalidades.

## Tecnologias utilizadas
- **Frontend:** React 19 (Vite)
- **Backend:** [Python 3.14 com Flask]
- **Banco de dados:** MySQL 8.0
- **Versionamento:** Git e GitHub

### Justificativa técnica do backend
[Explique em 2 ou 3 frases por que o grupo escolheu essa tecnologia. Ex.: o grupo já tem experiência com Python e Flask, a API é simples de organizar em rotas REST e integra bem com MySQL.]

## Visão geral do sistema

### Agentes
- **AS (Agente Sistema):** executa as ações do sistema, emite senhas e atualiza o painel.
- **AA (Agente Atendente):** chama o próximo cliente e realiza o atendimento no guichê.
- **AC (Agente Cliente):** retira a senha no totem e aguarda a chamada no painel.

### Tipos de senha
- **SP:** Senha Prioritária
- **SG:** Senha Geral
- **SE:** Senha para retirada de Exames

### Regras principais
- Ordem de atendimento: `[SP] → [SE|SG] → [SP] → [SE|SG]`
- Numeração das senhas: `YYMMDD-PPSQ`
- Expediente: das 7h às
