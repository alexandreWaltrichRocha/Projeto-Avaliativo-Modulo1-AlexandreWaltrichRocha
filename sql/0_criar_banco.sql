-- ===========================================================================
-- 0_criar_banco.sql  -  FASE 0: criar o banco e as tabelas
-- ---------------------------------------------------------------------------
-- Este e o UNICO lugar onde o schema e definido. Os scripts Python NAO criam
-- tabelas: eles so inserem, atualizam e consultam dados.
--
-- Este arquivo ja vem PRONTO. Rode e depois LEIA com calma: e dele que saem
-- as informacoes do seu DER (tabelas, PK, FK e constraints).
--
-- Cria:
--   1) o banco de dados (database) cartao_corporativo;
--   2) a tabela RAW  (copia fiel do CSV: tudo VARCHAR, sem constraints);
--   3) as 4 tabelas SILVER (tipadas, com PK, FK e constraints);
--   4) 1 tabela de apoio: log_carga.
--
-- Como executar (MySQL Workbench):
--   File > Open SQL Script... > escolha este arquivo > clique no raio (Execute).
--
-- Atencao: rodar de novo APAGA e recria as tabelas. Depois disso, rode outra
-- vez o 1_extrair.py e o 2_transformar.py.
-- ===========================================================================

-- 1) BANCO DE DADOS ---------------------------------------------------------
CREATE DATABASE IF NOT EXISTS cartao_corporativo
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_general_ci;

USE cartao_corporativo;


-- ===========================================================================
-- 2) CAMADA RAW  (1 tabela: replica do CSV, TODAS as colunas VARCHAR)
--    Os 12 CSVs mensais tem as mesmas 15 colunas, entao todos vao para a
--    MESMA tabela. A ordem das colunas bate com a ordem do CSV, porque o
--    1_extrair.py insere "na ordem" (INSERT INTO raw_cpgf VALUES (...)).
-- ===========================================================================
DROP TABLE IF EXISTS raw_cpgf;
CREATE TABLE raw_cpgf (
    cod_orgao_superior   VARCHAR(10),
    nome_orgao_superior  VARCHAR(150),
    cod_orgao            VARCHAR(10),
    nome_orgao           VARCHAR(150),
    cod_unidade_gestora  VARCHAR(10),
    nome_unidade_gestora VARCHAR(150),
    ano_extrato          VARCHAR(4),
    mes_extrato          VARCHAR(2),
    cpf_portador         VARCHAR(20),
    nome_portador        VARCHAR(150),
    doc_favorecido       VARCHAR(20),
    nome_favorecido      VARCHAR(255),
    transacao            VARCHAR(60),
    data_transacao       VARCHAR(10),
    valor_transacao      VARCHAR(20)
) ENGINE=InnoDB;


-- ===========================================================================
-- 3) CAMADA SILVER  (o CSV "achatado" quebrado em 4 tabelas)
--
--    silver_orgao  1 ---- N  silver_unidade_gestora  1 ---- N  silver_transacao
--                                                              N
--                                                              |
--    silver_favorecido  1 ------------------------------------ +
--
--    Ordem importa por causa das FKs:
--      - ao apagar (DROP): filhas ANTES das maes;
--      - ao criar (CREATE): maes ANTES das filhas.
--
--    Constraints extras (alem de PK/FK), declaradas DENTRO do CREATE TABLE:
--      silver_orgao           -> NOT NULL nome_orgao ; NOT NULL nome_orgao_superior
--      silver_unidade_gestora -> NOT NULL nome_ug    ; NOT NULL cod_orgao
--      silver_favorecido      -> NOT NULL nome_favorecido ; CHECK tipo IN ('PJ','PF')
--      silver_transacao       -> CHECK valor > 0     ; CHECK sigilosa IN (0, 1)
-- ===========================================================================
DROP TABLE IF EXISTS auditoria_transacao;   -- sobra de versoes antigas
DROP TABLE IF EXISTS silver_transacao;
DROP TABLE IF EXISTS silver_favorecido;
DROP TABLE IF EXISTS silver_unidade_gestora;
DROP TABLE IF EXISTS silver_orgao;

-- ---- Orgao (ex.: Policia Federal, dentro do Ministerio da Justica) ----
CREATE TABLE silver_orgao (
    cod_orgao           VARCHAR(10)  NOT NULL,
    nome_orgao          VARCHAR(150) NOT NULL,
    cod_orgao_superior  VARCHAR(10),
    nome_orgao_superior VARCHAR(150) NOT NULL,
    PRIMARY KEY (cod_orgao)
) ENGINE=InnoDB;

-- ---- Unidade gestora (a "filial" do orgao que tem o cartao) ----
CREATE TABLE silver_unidade_gestora (
    cod_ug    VARCHAR(10)  NOT NULL,
    nome_ug   VARCHAR(150) NOT NULL,
    cod_orgao VARCHAR(10)  NOT NULL,
    PRIMARY KEY (cod_ug),
    FOREIGN KEY (cod_orgao) REFERENCES silver_orgao (cod_orgao)
) ENGINE=InnoDB;

-- ---- Favorecido (quem recebeu o pagamento: empresa ou pessoa) ----
CREATE TABLE silver_favorecido (
    cod_favorecido  VARCHAR(20)  NOT NULL,   -- CNPJ (14 digitos) ou CPF mascarado
    nome_favorecido VARCHAR(255) NOT NULL,
    tipo_favorecido CHAR(2)      NOT NULL,   -- 'PJ' = empresa, 'PF' = pessoa
    PRIMARY KEY (cod_favorecido),
    CONSTRAINT chk_favorecido_tipo CHECK (tipo_favorecido IN ('PJ', 'PF'))
) ENGINE=InnoDB;

-- ---- Transacao (cada linha do extrato do cartao) ----
CREATE TABLE silver_transacao (
    id_transacao   INT           NOT NULL AUTO_INCREMENT,
    cod_ug         VARCHAR(10)   NOT NULL,
    cod_favorecido VARCHAR(20),              -- NULL = sem favorecido (saque/sigilo)
    nome_portador  VARCHAR(150),             -- NULL = portador sigiloso
    tipo_transacao VARCHAR(60)   NOT NULL,
    data_extrato   DATE          NOT NULL,   -- mes do extrato (dia 1)
    data_transacao DATE,                     -- NULL nas transacoes sigilosas
    valor          DECIMAL(12,2) NOT NULL,
    sigilosa       TINYINT       NOT NULL DEFAULT 0,  -- 1 = sim, 0 = nao
    PRIMARY KEY (id_transacao),
    FOREIGN KEY (cod_ug)         REFERENCES silver_unidade_gestora (cod_ug),
    FOREIGN KEY (cod_favorecido) REFERENCES silver_favorecido (cod_favorecido),
    CONSTRAINT chk_transacao_valor    CHECK (valor > 0),
    CONSTRAINT chk_transacao_sigilosa CHECK (sigilosa IN (0, 1))
) ENGINE=InnoDB;


-- ===========================================================================
-- 4) TABELA DE APOIO
-- ===========================================================================

-- ---- Log do pipeline: cada script Python grava aqui o que fez ----
DROP TABLE IF EXISTS log_carga;
CREATE TABLE log_carga (
    id_log    INT         NOT NULL AUTO_INCREMENT,
    etapa     VARCHAR(30) NOT NULL,          -- 'extrair' ou 'transformar'
    tabela    VARCHAR(60) NOT NULL,
    linhas    INT         NOT NULL,
    data_hora DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id_log)
) ENGINE=InnoDB;
