# Requisitos do Sistema nassauTickets

Sistema de Controle de Atendimento para um Laboratório de Análises Clínicas.

> Documento elaborado com base na especificação "Sistema para controle de atendimento" e na atividade do projeto nassauTickets.

## 1. Introdução

### 1.1 Objetivo
Controlar a emissão, a fila, a chamada e o atendimento de senhas em um laboratório de análises clínicas, aplicando regras de priorização, controle de estados, relatórios e auditoria.

### 1.2 Agentes
| Sigla | Agente | Descrição |
|-------|--------|-----------|
| AS | Agente Sistema | Executa as ações do sistema, comunica-se com o banco de dados, emite senhas, atualiza o painel e responde aos comandos dos demais agentes. |
| AA | Agente Atendente | Chama o próximo cliente e realiza o atendimento no guichê. Um único AA possui também o perfil de gestor. |
| AC | Agente Cliente | Emite a senha no totem de forma anônima e aguarda a chamada no painel. |

### 1.3 Tipos de senha
| Sigla | Tipo | Prioridade | Tempo médio de atendimento (TM) |
|-------|------|------------|---------------------------------|
| SP | Senha Prioritária | Maior | 15 min, variando aleatoriamente 5 min para mais ou para menos (10 a 20 min) |
| SE | Senha para retirada de Exames | Operacional especial | 1 min em 95% dos atendimentos e 5 min em 5% |
| SG | Senha Geral | Menor | 5 min, variando 3 min para mais ou para menos (2 a 8 min) |

### 1.4 Perfis de usuário
| Perfil | Acesso |
|--------|--------|
| Cliente (anônimo) | Apenas o totem, para emitir senha. |
| Atendente | Login; chamar, iniciar, finalizar e chamar novamente atendimentos. |
| Gestor | Login; tudo do atendente, mais cadastros e relatórios. |

---

## 2. Requisitos Funcionais

### 2.1 Emissão de senhas (totem)
| ID | Requisito |
|----|-----------|
| RF01 | O sistema deve permitir que o cliente emita uma senha SP, SG ou SE pelo totem, sem identificação. |
| RF02 | O sistema deve gerar a numeração da senha no formato `YYMMDD-PPSQ`. |
| RF03 | O sistema deve reiniciar diariamente a sequência (SQ) de cada tipo de senha. |
| RF04 | O sistema deve exibir ao cliente o número da senha emitida. |
| RF05 | O sistema deve impedir a emissão de senhas fora do expediente (antes das 7h e após as 17h). |

### 2.2 Fila e priorização
| ID | Requisito |
|----|-----------|
| RF06 | O sistema deve manter uma fila para cada tipo de senha (SP, SE e SG). |
| RF07 | O sistema deve selecionar a próxima senha conforme a regra de alternância `[SP] → [SE\|SG] → [SP] → [SE\|SG]`. |
| RF08 | A cada novo atendimento, o sistema deve chamar uma senha de prioridade diferente da anterior, quando houver. |
| RF09 | Quando a fila prevista estiver vazia, o sistema deve decidir o próximo atendimento mantendo as regras de prioridade. |
| RF10 | Qualquer guichê deve poder atender qualquer tipo de senha. |

### 2.3 Chamada e atendimento (atendente)
| ID | Requisito |
|----|-----------|
| RF11 | O atendente deve poder acionar a chamada da próxima senha por funcionalidade específica. |
| RF12 | O atendente deve poder chamar novamente a senha (botão "Chamar Novamente"). |
| RF13 | O atendente deve poder iniciar o atendimento quando o cliente comparecer ao guichê. |
| RF14 | O atendente deve poder finalizar o atendimento por funcionalidade específica. |
| RF15 | Após duas chamadas sem comparecimento do cliente, o sistema deve marcar a senha como abandonada (NÃO_COMPARECEU) e passar para a próxima prioridade. |
| RF16 | Atendimentos em andamento no fim do expediente devem ser concluídos pelo atendente; as senhas restantes na fila devem ser descartadas. |

