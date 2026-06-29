from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./approval.db"
    SECRET_KEY: str = "dev-secret-key"

    class Config:
        env_file = ".env"
        extra = "ignore"


settings = Settings()
