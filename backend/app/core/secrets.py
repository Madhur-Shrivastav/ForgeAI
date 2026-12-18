
import json
from pathlib import Path

SECRETS_PATH = Path(__file__).resolve().parents[2] / "secrets.json"


def load_secrets() -> dict:
    if not SECRETS_PATH.exists():
        raise FileNotFoundError(
            f"Missing secrets.json at {SECRETS_PATH}"
        )

    try:
        data = json.loads(
            SECRETS_PATH.read_text(encoding="utf-8")
        )
    except json.JSONDecodeError as exc:
        raise ValueError("Invalid JSON in secrets.json") from exc

    if not isinstance(data, dict):
        raise ValueError("secrets.json must contain a JSON object.")

    required = [
        "supabase_url",
        "supabase_service_role_key",
        "jwt_secret_key"
    ]

    missing = [key for key in required if not data.get(key)]

    if missing:
        raise ValueError(
            f"Missing credentials: {', '.join(missing)}"
        )

    return data


# This variable is imported by config.py
secrets = load_secrets()