### 2.4 Painel de chamadas
| ID | Requisito |
|----|-----------|
| RF17 | O painel deve exibir as 5 últimas senhas chamadas, com o guichê de atendimento. |
| RF18 | O painel não deve exibir a próxima senha da fila. |
| RF19 | O painel deve atualizar automaticamente, sem ação do usuário. |
| RF20 | A chamada deve emitir áudio informando a prioridade, o sequencial da senha e o guichê. |
| RF21 | Ao chamar novamente, o áudio deve ser repetido precedido da expressão "Última chamada". |

### 2.5 Máquina de estados
| ID | Requisito |
|----|-----------|
| RF22 | O sistema deve controlar o estado de cada senha: EMITIDA, AGUARDANDO, CHAMADA, CHAMADA_NOVAMENTE, EM_ATENDIMENTO, ATENDIDA e NÃO_COMPARECEU. |
| RF23 | O sistema deve permitir somente as transições válidas entre estados (ver seção 5). |
| RF24 | O sistema deve registrar a data e a hora de cada mudança de estado. |

### 2.6 Autenticação e cadastros
| ID | Requisito |
|----|-----------|
| RF25 | O sistema deve exigir login para o atendente e para o gestor. |
| RF26 | O sistema deve permitir apenas um usuário com perfil de gestor. |
| RF27 | O gestor deve poder realizar os cadastros do sistema (atendentes e guichês). |
| RF28 | O cliente deve interagir de forma anônima, apenas com o totem. |

### 2.7 Relatórios (diário e mensal)
| ID | Requisito |
|----|-----------|
| RF29 | O sistema deve gerar relatórios diário e mensal, acessíveis ao gestor. |
| RF30 | Os relatórios devem apresentar o quantitativo geral de senhas emitidas e atendidas. |
| RF31 | Os relatórios devem apresentar o quantitativo de senhas emitidas e atendidas por prioridade. |
| RF32 | O relatório detalhado deve apresentar, por senha: numeração, tipo, data e hora da emissão, data e hora do atendimento e guichê responsável. Para senhas não atendidas, os campos de atendimento ficam em branco. |
| RF33 | O sistema deve gerar o relatório de TM (tempo médio de atendimento) por tipo de senha. |
| RF34 | O sistema deve gerar o relatório de auditoria com: atendente, guichê, senha, horário da primeira chamada, horário da segunda chamada (se houver), início e fim do atendimento. |

### 2.8 Desempenho e resiliência
| ID | Requisito |
|----|-----------|
| RF35 | O sistema deve apresentar indicadores para quantificar e acompanhar o desempenho dos atendimentos (ex.: TM por tipo, tempo de espera, quantidade de atendimentos por atendente e por guichê, taxa de não comparecimento). |
| RF36 | O sistema deve tratar a concorrência quando dois ou mais atendentes solicitarem a próxima senha ao mesmo tempo, garantindo que cada senha seja atribuída a um único atendente e guichê. |
| RF37 | Em caso de falha do backend ou do banco de dados, o frontend e o painel devem exibir mensagem de indisponibilidade, em vez de falhar silenciosamente, e retomar o funcionamento quando o serviço voltar. |

---

## 3. Requisitos Não Funcionais

