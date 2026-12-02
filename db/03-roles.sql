-- Role da aplicação: SEM BYPASSRLS — RLS é obrigatória para o isolamento.
-- O superusuário do Postgres ignora RLS; por isso a API nunca conecta como "app".
-- Executado no init do container (como superuser app).
CREATE ROLE app_api LOGIN PASSWORD 'app_api' NOSUPERUSER;
GRANT USAGE ON SCHEMA public TO app_api;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO app_api;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_api;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO app_api;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO app_api;
GRANT EXECUTE ON FUNCTION anonimizar_usuario(UUID) TO app_api;

-- Role admin: BYPASSRLS (sem superuser) para worker e endpoints administrativos.
-- NUNCA usar como conexão padrão da API — só onde explícito (DATABASE_ADMIN_URL).
DO $$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='app_admin') THEN
    CREATE ROLE app_admin LOGIN PASSWORD 'app_admin' NOSUPERUSER BYPASSRLS;
    GRANT ALL ON ALL TABLES IN SCHEMA public TO app_admin;
    GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_admin;
    GRANT EXECUTE ON FUNCTION anonimizar_usuario(UUID) TO app_admin;
  END IF;
END $$;
