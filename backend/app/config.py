from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    environment: str = "development"
    database_url: str = "sqlite:///./nyaya.db"
    session_secret: str = "development-only-change-this-secret-before-deploying"
    session_ttl_seconds: int = 3600
    auto_create_schema: bool = True
    cors_origins: tuple[str, ...] = ("http://localhost:5173",)

    @classmethod
    def from_env(cls) -> "Settings":
        origins = os.getenv("NYAYA_CORS_ORIGINS", "http://localhost:5173")
        environment = os.getenv("NYAYA_ENV", "development").lower()
        auto_create = os.getenv("NYAYA_AUTO_CREATE_SCHEMA", "false" if environment == "production" else "true")
        return cls(
            environment=environment,
            database_url=os.getenv("NYAYA_DATABASE_URL", "sqlite:///./nyaya.db"),
            session_secret=os.getenv(
                "NYAYA_SESSION_SECRET", "development-only-change-this-secret-before-deploying"
            ),
            session_ttl_seconds=int(os.getenv("NYAYA_SESSION_TTL_SECONDS", "3600")),
            auto_create_schema=auto_create.strip().lower() not in {"0", "false", "no"},
            cors_origins=tuple(item.strip() for item in origins.split(",") if item.strip()),
        )

    def validate(self) -> None:
        if self.environment == "production":
            if self.session_secret.startswith("development-only-") or len(self.session_secret) < 32:
                raise ValueError("Set NYAYA_SESSION_SECRET to a random secret of at least 32 characters")
            if self.database_url.startswith("sqlite:"):
                raise ValueError("Production requires PostgreSQL; SQLite is for local development only")
            if self.auto_create_schema:
                raise ValueError("Production must run Alembic migrations and disable NYAYA_AUTO_CREATE_SCHEMA")
        if self.session_ttl_seconds < 300:
            raise ValueError("NYAYA_SESSION_TTL_SECONDS must be at least 300")
