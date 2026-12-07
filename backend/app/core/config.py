from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Akasha API"
    app_version: str = "0.1.0"
    environment: str = "local"
    debug: bool = Field(default=False, validation_alias="APP_DEBUG")
    api_prefix: str = "/api"

    # Azure OpenAI v1 endpoint (https://<resource>.openai.azure.com/openai/v1/) and its key,
    # used for chat, the interview agent and embeddings
    azure_openai_base_url: str = ""
    azure_openai_api_key: SecretStr = SecretStr("")
    # deployment names. ingestion saves embed_model's name on each document and chat search only
    # uses documents embedded with the same one. it must return 1536 numbers (the chunks table)
    chat_model: str = "gpt-chat-latest"
    embed_model: str = "text-embedding-ada-002"
    # chat search over indexed documents (app/services/retrieval.py)
    retrieval_top_k: int = 5
    # below this cosine similarity the chat refuses without calling a model. from the live eval
    # with text-embedding-ada-002 (uv run pytest -m live -s): off-topic questions scored
    # 0.71-0.77, answerable ones 0.81-0.90. set it again when the embedding model changes
    similarity_cutoff: float = 0.78
    # most chunks the embedding map projects (app/services/EmbeddingMap). it runs umap
    # on request, which gets slow past about 10k
    embedding_map_max_points: int = Field(default=10_000, ge=1, le=50_000)
    # both spellings of the frontend's address, browsers treat them as different origins
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    database_url: str = Field(
        default="postgresql://app:app_local_only@localhost:5432/appdb",
        repr=False,
    )

    # .env can use postgresql:// or postgresql+psycopg://, sqlalchemy needs the driver name
    # (otherwise it looks for psycopg2)
    @property
    def sqlalchemy_url(self) -> str:
        return "postgresql+psycopg://" + self.database_url.partition("://")[2]

    # saves each user's chats (app/services/ChatStorage). analytics is read from them,
    # so turning this off also stops new analytics
    chat_history_enabled: bool = True
    # gaps longer than this between questions count as a break, not as time in chat
    chat_idle_minutes: int = 5
    # how many earlier messages of a chat the model gets as context. at most 99: cloud_chat
    # takes 100 messages, and the new question is one of them
    chat_history_messages: int = Field(default=10, ge=0, le=99)
    # most document text the model gets per question, for attached documents and search
    # results alike (about 25k tokens, roughly 4 characters a token)
    max_context_chars: int = Field(default=100_000, ge=1000)
    # RAPTOR summary trees per persona (app/services/raptor.py). a persona with fewer chunks
    # than this gets no tree, and one tree costs at most this many summary calls to the model
    raptor_min_chunks: int = Field(default=6, ge=2)
    raptor_max_summaries: int = Field(default=20, ge=1)
    # persona chats let the model plan their searches first (app/services/persona_agent.py),
    # at most this many a question. off, a persona chat searches the question once like before
    agent_enabled: bool = True
    agent_max_searches: int = Field(default=3, ge=1, le=5)

    storage_root: str = "data"

    # where uploads actually live. a relative storage_root counts from backend/,
    # not from wherever the server was started (docker sets an absolute /data)
    @property
    def storage_path(self) -> Path:
        root = Path(self.storage_root)
        return root if root.is_absolute() else BACKEND_DIR / root

    # uploads bigger than this get a 413
    max_upload_mb: int = 25
    # files in one upload request. starlette's form parser refuses more than 1000 anyway
    max_upload_files: int = Field(default=1000, ge=1, le=1000)
    # a .zip upload: its own size, and the most it may unpack to and hold
    max_zip_mb: int = 200
    max_zip_files: int = 500

    # Optional deployment for the short document suggestions request.
    assessment_model: str = ""  # blank reuses CHAT_MODEL; set a faster deployed model here

    # my jwt settings, the real secret lives in .env
    jwt_secret_key: str = "local-dev-only-secret-change-me-in-env-file"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # the interview agent ends the interview at whichever limit comes first. each topic gets
    # an equal share of the questions
    interview_max_questions: int = Field(default=20, ge=1)
    interview_max_minutes: int = Field(default=20, ge=1)


@lru_cache
def get_settings() -> Settings:
    return Settings()