| ID | Categoria | Requisito |
|----|-----------|-----------|
| RNF01 | Tecnologia | O frontend deve ser desenvolvido em React. |
| RNF02 | Tecnologia | O banco de dados deve ser MySQL 8.0. |
| RNF03 | Tecnologia | O backend deve utilizar uma das tecnologias suportadas pelo laboratório (Node.js 22 com Express, Java 21 com Spring Boot ou Python 3.14 com Flask/FastAPI), com a escolha justificada no README. |
| RNF04 | Segurança | As senhas dos usuários devem ser armazenadas com hash (ex.: bcrypt), nunca em texto puro. |
| RNF05 | Segurança | A autenticação deve usar token ou sessão com expiração, e as rotas de atendente e gestor devem ser protegidas por perfil. |
| RNF06 | Segurança | A comunicação entre frontend e backend deve ocorrer por HTTPS em ambiente de produção. |
| RNF07 | Segurança | O sistema deve validar e sanitizar as entradas para evitar SQL Injection e XSS. |
| RNF08 | Disponibilidade | O sistema deve estar disponível durante o expediente (7h às 17h), com estratégia de recuperação de desastres (backup periódico do banco e procedimento de restauração). |
| RNF09 | Disponibilidade | O frontend e o painel devem exibir mensagens claras e tentar reconectar automaticamente em caso de falha. |
| RNF10 | Auditoria | Todas as chamadas, inícios e finalizações de atendimento devem ser registrados com atendente, guichê e horário. |
| RNF11 | Desempenho | A emissão de senha e a atualização do painel devem ocorrer em até 2 segundos em condições normais. |
| RNF12 | Concorrência | As operações de chamada devem ser atômicas (transações no banco ou bloqueio de linha), evitando atribuição duplicada. |
| RNF13 | LGPD | O sistema não deve coletar dados pessoais do cliente no totem; os dados pessoais de atendentes devem ser limitados ao necessário e protegidos. |
| RNF14 | LGPD | O acesso a relatórios e dados de auditoria deve ser restrito ao gestor. |
| RNF15 | Acessibilidade | A interface deve seguir as diretrizes WCAG: contraste adequado, navegação por teclado, textos alternativos e rótulos em formulários. |
| RNF16 | Acessibilidade | O painel deve combinar informação visual e sonora, e permitir leitura em tamanho ampliado. |
| RNF17 | Usabilidade | A interface do totem deve ser simples, com botões grandes e rótulos claros. |
| RNF18 | Manutenibilidade | O código deve ser organizado em componentes, páginas, serviços e recursos, com commits pequenos e objetivos. |
| RNF19 | Portabilidade | O projeto deve poder ser instalado e executado a partir do README (`npm install` e `npm run dev` no frontend). |
| RNF20 | Compatibilidade | A interface deve funcionar nos navegadores modernos (Chrome, Edge e Firefox). |

---

## 4. Regras de Negócio

| ID | Regra |
|----|-------|
| RN01 | Existem três tipos de senha: SP (prioritária), SG (geral) e SE (retirada de exames). |
| RN02 | A ordem de atendimento segue `[SP] → [SE\|SG] → [SP] → [SE\|SG]`: a cada atendimento, a senha chamada deve ter prioridade diferente da anterior. |
| RN03 | Entre SE e SG, a SE é chamada primeiro (após uma SP); a SG é chamada quando houver guichê disponível após as filas de SP e SE. |
| RN04 | Se uma fila estiver vazia, o sistema decide o próximo atendimento mantendo as regras de prioridade. |
| RN05 | O expediente vai das 7h às 17h. Fora desse período, não há emissão nem chamada de senhas. |
| RN06 | Atendimentos em andamento ao fim do expediente devem ser concluídos e encerrados pelo atendente. Senhas que sobrarem na fila são descartadas. |
| RN07 | A numeração segue `YYMMDD-PPSQ`, onde YY é o ano, MM o mês, DD o dia, PP o tipo da senha e SQ a sequência por tipo, com 3 dígitos e reinício diário. |
| RN08 | O painel mostra as 5 últimas senhas chamadas e nunca a próxima, pois uma nova senha pode ser emitida e alterar a sequência. |
| RN09 | Não há guichê específico: qualquer guichê atende qualquer tipo de senha. |
| RN10 | A senha é chamada até duas vezes. Se o cliente não comparecer, ela é considerada abandonada (NÃO_COMPARECEU) e o sistema passa para a próxima prioridade. |
| RN11 | Historicamente, cerca de 5% das senhas emitidas não são atendidas por responsabilidade do cliente e são descartadas sem realizar o atendimento. |
| RN12 | O TM da SP é de 15 min (variação de ±5 min); o da SG é de 5 min (variação de ±3 min); o da SE é de 1 min em 95% dos casos e 5 min em 5% dos casos. |
| RN13 | Ao chamar novamente, o áudio é repetido precedido de "Última chamada". |
| RN14 | Apenas um usuário possui o perfil de gestor, responsável por cadastros e relatórios. |
| RN15 | O cliente é anônimo e interage somente com o totem. |
| RN16 | Se dois atendentes solicitarem a próxima senha ao mesmo tempo, o sistema atribui a senha a apenas um deles, e o outro recebe a seguinte da fila. |
| RN17 | Senhas não atendidas aparecem nos relatórios com os campos de atendimento em branco. |

