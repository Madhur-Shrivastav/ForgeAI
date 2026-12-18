from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from app.core.secrets import secrets
BACKEND_DIR = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    app_name: str = "ForgeAI"
    cors_origins: list[str] = ["http://localhost:5173"]
    access_token_expire_minutes: int = 60
    supabase_url: str = str(secrets.get("supabase_url", ""))
    supabase_service_role_key: str = str(secrets.get("supabase_service_role_key", ""))
    supabase_storage_bucket: str = str(secrets.get("supabase_storage_bucket", "forgeai-documents"))
    jwt_secret_key: str = str(secrets.get("jwt_secret_key", ""))
    gemini_api_key: str = str(secrets.get("gemini_api_key", ""))
    gemini_model: str = str(secrets.get("gemini_model", "gemini-2.5-flash"))
    jwt_algorithm: str = "HS256"
    storage_dir: Path = BACKEND_DIR / "storage"
    max_upload_size_mb: int = 25
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chunk_size: int = 1000
    chunk_overlap: int = 150
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
settings = Settings()
