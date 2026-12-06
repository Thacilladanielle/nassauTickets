-- nassauTickets - Script de criação do banco (MySQL 8.0)

CREATE DATABASE IF NOT EXISTS nassau_tickets
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE nassau_tickets;

-- Atendentes e gestor
CREATE TABLE IF NOT EXISTS usuario (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  nome        VARCHAR(100) NOT NULL,
  login       VARCHAR(50)  NOT NULL UNIQUE,
  senha_hash  VARCHAR(255) NOT NULL,
  perfil      ENUM('ATENDENTE','GESTOR') NOT NULL DEFAULT 'ATENDENTE',
  ativo       BOOLEAN NOT NULL DEFAULT TRUE,
  criado_em   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Guichês de atendimento
CREATE TABLE IF NOT EXISTS guiche (
  id      INT AUTO_INCREMENT PRIMARY KEY,
  numero  INT NOT NULL UNIQUE,
  ativo   BOOLEAN NOT NULL DEFAULT TRUE
);

-- Senhas emitidas no totem (formato YYMMDD-PPSQ, ex.: 260506-SP001)
CREATE TABLE IF NOT EXISTS senha (
  id            INT AUTO_INCREMENT PRIMARY KEY,
  numero        VARCHAR(12) NOT NULL UNIQUE,
  tipo          ENUM('SP','SG','SE') NOT NULL,
  sequencia     INT NOT NULL,
  data_emissao  DATE NOT NULL,
  emitida_em    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  estado        ENUM('EMITIDA','AGUARDANDO','CHAMADA','CHAMADA_NOVAMENTE',
                     'EM_ATENDIMENTO','ATENDIDA','NAO_COMPARECEU','DESCARTADA')
                NOT NULL DEFAULT 'EMITIDA',
  UNIQUE KEY uq_senha_dia_tipo_seq (data_emissao, tipo, sequencia),
  INDEX idx_senha_fila (data_emissao, estado, tipo, sequencia)
);

-- Sequencial diário por tipo de senha (reinício diário)
CREATE TABLE IF NOT EXISTS contador_senha (
  data_ref           DATE NOT NULL,
  tipo               ENUM('SP','SG','SE') NOT NULL,
  ultimo_sequencial  INT NOT NULL DEFAULT 0,
  PRIMARY KEY (data_ref, tipo)
);

-- Chamadas (no máximo 2 por senha)
CREATE TABLE IF NOT EXISTS chamada (
  id              INT AUTO_INCREMENT PRIMARY KEY,
  senha_id        INT NOT NULL,
  usuario_id      INT NOT NULL,
  guiche_id       INT NOT NULL,
  numero_chamada  TINYINT NOT NULL,
  chamada_em      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT ck_chamada_numero CHECK (numero_chamada IN (1, 2)),
  UNIQUE KEY uq_chamada_senha_numero (senha_id, numero_chamada),
  CONSTRAINT fk_chamada_senha   FOREIGN KEY (senha_id)   REFERENCES senha(id),
  CONSTRAINT fk_chamada_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id),
  CONSTRAINT fk_chamada_guiche  FOREIGN KEY (guiche_id)  REFERENCES guiche(id),
  INDEX idx_chamada_recentes (chamada_em)
);

-- Atendimentos realizados (cliente compareceu)
CREATE TABLE IF NOT EXISTS atendimento (
  id             INT AUTO_INCREMENT PRIMARY KEY,
  senha_id       INT NOT NULL UNIQUE,
  usuario_id     INT NOT NULL,
  guiche_id      INT NOT NULL,
  iniciado_em    DATETIME NOT NULL,
  finalizado_em  DATETIME NULL,
  CONSTRAINT fk_atend_senha   FOREIGN KEY (senha_id)   REFERENCES senha(id),
  CONSTRAINT fk_atend_usuario FOREIGN KEY (usuario_id) REFERENCES usuario(id),
  CONSTRAINT fk_atend_guiche  FOREIGN KEY (guiche_id)  REFERENCES guiche(id)
);

-- Histórico de mudanças de estado (auditoria)
CREATE TABLE IF NOT EXISTS historico_estado (
  id               INT AUTO_INCREMENT PRIMARY KEY,
  senha_id         INT NOT NULL,
  estado_anterior  VARCHAR(20) NULL,
  estado_novo      VARCHAR(20) NOT NULL,
  alterado_em      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_hist_senha FOREIGN KEY (senha_id) REFERENCES senha(id),
  INDEX idx_hist_senha (senha_id, alterado_em)
);

-- Guichês iniciais (exemplo)
INSERT IGNORE INTO guiche (numero) VALUES (1), (2), (3);

-- Exemplo de seleção da próxima senha com controle de concorrência (MySQL 8.0):
-- START TRANSACTION;
-- SELECT id, numero FROM senha
--  WHERE data_emissao = CURDATE() AND estado = 'AGUARDANDO' AND tipo = 'SP'
--  ORDER BY sequencia
--  LIMIT 1
--  FOR UPDATE SKIP LOCKED;
-- ... atualizar estado para CHAMADA e inserir em chamada ...
-- COMMIT;
