import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-5")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

FIRECRAWL_API_URL = os.getenv("FIRECRAWL_API_URL", "http://localhost:3002")
SEARXNG_URL = os.getenv("SEARXNG_URL", "http://localhost:8080")


RESEARCH_DB_HOST = os.getenv("RESEARCH_DB_HOST", "localhost")
RESEARCH_DB_PORT = int(os.getenv("RESEARCH_DB_PORT", "5432"))
RESEARCH_DB_NAME = os.getenv("RESEARCH_DB_NAME", "market_research")
RESEARCH_DB_USER = os.getenv("RESEARCH_DB_USER", "research")
RESEARCH_DB_PASSWORD = os.getenv("RESEARCH_DB_PASSWORD", "research")

MAX_SOURCES = int(os.getenv("MAX_SOURCES", "15"))
TIKA_URL = os.getenv("TIKA_URL", "http://localhost:9998")

# Playwright Browser Configs
PLAYWRIGHT_BROWSER_WS_URL = os.getenv("PLAYWRIGHT_BROWSER_WS_URL", "")
PLAYWRIGHT_CDP_URL = os.getenv("PLAYWRIGHT_CDP_URL", "")

USE_BROWSER_FOR_PDF = os.getenv("USE_BROWSER_FOR_PDF", "true").lower() == "true"
USE_BROWSER_FALLBACK_ON_REQUEST_FAILURE = (
    os.getenv("USE_BROWSER_FALLBACK_ON_REQUEST_FAILURE", "true").lower() == "true"
)

BROWSER_DOWNLOAD_TIMEOUT_MS = int(os.getenv("BROWSER_DOWNLOAD_TIMEOUT_MS", "60000"))
BROWSER_DOWNLOAD_EVENT_TIMEOUT_MS = int(os.getenv("BROWSER_DOWNLOAD_EVENT_TIMEOUT_MS", "3000"))

BROWSER_USER_AGENT = os.getenv(
    "BROWSER_USER_AGENT",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

# Redis Job Queue
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# S3 / MinIO Storage
S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "http://localhost:9000")
S3_ACCESS_KEY = os.getenv("S3_ACCESS_KEY", "minioadmin")
S3_SECRET_KEY = os.getenv("S3_SECRET_KEY", "minioadmin")
S3_BUCKET_NAME = os.getenv("S3_BUCKET_NAME", "market-research-pdfs")
S3_REGION = os.getenv("S3_REGION", "us-east-1")

# Authentication & Sessions
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "market-research-super-secret-jwt-key-2026")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
SESSION_EXPIRE_HOURS = int(os.getenv("SESSION_EXPIRE_HOURS", "72"))
OTP_TTL_MINUTES = int(os.getenv("OTP_TTL_MINUTES", "10"))

# Backwards-compatible aliases used by older code paths
JWT_SECRET = JWT_SECRET_KEY
OTP_EXPIRE_MINUTES = OTP_TTL_MINUTES

# Email OTP Settings
MAIL_HOST = os.getenv("MAIL_HOST", os.getenv("SMTP_HOST", ""))
MAIL_PORT = int(os.getenv("MAIL_PORT", os.getenv("SMTP_PORT", "587")))
MAIL_USER = os.getenv("MAIL_USER", os.getenv("SMTP_USER", ""))
MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", os.getenv("SMTP_PASSWORD", ""))
MAIL_FROM = os.getenv("MAIL_FROM", os.getenv("SMTP_FROM", "noreply@marketresearch.agent"))

# Backwards-compatible aliases
SMTP_HOST = MAIL_HOST
SMTP_PORT = MAIL_PORT
SMTP_USER = MAIL_USER or MAIL_FROM
SMTP_PASSWORD = MAIL_PASSWORD
SMTP_FROM = MAIL_FROM

# Admin setup
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@example.com")
