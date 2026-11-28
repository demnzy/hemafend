from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    database_url: str = "sqlite:///./hemafend.db"
    cors_origins: str = "http://localhost:5173,http://localhost:5174"

    # Telecom escalation: mock | twilio | africastalking
    telecom_provider: str = "mock"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    africastalking_username: str = ""
    africastalking_api_key: str = ""

    # Small LLM tip engine: rule | ollama
    slm_provider: str = "rule"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:0.5b"

    model_config = {"env_file": ".env", "extra": "ignore"}


settings = Settings()
