"""Fixtures de ambiente: define as URLs padrão dos testes ANTES de importar o app.
Em dev, o banco roda no docker-compose (porta 55432). Em CI, o workflow cria as
mesmas roles (db/03-roles.sql) no service postgres."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://app_api:app_api@localhost:55432/agencia")
os.environ.setdefault("ADMIN_DATABASE_URL", "postgresql+psycopg://app_admin:app_admin@localhost:55432/agencia")
os.environ.setdefault("RATE_LIMIT_POR_MINUTO", "100000")