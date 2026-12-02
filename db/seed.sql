-- Seeds de desenvolvimento (NÃO usar em produção)
BEGIN;

INSERT INTO planos (nome, preco_centavos, moeda, limites) VALUES
    ('freemium', 0,    'BRL', '{"chat_mensal": 30, "carteiras": 1, "relatorios": false}'),
    ('pro',      3900, 'BRL', '{"chat_mensal": 500, "carteiras": -1, "relatorios": true}'),
    ('assessor', 19900,'BRL', '{"chat_mensal": 2000, "carteiras": -1, "relatorios": true, "clientes": 300}')
ON CONFLICT (nome) DO NOTHING;

-- Usuário de teste (senha_hash é placeholder — trocar por hash Argon2 real no setup)
INSERT INTO usuarios (id, email, senha_hash, nome, papel, email_verificado_em)
VALUES ('00000000-0000-0000-0000-000000000001',
        'dev@test.local', 'TROCAR_POR_ARGON2', 'Dev Teste', 'usuario', now())
ON CONFLICT (email) DO NOTHING;

INSERT INTO perfis_investidor (usuario_id, perfil_risco, horizonte_meses)
VALUES ('00000000-0000-0000-0000-000000000001', 'moderado', 120)
ON CONFLICT (usuario_id) DO NOTHING;

INSERT INTO assinaturas (usuario_id, plano_id, status, periodo_atual_ate)
SELECT u.id, p.id, 'ativa', now() + interval '30 days'
FROM usuarios u, planos p
WHERE u.email = 'dev@test.local' AND p.nome = 'freemium'
ON CONFLICT DO NOTHING;

-- Ativos de exemplo (ticker, mercado)
INSERT INTO ativos (ticker, mercado, classe, nome, moeda) VALUES
    ('PETR4', 'b3', 'acao',      'Petrobras PN',        'BRL'),
    ('HGLG11','b3', 'fii',       'CSHG Logística FII',  'BRL'),
    ('AAPL',  'us', 'acao_intl', 'Apple Inc.',          'USD')
ON CONFLICT (ticker, mercado) DO NOTHING;

-- Regras tributárias: estrutura de exemplo. NÚMEROS DE ALÍQUOTA DEVEM SER
-- CONFERIDOS EM FONTE OFICIAL ANTES DE QUALQUER USO (Sprint 2: motor financeiro).
INSERT INTO regras_tributarias (jurisdicao, tipo_regra, versao, parametros, vigencia_inicio, fonte)
VALUES ('BR', 'lucros_acoes', 1,
        '{"isencao_venda_mensal_brl": 20000, "aliquota_swing_trade_pct": 15}',
        '2005-01-01', 'PREENCHER: fonte oficial a validar na Sprint 2')
ON CONFLICT DO NOTHING;

COMMIT;
