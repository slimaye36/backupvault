from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    app_name: str = "BackupVault API"
    environment: str = "development"
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 30
    database_url: str = "postgresql+psycopg://backupvault:change-me@db:5432/backupvault"
    frontend_url: str = "http://localhost:5173"
    allowed_origins: str = ""
    password_reset_expire_minutes: int = 30
    password_reset_url: str = "http://localhost:5173/reset-password"
    rate_limit_per_minute: int = 60
    auth_rate_limit_per_minute: int = 10
    azure_storage_account_name: str = "backupvaultapp"
    azure_storage_account_key: str = ""
    azure_storage_container_name: str = "backup-files"
    azure_sas_upload_expire_minutes: int = 15
    azure_sas_download_expire_minutes: int = 10
    max_file_size_bytes: int = 5368709120

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        raw = self.allowed_origins or self.frontend_url
        return [x.strip() for x in raw.split(",") if x.strip()]

settings = Settings()
