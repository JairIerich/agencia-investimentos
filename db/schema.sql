-- ============================================================================
-- AGÊNCIA DE INVESTIMENTOS INTELIGENTE — SCHEMA PostgreSQL (fase-base)
-- Sprint 2. Regras:
--   * Todo valor monetário usa NUMERIC (nunca float).
--   * Quantidades: NUMERIC(30,10). Preços/valores: NUMERIC(20,4). Câmbio: NUMERIC(20,10).
--   * Isolamento por usuário via Row-Level Security (app.seta app.current_user_id).
--   * Regras tributárias versionadas em tabela (nunca fixas em código).
-- ============================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- Extensões
-- ---------------------------------------------------------------------------
CREATE EXTENSION IF NOT EXISTS citext;      -- e-mails case-insensitive
CREATE EXTENSION IF NOT EXISTS pgcrypto;    -- gen_random_uuid

-- ---------------------------------------------------------------------------
-- Usuários e autenticação
-- ---------------------------------------------------------------------------
CREATE TABLE usuarios (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           CITEXT NOT NULL UNIQUE,
    senha_hash      TEXT NOT NULL,              -- Argon2id (nunca texto puro)
    nome            TEXT NOT NULL,
    mfa_ativo       BOOLEAN NOT NULL DEFAULT FALSE,
    mfa_segredo_enc BYTEA,                      -- criptografia em nível de campo (KMS/APP_KEY)
    email_verificado_em TIMESTAMPTZ,
    papel           TEXT NOT NULL DEFAULT 'usuario'
                    CHECK (papel IN ('usuario','assessor','admin')),
    status          TEXT NOT NULL DEFAULT 'ativo'
                    CHECK (status IN ('ativo','bloqueado','pendente_verificacao','excluido')),
    criado_em       TIMESTAMPTZ NOT NULL DEFAULT now(),
    atualizado_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
    excluido_em     TIMESTAMPTZ                 -- soft delete p/ anonimização LGPD
);

