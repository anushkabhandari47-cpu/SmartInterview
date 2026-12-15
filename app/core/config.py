import os
import secrets
from pathlib import Path

# SmartInterview Core Configuration
BASE_DIR = Path(__file__).resolve().parent.parent.parent


def _load_dotenv(path: Path) -> None:
    """Load simple KEY=VALUE entries without overriding process environment."""
    if not path.is_file():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, value = line.partition("=")
        key = key.strip()
        if not separator or not key or key in os.environ:
            continue
        value = value.strip()
        if value.startswith(("'", '"')):
            quote = value[0]
            closing_quote = value.find(quote, 1)
            if closing_quote >= 0:
                value = value[1:closing_quote]
        elif " #" in value:
            value = value.split(" #", 1)[0].rstrip()
        os.environ[key] = value


_load_dotenv(BASE_DIR / ".env")

KNOWLEDGE_BASE_DIR = Path(os.getenv("KNOWLEDGE_BASE_DIR", BASE_DIR / "knowledge_base"))
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'smartinterview.db'}")


def _resolve_secret_key() -> str:
    """Resolve the JWT signing key.

    Priority order (never hardcode a real production secret):
      1. ``SECRET_KEY`` environment variable (recommended for every deployment).
      2. A locally generated key persisted to ``.secret_key`` (git-ignored) so that
         development tokens remain valid across restarts.
      3. A static, clearly-labeled development fallback (last resort).
    """
    env_key = os.getenv("SECRET_KEY", "").strip()
    if env_key:
        return env_key

    dev_key_file = BASE_DIR / ".secret_key"
    try:
        if dev_key_file.exists():
            existing = dev_key_file.read_text(encoding="utf-8").strip()
            if existing:
                return existing
        generated = secrets.token_urlsafe(48)
        dev_key_file.write_text(generated, encoding="utf-8")
        return generated
    except Exception:
        # Never crash on startup because of key resolution.
        return "smartinterview-insecure-dev-fallback-please-set-SECRET_KEY"


SECRET_KEY = _resolve_secret_key()
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 60 * 24))  # 24 hours

# Optional external LLM configuration (SmartInterview runs fully locally without it).
# When unset, the deterministic local question-generation / evaluation pipeline is used.
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "local").strip().lower()
LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "").strip()

PROJECT_NAME = "SmartInterview"
API_VERSION = "1.0.0"

# SMTP & Email Configuration
SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "noreply@smartinterview.ai")
SMTP_TLS = os.getenv("SMTP_TLS", "True").lower() in ("true", "1", "yes")
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")

# Admin Default Configuration (for initial one-time bootstrap via .env)
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "").strip()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()
ADMIN_NAME = os.getenv("ADMIN_NAME", "System Administrator").strip()

CORS_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://localhost:5174",
    "http://localhost:8000",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "http://127.0.0.1:5174",
    "http://127.0.0.1:8000",
    "https://smart-interview-two.vercel.app",
]
