from __future__ import annotations

from ..config import ai_enabled_for_role, upload_storage_configured, validate_env


def set_required_secrets(monkeypatch, jwt_secret: str, api_secret: str) -> None:
    monkeypatch.setenv("JWT_SECRET", jwt_secret)
    monkeypatch.setenv("API_SECRET_TOKEN", api_secret)
    monkeypatch.setenv("ADMIN_PASSWORD", "test-admin-password")


def test_production_rejects_placeholder_secrets(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    set_required_secrets(
        monkeypatch,
        "change-me-in-production",
        "change-this-before-public-deploy",
    )

    missing = validate_env()

    assert any(item.startswith("JWT_SECRET") for item in missing)
    assert any(item.startswith("API_SECRET_TOKEN") for item in missing)


def test_production_rejects_secrets_shorter_than_32_characters(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    set_required_secrets(monkeypatch, "j" * 31, "a" * 31)

    missing = validate_env()

    assert any(item.startswith("JWT_SECRET") for item in missing)
    assert any(item.startswith("API_SECRET_TOKEN") for item in missing)


def test_production_accepts_high_entropy_secrets(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    set_required_secrets(monkeypatch, "q7W!m3P#v9R@x2L$k8N^c4B&z6T*e1H?", "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*()-_=+[]{}")

    assert validate_env() == []


def test_development_preserves_existing_secret_validation(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("API_SECRET_TOKEN", raising=False)
    monkeypatch.setenv("JWT_SECRET", "change-me-in-production")
    monkeypatch.setenv("ADMIN_PASSWORD", "test-admin-password")

    assert validate_env() == []

def test_ai_feature_gates_default_to_public_off_and_admin_on(monkeypatch):
    monkeypatch.delenv("USER_AI_ENABLED", raising=False)
    monkeypatch.delenv("ADMIN_AI_ENABLED", raising=False)

    assert ai_enabled_for_role("user") is False
    assert ai_enabled_for_role("admin") is True


def test_ai_feature_gates_are_independently_configurable(monkeypatch):
    monkeypatch.setenv("USER_AI_ENABLED", "true")
    monkeypatch.setenv("ADMIN_AI_ENABLED", "false")

    assert ai_enabled_for_role("user") is True
    assert ai_enabled_for_role("admin") is False


def test_ai_provider_configured_accepts_approved_free_routes_only(monkeypatch):
    from ..config import ai_provider_configured

    for k in (
        "OPENROUTER_API_KEY", "USER_OPENROUTER_API_KEY", "ADMIN_OPENROUTER_API_KEY",
        "GEMINI_API_KEY", "USER_GEMINI_API_KEY", "ADMIN_GEMINI_API_KEY",
        "GROQ_API_KEY", "USER_GROQ_API_KEY", "ADMIN_GROQ_API_KEY",
        "COHERE_API_KEY", "USER_COHERE_API_KEY", "ADMIN_COHERE_API_KEY",
        "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_AI_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
    ):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ADMIN_MISTRAL_API_KEY", "legacy-mistral-key")
    monkeypatch.setenv("NVIDIA_API_KEY", "legacy-nvidia-key")

    assert ai_provider_configured() is False
    assert ai_provider_configured("admin") is False

    monkeypatch.setenv("ADMIN_OPENROUTER_API_KEY", "openrouter-key")
    assert ai_provider_configured() is True
    assert ai_provider_configured("admin") is True
    assert ai_provider_configured("user") is False

    monkeypatch.delenv("ADMIN_OPENROUTER_API_KEY", raising=False)
    monkeypatch.setenv("USER_GEMINI_API_KEY", "gemini-free-key")
    assert ai_provider_configured("user") is True


def test_require_ai_key_requires_free_provider_not_paid_only_provider(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.setenv("REQUIRE_AI_KEY", "true")
    for k in (
        "OPENROUTER_API_KEY", "USER_OPENROUTER_API_KEY", "ADMIN_OPENROUTER_API_KEY",
        "GEMINI_API_KEY", "USER_GEMINI_API_KEY", "ADMIN_GEMINI_API_KEY",
        "GROQ_API_KEY", "USER_GROQ_API_KEY", "ADMIN_GROQ_API_KEY",
        "COHERE_API_KEY", "USER_COHERE_API_KEY", "ADMIN_COHERE_API_KEY",
        "CLOUDFLARE_API_TOKEN", "CLOUDFLARE_AI_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID",
    ):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("MISTRAL_API_KEY", "paid-mistral-key")
    monkeypatch.setenv("JWT_SECRET", "valid-test-jwt-secret")

    missing = validate_env()

    assert any("OPENROUTER_API_KEY" in item for item in missing)


def test_s3_storage_alias_is_reported_configured_when_credentials_exist(monkeypatch):
    monkeypatch.setenv("UPLOAD_STORAGE_BACKEND", "s3")
    monkeypatch.delenv("STORAGE_FALLBACK_BACKENDS", raising=False)
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://s3.example.invalid")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "test-access-key")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "test-secret-key")
    monkeypatch.setenv("S3_BUCKET", "test-bucket")

    assert upload_storage_configured() is True


def test_s3_storage_alias_is_not_configured_when_a_required_credential_is_missing(monkeypatch):
    monkeypatch.setenv("UPLOAD_STORAGE_BACKEND", "s3")
    monkeypatch.delenv("STORAGE_FALLBACK_BACKENDS", raising=False)
    monkeypatch.setenv("S3_ENDPOINT_URL", "https://s3.example.invalid")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "test-access-key")
    monkeypatch.delenv("S3_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.setenv("S3_BUCKET", "test-bucket")

    assert upload_storage_configured() is False
