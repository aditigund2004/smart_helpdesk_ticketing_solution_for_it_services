"""Application configuration loaded from environment variables and dotenv files."""
import os
from pathlib import Path
from urllib.parse import unquote, urlparse

from dotenv import dotenv_values


_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_ENVIRONMENTS = {"development", "testing", "production"}


def _load_environment():
    base_values = dotenv_values(_PROJECT_ROOT / ".env")
    environment = (
        os.environ.get("APP_ENV")
        or base_values.get("APP_ENV")
        or "development"
    ).strip().lower()
    if environment not in _ENVIRONMENTS:
        raise RuntimeError("APP_ENV must be development, testing, or production.")

    specific_values = dotenv_values(_PROJECT_ROOT / f".env.{environment}")
    existing_environment = set(os.environ)
    for key, value in {**base_values, **specific_values}.items():
        if key not in existing_environment and value is not None:
            os.environ[key] = value
    os.environ["APP_ENV"] = environment
    return environment


_APP_ENV = _load_environment()


def _mysql_settings():
    """Read MySQL credentials from DATABASE_URL or MYSQL_* variables."""
    url = os.getenv("DATABASE_URL", "").strip()
    if url:
        try:
            parsed = urlparse(url)
            port = parsed.port
        except ValueError:
            raise RuntimeError("DATABASE_URL is malformed.") from None
        if parsed.scheme not in ("mysql", "mysql+pymysql", "mysql+mysqlconnector"):
            raise RuntimeError("DATABASE_URL must use a MySQL URL scheme.")
        database = parsed.path.lstrip("/")
        if not database:
            raise RuntimeError("DATABASE_URL must include a MySQL database name.")
        if parsed.hostname and parsed.username and (
            parsed.hostname.lower() != "host" and parsed.username.lower() != "user"
        ):
            return {
                "host": parsed.hostname,
                "port": port or 3306,
                "user": unquote(parsed.username),
                "password": unquote(parsed.password or ""),
                "database": database,
            }
        if not parsed.hostname or not parsed.username:
            raise RuntimeError(
                "DATABASE_URL must include a MySQL host, username, and database name."
            )
        # Starter URLs sometimes contain literal "host" and "user" placeholders.
        # In that case, use explicit MYSQL_* values rather than sample credentials.

    try:
        port = int(os.getenv("MYSQL_PORT", "3306"))
    except ValueError:
        raise RuntimeError("MYSQL_PORT must be a valid port number.") from None

    return {
        "host": os.getenv("MYSQL_HOST", "").strip(),
        "port": port,
        "user": os.getenv("MYSQL_USER", "").strip(),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DB", "").strip(),
    }


def _as_bool(name, default):
    value = os.getenv(name)
    if value is None:
        return default
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} must be a boolean value.")


_DB = _mysql_settings()


class Config:
    APP_ENV = _APP_ENV
    DEBUG = _as_bool("FLASK_DEBUG", _APP_ENV == "development")
    FLASK_HOST = os.getenv("FLASK_HOST", "127.0.0.1")
    FLASK_PORT = int(os.getenv("FLASK_PORT", "5000"))
    SECRET_KEY = os.getenv("SECRET_KEY", "")

    MYSQL_HOST = _DB["host"]
    MYSQL_PORT = _DB["port"]
    MYSQL_USER = _DB["user"]
    MYSQL_PASSWORD = _DB["password"]
    MYSQL_DB = _DB["database"]
    MYSQL_CURSORCLASS = "DictCursor"

    MAIL_SERVER = os.getenv("MAIL_SERVER", "").strip()
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = _as_bool("MAIL_USE_TLS", True)
    MAIL_USE_SSL = _as_bool("MAIL_USE_SSL", False)
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER") or MAIL_USERNAME or None

    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024

    SAAS_SUPER_ADMIN_EMAIL = os.getenv("SAAS_SUPER_ADMIN_EMAIL")
    SAAS_SUPER_ADMIN_PASSWORD = os.getenv("SAAS_SUPER_ADMIN_PASSWORD")
    SAAS_SUPER_ADMIN_NAME = os.getenv("SAAS_SUPER_ADMIN_NAME", "Platform Owner")

    SESSION_COOKIE_SECURE = _as_bool(
        "SESSION_COOKIE_SECURE", _APP_ENV == "production"
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")

    @classmethod
    def validate(cls):
        if len(cls.SECRET_KEY) < 32 or cls.SECRET_KEY.lower().startswith(
            ("change-this", "replace-with", "your-secret")
        ):
            raise RuntimeError(
                "SECRET_KEY must be configured with a random value of at least 32 characters."
            )

        missing_database_settings = [
            name
            for name, value in (
                ("MYSQL_HOST", cls.MYSQL_HOST),
                ("MYSQL_USER", cls.MYSQL_USER),
                ("MYSQL_DB", cls.MYSQL_DB),
            )
            if not value
        ]
        if missing_database_settings:
            raise RuntimeError(
                "Configure DATABASE_URL or the required MYSQL_* settings: "
                + ", ".join(missing_database_settings)
                + "."
            )
        if not 1 <= cls.MYSQL_PORT <= 65535:
            raise RuntimeError("MYSQL_PORT must be between 1 and 65535.")
        if cls.APP_ENV == "production":
            if cls.MYSQL_USER.lower() == "root" or not cls.MYSQL_PASSWORD:
                raise RuntimeError(
                    "Production requires a dedicated MySQL user and non-empty password."
                )
            if cls.DEBUG or not cls.SESSION_COOKIE_SECURE:
                raise RuntimeError(
                    "Production requires FLASK_DEBUG=false and SESSION_COOKIE_SECURE=true."
                )
        if not 1 <= cls.MAIL_PORT <= 65535:
            raise RuntimeError("MAIL_PORT must be between 1 and 65535.")

        mail_values = (cls.MAIL_SERVER, cls.MAIL_USERNAME, cls.MAIL_PASSWORD)
        if any(mail_values) and not all(mail_values):
            raise RuntimeError(
                "Email configuration is incomplete; set MAIL_SERVER, MAIL_USERNAME, "
                "and MAIL_PASSWORD together."
            )

        if cls.MAIL_USE_TLS and cls.MAIL_USE_SSL:
            raise RuntimeError("Configure only one of MAIL_USE_TLS or MAIL_USE_SSL.")
