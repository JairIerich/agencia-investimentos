"""Sessão SQLAlchemy + helpers de RLS. Toda conexão de usuário executa
`SET LOCAL app.current_user_id` DENTRO da transação (ver db/schema.sql)."""
from contextlib import contextmanager

from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import config

engine = create_engine(config().database_url, pool_pre_ping=True)
SessaoFabrica = sessionmaker(bind=engine, autoflush=False)

# Admin (BYPASSRLS): worker, billing, painel admin, exclusão LGPD.
# Fase-base: se DATABASE_ADMIN_URL não for definida, cai na database_url
# (dev local com role superuser funciona; produção DEVE definir a URL admin).
_admin_url = config().admin_database_url or config().database_url
_admin_difere = _admin_url != config().database_url
if _admin_difere:
    engine_admin = create_engine(_admin_url, pool_pre_ping=True)
    SessaoAdmin = sessionmaker(bind=engine_admin, autoflush=False)
else:
    engine_admin = engine
    SessaoAdmin = SessaoFabrica


@contextmanager
def sessao_admin():
    """Conexão BYPASSRLS — só para caminhos que mexem fora do escopo do tenant."""
    with SessaoAdmin() as s:
        yield s


@contextmanager
def sessao_usuario(usuario_id: str | None = None):
    """Sessão com RLS. Sem usuario_id = conexão admin (migrations, worker)."""
    with SessaoFabrica() as s:
        if usuario_id:
            # RLS exige SET LOCAL em transação explícita
            s.execute(text("SELECT set_config('app.current_user_id', :uid, true)"), {"uid": usuario_id})
        yield s