"""Runtime defaults shared by all entry points."""
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from dotenv import dotenv_values


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
INDEX = DATA / "index.json"
QDRANT = DATA / "qdrant"
COLLECTION = "scripture_v1"
EMBED_MODEL = "snowflake-arctic-embed:latest"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "

GITA_SOURCE = (
    "https://raw.githubusercontent.com/ravisiyer/gita-data/"
    "710247be849cd03009e42a75b16d7cc7635a2bfb/data/v1/"
)
QURAN_SOURCE = (
    "https://raw.githubusercontent.com/risan/quran-json/"
    "6523a9ad3b73bb7e8cb3a9cdf0ea774b8bab3123/data/extra/english_pickthall.json"
)
BIBLE_SOURCE = (
    "https://raw.githubusercontent.com/midvash/bible-data/"
    "9586bd8228a747962df1ee8692730422fb7eb2ec/versions/en/web/web.json"
)
SETTINGS = {
    "gita": (384, 88, "Purohit", GITA_SOURCE + "translation.json"),
    "quran": (448, 80, "Pickthall", QURAN_SOURCE),
    "bible": (320, 56, "WEB", BIBLE_SOURCE),
}


RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
HISTORY_MESSAGES = 12
CANDIDATE_LIMIT = 12
SCOPED_CANDIDATE_LIMIT = 6
PASSAGE_LIMIT = 4
SCOPED_PASSAGE_LIMIT = 2
UNCITED_ANSWER = "I couldn't produce a cited answer."


DIMENSIONS = 1024
BM25_K1 = 1.2
BM25_B = 0.75
RRF_K = 60
LOCAL = "llama3.2:latest"
DEFAULT_CHAT = "glm_4_7_flash"
GLM_MODEL = "@cf/zai-org/glm-4.7-flash"


# Read settings without exporting credentials.
def setting(key, default=""):
    return (os.getenv(key) or dotenv_values(ROOT / "backend" / ".env").get(key) or default).strip()


class ConfigurationError(ValueError):
    """Safe configuration error for API clients."""


# Reject obsolete overrides without disclosing values.
def models(encoder=None, chat_model=None):
    if (encoder or setting("EMBEDDING_MODEL", "snowflake")) != "snowflake":
        raise ConfigurationError("EMBEDDING_MODEL must be snowflake.")
    if setting("QUERY_STRATEGY", "legacy") != "legacy":
        raise ConfigurationError("Remove the retired QUERY_STRATEGY override.")
    name = chat_model or setting("CHAT_MODEL", DEFAULT_CHAT)
    if name not in (DEFAULT_CHAT, LOCAL):
        raise ConfigurationError("CHAT_MODEL must be glm_4_7_flash or llama3.2:latest.")
    return "snowflake", name


# Publish complete files in one step.
def write_bytes(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        pending = Path(temporary.name)
        try:
            temporary.write(content)
            temporary.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)
