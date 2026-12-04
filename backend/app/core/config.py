from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Defaults to a local SQLite file (seeded from the bundled demo data) so the
    # app runs with no credentials. Set DATABASE_URL for PostgreSQL.
    database_url: str = "sqlite:///./nexora-dev.db"

    # Dev-only default. MUST be overridden via JWT_SECRET_KEY in production.
    jwt_secret_key: str = "dev-only-insecure-jwt-secret-change-me"

    jwt_algorithm: str = "HS256"

    access_token_expire_minutes: int = 60

    auth_cookie_name: str = "nexora_access_token"

    # Comma-separated list of browser origins allowed to call the API.
    cors_origins: str = (
        "http://localhost:3000,"
        "http://localhost:3001,"
        "http://localhost:3002"
    )

    # Optional regex for origins that vary per deployment, such as Vercel
    # preview URLs. Keep it anchored and scoped to your own account: a loose
    # pattern would let any site call this API with the session cookie.
    cors_origin_regex: str = ""

    # Must be "none" when the frontend and API sit on different domains,
    # otherwise the session cookie is never sent cross-site. "none" also
    # requires cookie_secure=true.
    cookie_samesite: str = "lax"

    # Set COOKIE_SECURE=true once the app is served over HTTPS.
    cookie_secure: bool = False

    # AI layer. "heuristic" is free and offline; "claude" bills per call and
    # is only used when anthropic_api_key is also set.
    ai_provider: str = "heuristic"

    anthropic_api_key: str = ""

    ai_model: str = "claude-opus-5"

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]

    class Config:
        env_file = ".env"


settings = Settings()