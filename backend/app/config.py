from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = (
        "postgresql://qs_readonly:readonly_pass@localhost:5433/querysage"
    )
    admin_database_url: str = (
        "postgresql://postgres:admin_pass@localhost:5433/querysage"
    )
    cors_origins: str = "http://localhost:5173"
    statement_timeout_ms: int = 30000
    benchmark_timeout_ms: int = 15000
    max_benchmark_cost: float = 2_000_000.0
    max_sql_length: int = 5000
    model_path: str = "ml/random_forest_model.joblib"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
