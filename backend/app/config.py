from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    openai_api_key: str = ""
    supabase_db_url: str = ""  # Supabase project's direct Postgres connection string
    supabase_url: str = ""  # optional — reserved for a future supabase-py use (realtime/storage)
    supabase_anon_key: str = ""  # optional, safe for client exposure — reserved for future use
    supabase_secret_key: str = ""  # server-side only, never expose to the frontend — reserved for future use
    pinecone_api_key: str = ""
    pinecone_index_name: str = "trendpulse-trends"
    clerk_secret_key: str = ""
    clerk_publishable_key: str = ""
    gamma_api_key: str = ""  # public-api.gamma.app — required for Generate Report; unset -> 503

    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536
    chat_model: str = "gpt-4o"
    classifier_model: str = "gpt-4o-mini"
    # Fast/cost-optimized tier of OpenAI's current image generation lineup (2026-09-08 release) —
    # used for per-trend illustrative imagery, where "flare" trades a little fidelity most users
    # won't notice on a small card thumbnail for materially lower cost/latency than "sunburst".
    image_model: str = "gpt-image-2.5-flare"


settings = Settings()
