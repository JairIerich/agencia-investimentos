"""Configuração 12-factor: tudo por variável de ambiente (.env local).
Nenhum segredo no código — ver docs/seguranca-threat-model.md §4."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://app_api:app_api@localhost:55432/agencia"
    admin_database_url: str | None = None  # BYPASSRLS p/ worker/admin; default = database_url
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "TROQUE-ME-em-producao"
    jwt_horas: int = 1
    refresh_dias: int = 30
    # IA multi-provedor: gemini (AI Studio) | openrouter | openai-compat
    ia_provider: str = "gemini"
    ia_api_key: str | None = None
    ia_model: str = "gemini-2.0-flash"  # confirmar lista real antes de produção
    ia_base_url: str | None = None      # ex.: https://openrouter.ai/api/v1
    # Compat de nomes antigos
    @property
    def gemini_api_key(self):
        return self.ia_api_key
    @property
    def gemini_modelo(self):
        return self.ia_model
    brapi_token: str | None = None
    billing_webhook_secret: str | None = None  # HMAC do webhook (fase-base: opcional)
    rate_limit_por_minuto: int = 120           # por IP na /v1
    origens_cors: str = "http://localhost:8501"  # Streamlit dev; produção: domínio próprio


@lru_cache
def config() -> Config:
    return Config()