---

## 5. Máquina de Estados da Senha

Fluxo principal:

```
EMITIDA → AGUARDANDO → CHAMADA → CHAMADA_NOVAMENTE → EM_ATENDIMENTO → ATENDIDA
```

| Estado atual | Evento | Próximo estado |
|--------------|--------|----------------|
| EMITIDA | Senha entra na fila | AGUARDANDO |
| AGUARDANDO | Atendente chama a senha | CHAMADA |
| CHAMADA | Cliente comparece e o atendente inicia o atendimento | EM_ATENDIMENTO |
| CHAMADA | Cliente não comparece; atendente chama novamente | CHAMADA_NOVAMENTE |
| CHAMADA_NOVAMENTE | Cliente comparece e o atendente inicia o atendimento | EM_ATENDIMENTO |
| CHAMADA_NOVAMENTE | Cliente não comparece após a segunda chamada | NÃO_COMPARECEU |
| EM_ATENDIMENTO | Atendente finaliza o atendimento | ATENDIDA |

Estados finais: **ATENDIDA** e **NÃO_COMPARECEU**.

---

## 6. Casos de Uso

| ID | Caso de uso | Ator | Descrição resumida |
|----|-------------|------|--------------------|
| UC01 | Emitir senha | Cliente | Escolhe o tipo de senha no totem e recebe o número. |
| UC02 | Consultar painel | Cliente | Acompanha as últimas senhas chamadas e o guichê. |
| UC03 | Realizar login | Atendente, Gestor | Autentica-se para acessar o sistema. |
| UC04 | Chamar próxima senha | Atendente | Aciona a chamada seguindo as regras de prioridade. |
| UC05 | Chamar novamente | Atendente | Repete a chamada com o aviso "Última chamada". |
| UC06 | Iniciar atendimento | Atendente | Registra o início quando o cliente chega ao guichê. |
| UC07 | Finalizar atendimento | Atendente | Encerra o atendimento e libera o guichê. |
| UC08 | Gerenciar cadastros | Gestor | Cadastra atendentes e guichês. |
| UC09 | Gerar relatórios | Gestor | Consulta os relatórios diário e mensal, TM e auditoria. |
| UC10 | Acompanhar desempenho | Gestor | Consulta os indicadores de desempenho. |

---

## 7. Desafios do Projeto e Abordagem

| Desafio | Abordagem proposta |
|---------|--------------------|
| Concorrência entre atendentes | Seleção da próxima senha dentro de uma transação, com bloqueio de linha (`SELECT ... FOR UPDATE`) no MySQL. |
| Desempenho dos atendimentos | Indicadores: TM por tipo, tempo de espera, atendimentos por atendente e taxa de não comparecimento. |
| Áudio nas chamadas | Uso da API de síntese de voz do navegador (Web Speech API) para falar prioridade, sequencial e guichê. |
| Chamar novamente | Botão que repete a chamada com o prefixo "Última chamada" e registra o horário da segunda chamada. |
| Falhas de backend ou banco | Mensagem de indisponibilidade no frontend e no painel, tentativas automáticas de reconexão e backup do banco. |
| Segurança e LGPD | Hash de senhas, controle de acesso por perfil, HTTPS, sem coleta de dados pessoais do cliente. |