CREATE TABLE perfis_investidor (
    usuario_id      UUID PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
    perfil_risco    TEXT CHECK (perfil_risco IN ('conservador','moderado','agressivo')),
    horizonte_meses INTEGER CHECK (horizonte_meses > 0),
    objetivos       JSONB NOT NULL DEFAULT '[]'::jsonb,
    pais_fiscal     CHAR(2) NOT NULL DEFAULT 'BR',
    atualizado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE refresh_tokens (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id  UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    token_hash  TEXT NOT NULL UNIQUE,           -- sha256 do token; token puro nunca é salvo
    dispositivo TEXT,
    ip_hash     TEXT,
    expira_em   TIMESTAMPTZ NOT NULL,
    revogado_em TIMESTAMPTZ,
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_refresh_usuario ON refresh_tokens(usuario_id) WHERE revogado_em IS NULL;

CREATE TABLE tokens_verificacao (            -- verificação de e-mail e reset de senha
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id  UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tipo        TEXT NOT NULL CHECK (tipo IN ('email','reset_senha')),
    token_hash  TEXT NOT NULL UNIQUE,
    expira_em   TIMESTAMPTZ NOT NULL,
    usado_em    TIMESTAMPTZ,
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Planos, assinaturas e billing
-- ---------------------------------------------------------------------------
CREATE TABLE planos (
    id          SMALLSERIAL PRIMARY KEY,
    nome        TEXT NOT NULL UNIQUE,           -- 'freemium','pro','assessor'
    preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0),
    moeda       CHAR(3) NOT NULL DEFAULT 'BRL',
    limites     JSONB NOT NULL,                 -- ex.: {"chat_mensal":30,"carteiras":1}
    ativo       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE assinaturas (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id          UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    plano_id            SMALLINT NOT NULL REFERENCES planos(id),
    status              TEXT NOT NULL DEFAULT 'trial'
                        CHECK (status IN ('trial','ativa','cancelada','inadimplente')),
    gateway             TEXT,                   -- ex.: 'stripe','mercadopago'
    gateway_sub_id      TEXT,
    trial_ate           TIMESTAMPTZ,
    periodo_atual_ate   TIMESTAMPTZ,
    criado_em           TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (gateway, gateway_sub_id)
);
CREATE INDEX idx_assinaturas_usuario ON assinaturas(usuario_id);

CREATE TABLE eventos_billing (               -- webhooks do gateway (idempotentes)
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    gateway         TEXT NOT NULL,
    event_id        TEXT NOT NULL,            -- id do evento no gateway
    payload         JSONB NOT NULL,
    processado_em   TIMESTAMPTZ,
    criado_em       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (gateway, event_id)
);

-- ---------------------------------------------------------------------------
-- Assessores (B2B) — credenciamento conforme Resolução CVM 178/2023
-- ---------------------------------------------------------------------------
CREATE TABLE assessores (
    usuario_id             UUID PRIMARY KEY REFERENCES usuarios(id) ON DELETE CASCADE,
    numero_credenciamento  TEXT NOT NULL,     -- validado no cadastro; entidade credenciadora
    entidade_credenciadora TEXT NOT NULL,
    intermediarios         JSONB NOT NULL DEFAULT '[]'::jsonb,  -- vínculos escritos (art. 4º)
    verificado_em          TIMESTAMPTZ,
    criado_em              TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------------
-- Carteiras, ativos, posições, transações, proventos
-- ---------------------------------------------------------------------------
CREATE TABLE carteiras (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id  UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    nome        TEXT NOT NULL,
    moeda_base  CHAR(3) NOT NULL DEFAULT 'BRL',
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now(),
    excluido_em TIMESTAMPTZ,
    UNIQUE (usuario_id, nome)
);

-- Vínculo assessor ↔ carteira do cliente (acesso concedido pelo cliente)
CREATE TABLE carteira_acessos (
    carteira_id UUID NOT NULL REFERENCES carteiras(id) ON DELETE CASCADE,
    assessor_id UUID NOT NULL REFERENCES assessores(usuario_id) ON DELETE CASCADE,
    concedido_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    revogado_em  TIMESTAMPTZ,
    PRIMARY KEY (carteira_id, assessor_id)
);

CREATE TABLE ativos (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticker      TEXT NOT NULL,
    mercado     TEXT NOT NULL,                  -- 'b3','us','fi_brasileiro' etc.
    classe      TEXT NOT NULL CHECK (classe IN ('acao','fii','renda_fixa','etf','acao_intl','etf_intl','tesouro','outro')),
    nome        TEXT NOT NULL,
    moeda       CHAR(3) NOT NULL,
    isin        TEXT,
    pais        CHAR(2) NOT NULL DEFAULT 'BR',
    fonte_dados TEXT,
    atualizado_em TIMESTAMPTZ,
    UNIQUE (ticker, mercado)
);
CREATE INDEX idx_ativos_classe ON ativos(classe);

CREATE TABLE posicoes (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    carteira_id   UUID NOT NULL REFERENCES carteiras(id) ON DELETE CASCADE,
    ativo_id      UUID NOT NULL REFERENCES ativos(id),
    quantidade    NUMERIC(30,10) NOT NULL CHECK (quantidade <> 0),
    preco_medio   NUMERIC(20,4) NOT NULL CHECK (preco_medio >= 0),
    moeda         CHAR(3) NOT NULL,
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (carteira_id, ativo_id)
);

CREATE TABLE transacoes (
    id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    carteira_id    UUID NOT NULL REFERENCES carteiras(id) ON DELETE CASCADE,
    ativo_id       UUID NOT NULL REFERENCES ativos(id),
    tipo           TEXT NOT NULL CHECK (tipo IN ('compra','venda','dividendo','jcp','amortizacao','rendimento_fii','taxa','deposito','retirada')),
    quantidade     NUMERIC(30,10),
    preco_unit     NUMERIC(20,4),
    valor_total    NUMERIC(20,4) NOT NULL CHECK (valor_total <> 0),
    taxas          NUMERIC(20,4) NOT NULL DEFAULT 0 CHECK (taxas >= 0),
    moeda          CHAR(3) NOT NULL,
    cambio_usado   NUMERIC(20,10),             -- para ativos internacionais (ex.: USD→BRL)
    data_liquidacao DATE NOT NULL,
    origem         TEXT NOT NULL DEFAULT 'manual' CHECK (origem IN ('manual','import','api')),
    idempotency_key TEXT UNIQUE,                -- idempotência de lançamentos
    criado_em      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_transacoes_carteira_data ON transacoes(carteira_id, data_liquidacao);
CREATE INDEX idx_transacoes_ativo ON transacoes(ativo_id);

CREATE TABLE proventos (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ativo_id    UUID NOT NULL REFERENCES ativos(id) ON DELETE CASCADE,
    tipo        TEXT NOT NULL CHECK (tipo IN ('dividendo','jcp','amortizacao','rendimento_fii','split','bonificacao')),
    valor_unit  NUMERIC(20,4) NOT NULL CHECK (valor_unit >= 0),
    data_com    DATE NOT NULL,
    data_pagamento DATE,
    moeda       CHAR(3) NOT NULL,
    fonte       TEXT,
    UNIQUE (ativo_id, tipo, data_com)
);
CREATE INDEX idx_proventos_data_com ON proventos(data_com);

-- ---------------------------------------------------------------------------
-- Cotações históricas e índices macro
-- ---------------------------------------------------------------------------
CREATE TABLE cotacoes (
    ativo_id          UUID NOT NULL REFERENCES ativos(id) ON DELETE CASCADE,
    data              DATE NOT NULL,
    preco_fechamento  NUMERIC(20,4) NOT NULL CHECK (preco_fechamento >= 0),
    moeda             CHAR(3) NOT NULL,
    fonte             TEXT NOT NULL,            -- 'brapi','yahoo','manual'
    coletado_em       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (ativo_id, data)
);

CREATE TABLE indices_macro (
    id          BIGSERIAL PRIMARY KEY,
    nome        TEXT NOT NULL CHECK (nome IN ('IPCA','CPI','SELIC','CDI','USD_BRL')),
    data_ref    DATE NOT NULL,
    valor       NUMERIC(20,6) NOT NULL,
    fonte       TEXT NOT NULL,
    coletado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (nome, data_ref)
);

-- ---------------------------------------------------------------------------
-- Regras tributárias VERSIONADAS (nunca fixas em código)
-- ---------------------------------------------------------------------------
CREATE TABLE regras_tributarias (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    jurisdicao      CHAR(2) NOT NULL,           -- 'BR','US'
    tipo_regra      TEXT NOT NULL,              -- 'lucros_acoes','fii','renda_fixa','dividendo_us','etc'
    versao          INTEGER NOT NULL,
    parametros      JSONB NOT NULL,             -- alíquotas, faixas, isenções (ex.: R$ 20k swing trade)
    vigencia_inicio DATE NOT NULL,
    vigencia_fim    DATE,                       -- NULL = vigente
    fonte           TEXT NOT NULL,              -- URL/norma oficial
    criado_em       TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (jurisdicao, tipo_regra, versao)
);
-- Apenas 1 versão vigente por (jurisdicao, tipo_regra) em cada data:
CREATE UNIQUE INDEX uq_regra_vigente ON regras_tributarias(jurisdicao, tipo_regra)
    WHERE vigencia_fim IS NULL;

-- ---------------------------------------------------------------------------
-- IA companheira (Gemini) — conversas, mensagens, custo e guardrails
-- ---------------------------------------------------------------------------
CREATE TABLE conversas_ia (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id  UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    titulo      TEXT,
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_conversas_usuario ON conversas_ia(usuario_id, criado_em DESC);

CREATE TABLE mensagens_ia (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversa_id         UUID NOT NULL REFERENCES conversas_ia(id) ON DELETE CASCADE,
    papel               TEXT NOT NULL CHECK (papel IN ('user','model')),
    conteudo            TEXT NOT NULL,          -- já anonimizado antes do envio ao modelo
    tokens_entrada      INTEGER,
    tokens_saida        INTEGER,
    modelo              TEXT,                   -- id exato do Gemini usado
    custo_usd           NUMERIC(12,6),          -- painel de custo de IA (área 10)
    guardrail_bloqueado BOOLEAN NOT NULL DEFAULT FALSE,
    criado_em           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_mensagens_conversa ON mensagens_ia(conversa_id, criado_em);

-- ---------------------------------------------------------------------------
-- LGPD: consentimentos e pedidos do titular
-- ---------------------------------------------------------------------------
CREATE TABLE consentimentos (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id   UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tipo         TEXT NOT NULL CHECK (tipo IN ('termos_uso','privacidade','cookies','marketing','ia_processamento')),
    versao_texto TEXT NOT NULL,                 -- versão do documento aceito
    concedido    BOOLEAN NOT NULL,
    concedido_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    revogado_em  TIMESTAMPTZ,
    ip_hash      TEXT,
    UNIQUE (usuario_id, tipo, concedido_em)
);
CREATE INDEX idx_consentimentos_usuario ON consentimentos(usuario_id);

CREATE TABLE pedidos_titular (               -- art. 18 LGPD: acesso/correção/exclusão/portabilidade
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    usuario_id    UUID NOT NULL REFERENCES usuarios(id) ON DELETE CASCADE,
    tipo          TEXT NOT NULL CHECK (tipo IN ('acesso','correcao','exclusao','portabilidade','revogacao_consentimento')),
    status        TEXT NOT NULL DEFAULT 'recebido' CHECK (status IN ('recebido','em_processo','concluido','negado')),
    solicitado_em TIMESTAMPTZ NOT NULL DEFAULT now(),
    concluido_em  TIMESTAMPTZ,
    justificativa TEXT
);

-- ---------------------------------------------------------------------------
-- Auditoria e fila de jobs
-- ---------------------------------------------------------------------------
CREATE TABLE logs_auditoria (
    id          BIGSERIAL PRIMARY KEY,
    usuario_id  UUID,                           -- pode ser NULL (ações anônimas/sistema)
    acao        TEXT NOT NULL,                  -- 'login','troca_senha','export_lgpd',...
    entidade    TEXT,
    entidade_id TEXT,
    ip_hash     TEXT,
    user_agent  TEXT,
    detalhes    JSONB NOT NULL DEFAULT '{}'::jsonb,
    criado_em   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_auditoria_usuario_data ON logs_auditoria(usuario_id, criado_em DESC);
CREATE INDEX idx_auditoria_acao ON logs_auditoria(acao, criado_em DESC);
-- OBS: em produção, particionar por mês (pg_partman ou RANGE) quando passar de ~10M linhas.

CREATE TABLE jobs_fila (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tipo                TEXT NOT NULL,          -- 'atualizar_cotacoes','calcular_imposto','ia_responder'
    payload             JSONB NOT NULL,
    status              TEXT NOT NULL DEFAULT 'pendente' CHECK (status IN ('pendente','executando','concluido','falhou')),
    tentativas          SMALLINT NOT NULL DEFAULT 0,
    proxima_tentativa_em TIMESTAMPTZ,
    locked_em           TIMESTAMPTZ,
    resultado           JSONB,
    erro                TEXT,
    criado_em           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_jobs_pendentes ON jobs_fila(proxima_tentativa_em)
    WHERE status IN ('pendente','falhou');

COMMIT;

-- ============================================================================
-- ROW-LEVEL SECURITY: isolamento por usuário
-- O app abre transação e executa:  SET LOCAL app.current_user_id = '<uuid>';
-- Conexões admin/servidor usam role BYPASSRLS separada do pool da aplicação.
-- ============================================================================
BEGIN;
ALTER TABLE carteiras             ENABLE ROW LEVEL SECURITY;
ALTER TABLE posicoes              ENABLE ROW LEVEL SECURITY;
ALTER TABLE transacoes            ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversas_ia          ENABLE ROW LEVEL SECURITY;
ALTER TABLE mensagens_ia          ENABLE ROW LEVEL SECURITY;
ALTER TABLE consentimentos        ENABLE ROW LEVEL SECURITY;
ALTER TABLE pedidos_titular       ENABLE ROW LEVEL SECURITY;
ALTER TABLE perfis_investidor     ENABLE ROW LEVEL SECURITY;

-- Políticas FOR ALL (SELECT/INSERT/UPDATE/DELETE): sem isso, exclusão LGPD
-- via role da API afetaria 0 linhas silenciosamente.
CREATE POLICY p_tenant_carteiras ON carteiras
    FOR ALL USING (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY p_tenant_posicoes ON posicoes
    FOR ALL USING (EXISTS (SELECT 1 FROM carteiras c WHERE c.id = posicoes.carteira_id
                   AND c.usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid));
CREATE POLICY p_tenant_transacoes ON transacoes
    FOR ALL USING (EXISTS (SELECT 1 FROM carteiras c WHERE c.id = transacoes.carteira_id
                   AND c.usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid));
CREATE POLICY p_tenant_conversas ON conversas_ia
    FOR ALL USING (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY p_tenant_mensagens ON mensagens_ia
    FOR ALL USING (EXISTS (SELECT 1 FROM conversas_ia cv WHERE cv.id = mensagens_ia.conversa_id
                   AND cv.usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid));
CREATE POLICY p_tenant_consentimentos ON consentimentos
    FOR ALL USING (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY p_tenant_pedidos ON pedidos_titular
    FOR ALL USING (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);
CREATE POLICY p_tenant_perfis ON perfis_investidor
    FOR ALL USING (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid)
    WITH CHECK (usuario_id = NULLIF(current_setting('app.current_user_id', true), '')::uuid);

-- Assessor vê apenas carteiras com acesso CONCEDIDO e NÃO revogado (via view+policy na API).
-- O acesso de assessor é aplicado na camada de aplicação com auditoria, pois exige
-- joins com carteira_acessos e o contexto de "assessor agindo em nome de cliente".
COMMIT;

-- ============================================================================
-- ANONIMIZAÇÃO LGPD (exclusão de conta)
-- Registros com obrigação legal de retenção (auditoria, billing) são
-- anonimizados; dados de carteira/conversas são apagados (ON DELETE CASCADE).
-- ============================================================================
CREATE OR REPLACE FUNCTION anonimizar_usuario(p_usuario_id UUID)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
    UPDATE usuarios SET
        email  = 'anon-' || p_usuario_id::text || '@deleted.invalid',
        nome   = '[excluído]',
        senha_hash = 'anonimizado',
        mfa_segredo_enc = NULL,
        status = 'excluido',
        excluido_em = now()
    WHERE id = p_usuario_id;

    UPDATE logs_auditoria SET usuario_id = NULL
    WHERE usuario_id = p_usuario_id;            -- desvincula auditoria do titular

    DELETE FROM carteiras WHERE usuario_id = p_usuario_id;   -- cascade: posições, transações
    DELETE FROM conversas_ia WHERE usuario_id = p_usuario_id;
    DELETE FROM consentimentos WHERE usuario_id = p_usuario_id;
END;
$$;
