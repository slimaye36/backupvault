from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Values that must never survive into a production deployment. Anything left
# equal to these placeholders will fail startup when environment=="production"
# rather than silently running with an insecure default.
_INSECURE_DEFAULTS = {
    "secret_key": "change-me-in-production",
}


class Settings(BaseSettings):
    app_name: str = "BackupVault API"
    environment: str = "development"
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 30
    database_url: str = "postgresql+psycopg://backupvault:change-me@db:5432/backupvault"
    frontend_url: str = "http://localhost:5173"
    allowed_origins: str = ""
    password_reset_expire_minutes: int = 30
    email_verification_expire_minutes: int = 1440
    password_reset_url: str = "http://localhost:5173/reset-password"
    email_verification_url: str = "http://localhost:5173/verify-email"
    rate_limit_per_minute: int = 60
    auth_rate_limit_per_minute: int = 10
    azure_storage_account_name: str = "backupvaultapp"
    azure_storage_account_key: str = ""
    azure_storage_container_name: str = "backup-files"
    azure_sas_upload_expire_minutes: int = 15
    azure_sas_download_expire_minutes: int = 10
    azure_sas_preview_expire_minutes: int = 10
    max_file_size_bytes: int = 5368709120
    max_text_preview_bytes: int = 20971520  # 20 MB; larger text files fall back to download only

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False

    # When the app sits behind a reverse proxy (Nginx in Phase 8), the socket
    # peer address is the proxy, not the client. Only enable this once a
    # trusted proxy is actually terminating connections and setting
    # X-Forwarded-For itself (never trust it if the app is directly exposed).
    trust_proxy_headers: bool = False

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        raw = self.allowed_origins or self.frontend_url
        return [x.strip() for x in raw.split(",") if x.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"

    @model_validator(mode="after")
    def _reject_insecure_production_config(self) -> "Settings":
        if not self.is_production:
            return self
        problems = [
            f"{field} is still set to its insecure default"
            for field, placeholder in _INSECURE_DEFAULTS.items()
            if getattr(self, field) == placeholder
        ]
        if "change-me" in self.database_url:
            problems.append("database_url still contains the 'change-me' placeholder credential")
        if not self.azure_storage_account_key:
            problems.append("azure_storage_account_key is not set")
        if self.allowed_origins.strip() in ("", "*"):
            problems.append("allowed_origins must list explicit production origin(s), not empty or '*'")
        if not self.email_verification_url.startswith("https://"):
            problems.append("email_verification_url must use HTTPS in production")
        if not self.password_reset_url.startswith("https://"):
            problems.append("password_reset_url must use HTTPS in production")
        if not self.smtp_host:
            problems.append("smtp_host is not set")
        if not self.smtp_from_email:
            problems.append("smtp_from_email is not set")
        if self.smtp_use_tls and self.smtp_use_ssl:
            problems.append("smtp_use_tls and smtp_use_ssl cannot both be enabled")
        if problems:
            raise ValueError(
                "Refusing to start with ENVIRONMENT=production and insecure configuration: "
                + "; ".join(problems)
            )
        return self


settings = Settings()
