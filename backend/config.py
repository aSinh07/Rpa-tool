"""Application configuration and secret vault abstraction.

In production, replace LocalSecretVault with Azure Key Vault (azure-keyvault-secrets)
authenticated via Managed Identity or Entra ID Service Principal (ISO 27001 A.5.17).
"""
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent
EVIDENCE_DIR = BASE_DIR / "evidence"
LOGS_DIR = BASE_DIR / "logs"
EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    demo_mode: bool = True
    orchestrator_host: str = "127.0.0.1"
    orchestrator_port: int = 8000
    legacy_app_host: str = "127.0.0.1"
    legacy_app_port: int = 8001

    # Security controls
    trigger_api_token: str = "sn-rpa-poc-secure-token-2026"
    circuit_breaker_max_per_hour: int = 5
    mask_pii_in_logs: bool = True

    # Playwright RPA controls
    playwright_headless: bool = False
    playwright_slow_mo_ms: int = 550

    # Vaulted credentials
    legacy_erp_bot_username: str = "rpa.svc.account"
    legacy_erp_bot_password: str = "Vaulted$ecret#2026!"

    # ServiceNow connection (when demo_mode=False)
    sn_instance_url: str = ""
    sn_auth_mode: str = "basic"  # "basic" or "oauth2"
    sn_username: str = "rpa.bot"
    sn_password: str = ""
    sn_oauth_client_id: str = ""
    sn_oauth_client_secret: str = ""

    # Microsoft Teams notification webhook
    teams_webhook_url: str = ""

    @property
    def legacy_app_url(self) -> str:
        return f"http://{self.legacy_app_host}:{self.legacy_app_port}"


class LocalSecretVault:
    """Simulates Azure Key Vault retrieval so secrets are never hardcoded in flows."""

    def __init__(self, settings: Settings):
        self._secrets = {
            "LEGACY_ERP_BOT_USERNAME": settings.legacy_erp_bot_username,
            "LEGACY_ERP_BOT_PASSWORD": settings.legacy_erp_bot_password,
            "SN_PASSWORD": settings.sn_password,
            "SN_OAUTH_CLIENT_SECRET": settings.sn_oauth_client_secret,
        }

    def get_secret(self, name: str) -> str:
        if name not in self._secrets:
            raise KeyError(f"Secret '{name}' not found in vault")
        return self._secrets[name]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
