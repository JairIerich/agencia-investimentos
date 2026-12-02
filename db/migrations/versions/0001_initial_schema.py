"""0001 — schema inicial completo (espelha db/schema.sql)

Revisão: 0001
Down: drop de todas as tabelas.

Decisão: a migration 0001 executa o schema.sql canônico para evitar drift
entre "schema de referência" e banco real. Migrations seguintes (0002+) usam
operações incrementais normais (op.add_column etc.) e nunca mais tocam o
schema.sql, que fica congelado como baseline.
"""
import pathlib

import alembic.op

SCHEMA = pathlib.Path(__file__).resolve().parents[2] / "schema.sql"

TABLES = [
    "usuarios", "perfis_investidor", "refresh_tokens", "tokens_verificacao",
    "planos", "assinaturas", "eventos_billing", "assessores", "carteiras",
    "carteira_acessos", "ativos", "posicoes", "transacoes", "proventos",
    "cotacoes", "indices_macro", "regras_tributarias", "conversas_ia",
    "mensagens_ia", "consentimentos", "pedidos_titular", "logs_auditoria",
    "jobs_fila",
]


def upgrade() -> None:
    alembic.op.execute(SCHEMA.read_text(encoding="utf-8"))


def downgrade() -> None:
    for t in reversed(TABLES):
        alembic.op.execute(f'DROP TABLE IF EXISTS "{t}" CASCADE')
    alembic.op.execute("DROP FUNCTION IF EXISTS anonimizar_usuario(UUID) CASCADE")