from __future__ import annotations

import os


AI_PROVIDER_ENV_KEYS = (
    "GEMINI_API_KEY",
    "OPENROUTER_API_KEY",
    "GROQ_API_KEY",
    "CEREBRAS_API_KEY",
    "MISTRAL_API_KEY",
    "COHERE_API_KEY",
    "NVIDIA_NIM_API_KEY",
)
S3_ENV_KEYS = ("S3_ENDPOINT_URL", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY", "S3_BUCKET")

# Server-side AI safety controls. These default to enabled so production does not
# require a deployment-time opt-in to protect provider-bound prompts and outputs.

def ai_enabled_for_role(role: str) -> bool:
    """Return whether AI generation is enabled for a public role or admin role."""
    normalized_role = (role or "user").strip().lower()
    env_key = "ADMIN_AI_ENABLED" if normalized_role == "admin" else "USER_AI_ENABLED"
    default = "true" if normalized_role == "admin" else "false"
    return os.getenv(env_key, default).strip().lower() in {"1", "true", "yes", "on"}


def ai_feature_status() -> dict[str, bool]:
    """Expose safe feature-gate state without exposing provider credentials."""
    return {
        "user_ai_enabled": ai_enabled_for_role("user"),
        "admin_ai_enabled": ai_enabled_for_role("admin"),
    }

PII_REDACTION_ENABLED = os.getenv("ENABLE_PII_REDACTION", "true").lower() != "false"
PROMPT_SANITIZER_LEVEL = os.getenv("PROMPT_SANITIZER_LEVEL", "moderate").strip().lower() or "moderate"


def resolve_ai_key_for_role(role: str, provider_env_key: str) -> str:
    """Resolve a role-aware provider key with a clear user/admin split.

    Role-specific keys are preferred so public user flows and admin/agent flows can
    use separate credentials without leaking admin access into the public assistant.
    """
    normalized_role = (role or "").strip().lower()
    if normalized_role in {"user", "admin"}:
        role_key = f"{normalized_role.upper()}_{provider_env_key}"
        value = clean_env_value(role_key)
        if value:
            return value
    value = clean_env_value(provider_env_key)
    return value or ""


def clean_env_value(key: str) -> str:
    value = os.getenv(key, "")
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
        value = value[1:-1].strip()
    return value


def env_configured(key: str) -> bool:
    return bool(clean_env_value(key))


def _secret_entropy_ok(value: str) -> bool:
    import math
    from collections import Counter
    if len(value) < 32 or len(set(value)) < 12:
        return False
    counts = Counter(value)
    entropy = -sum((count / len(value)) * math.log2(count / len(value)) for count in counts.values())
    return entropy >= 3.5


def _is_placeholder_secret(value: str | None) -> bool:
    if not value:
        return True
    return value.strip().lower().startswith(("change-", "replace-", "your-", "generate-"))


def ai_provider_configured(role: str | None = None) -> bool:
    """Return whether at least one approved zero-cost free-tier AI route has credentials."""
    free_keys = ("GEMINI_API_KEY", "OPENROUTER_API_KEY", "GROQ_API_KEY", "COHERE_API_KEY")
    has_cf = bool(
        (resolve_ai_key_for_role(role or "admin", "CLOUDFLARE_AI_API_TOKEN") or resolve_ai_key_for_role(role or "admin", "CLOUDFLARE_API_TOKEN"))
        and clean_env_value("CLOUDFLARE_ACCOUNT_ID")
    )
    if role:
        return has_cf or any(bool(resolve_ai_key_for_role(role, k)) for k in free_keys)
    return has_cf or any(
        env_configured(prefix + k)
        for k in free_keys
        for prefix in ("", "USER_", "ADMIN_")
    )


def upload_storage_configured() -> bool:
    """Return true when the configured file-routing backends are usable."""
    configured = {
        "cloudinary": all(env_configured(key) for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET")),
        "supabase": all(env_configured(key) for key in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_STORAGE_BUCKET")),
        "b2": all(env_configured(key) for key in S3_ENV_KEYS),
        "google_drive": env_configured("GOOGLE_DRIVE_CREDENTIALS_JSON")
        or (
            (env_configured("GOOGLE_CLIENT_ID") or env_configured("GOOGLE_DRIVE_CLIENT_ID"))
            and (env_configured("GOOGLE_CLIENT_SECRET") or env_configured("GOOGLE_DRIVE_CLIENT_SECRET"))
            and (env_configured("GOOGLE_DRIVE_REFRESH_TOKEN") or env_configured("GOOGLE_REFRESH_TOKEN"))
        ),
    }
    primary = os.getenv("UPLOAD_STORAGE_BACKEND", "local").strip().lower()
    fallbacks = [item.strip().lower() for item in os.getenv("STORAGE_FALLBACK_BACKENDS", "").split(",") if item.strip()]
    if primary == "local":
        return True

    # S3-compatible services (AWS S3, Backblaze B2, and Cloudflare R2) share
    # the same credential contract and storage adapter. Normalize aliases so
    # the health check agrees with validate_env() and the actual storage router.
    def backend_key(name: str) -> str:
        return "b2" if name in {"b2", "r2", "s3"} else name

    required_backends = [backend_key(item) for item in [primary, *fallbacks] if item != "google_drive"]
    primary_key = backend_key(primary)
    return all(configured.get(item, False) for item in required_backends) and bool(configured.get(primary_key, False))


def validate_env() -> list[str]:
    """Validate required environment variables."""
    required = ["JWT_SECRET"]
    
    missing = [key for key in required if not env_configured(key)]
    if os.getenv("REQUIRE_AI_KEY", "false").lower() == "true" and not ai_provider_configured("user") and not ai_provider_configured("admin"):
        missing.append("OPENROUTER_API_KEY, USER_OPENROUTER_API_KEY, or ADMIN_OPENROUTER_API_KEY (required by the free-only AI cost policy)")
    
    # Production-specific checks
    is_production = os.getenv("ENVIRONMENT", "development").lower() in {"production", "prod"}
    if is_production:
        for key in ("JWT_SECRET", "API_SECRET_TOKEN"):
            secret = clean_env_value(key)
            if _is_placeholder_secret(secret):
                missing.append(f"{key} (must be configured safely in production)")
            elif not _secret_entropy_ok(secret):
                missing.append(f"{key} (must be at least 32 characters, 12 distinct characters, and 3.5 bits/character entropy)")

        celery_enabled = os.getenv("CELERY_ENABLED", "false").lower() == "true"
        if celery_enabled and not env_configured("REDIS_URL"):
            missing.append("REDIS_URL (required when CELERY_ENABLED=true)")

        qstash_enabled = env_configured("QSTASH_TOKEN") or env_configured("QSTASH_DESTINATION_URL")
        if qstash_enabled:
            for key in ("QSTASH_TOKEN", "QSTASH_DESTINATION_URL", "QSTASH_CURRENT_SIGNING_KEY", "QSTASH_NEXT_SIGNING_KEY"):
                if not env_configured(key):
                    missing.append(f"{key} (required when QStash is enabled)")

        storage_backend = os.getenv("UPLOAD_STORAGE_BACKEND", "local").strip().lower()
        fallback_backends = [item.strip().lower() for item in os.getenv("STORAGE_FALLBACK_BACKENDS", "").split(",") if item.strip()]
        storage_backends = [storage_backend, *[item for item in fallback_backends if item != storage_backend]]
        for backend in storage_backends:
            if backend == "cloudinary":
                for key in ("CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"):
                    if not env_configured(key):
                        missing.append(f"{key} (required for Cloudinary storage)")
            elif backend == "supabase":
                for key in ("SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_STORAGE_BUCKET"):
                    if not env_configured(key):
                        missing.append(f"{key} (required for Supabase Storage)")
            elif backend in {"b2", "r2", "s3"}:
                for key in S3_ENV_KEYS:
                    if not env_configured(key):
                        missing.append(f"{key} (required for S3-compatible storage fallback)")

    return missing


def telegram_configured() -> bool:
    return bool(clean_env_value("TELEGRAM_BOT_TOKEN") and clean_env_value("TELEGRAM_CHAT_ID"))


def telegram_enabled() -> bool:
    return clean_env_value("TELEGRAM_ENABLED").lower() in {"1", "true", "yes", "on"}


def provider_env_status() -> list[dict[str, str | bool]]:
    """Return safe, redacted provider configuration status for admin UI."""
    providers = [
        {
            "key": "gemini",
            "label": "Google Gemini (Free Tier)",
            "active": True,
            "env": "GEMINI_API_KEY",
            "required": False,
        },
        {
            "key": "openrouter",
            "label": "OpenRouter (:free Tier)",
            "active": True,
            "env": "OPENROUTER_API_KEY",
            "required": False,
        },
        {
            "key": "cloudflare",
            "label": "Cloudflare Workers AI (Free Tier)",
            "active": bool(env_configured("CLOUDFLARE_ACCOUNT_ID")),
            "env": "CLOUDFLARE_API_TOKEN",
            "required": False,
            "configured_override": bool((env_configured("CLOUDFLARE_AI_API_TOKEN") or env_configured("CLOUDFLARE_API_TOKEN")) and env_configured("CLOUDFLARE_ACCOUNT_ID")),
        },
        {
            "key": "groq",
            "label": "Groq LPU (Free Tier)",
            "active": True,
            "env": "GROQ_API_KEY",
            "required": False,
        },
        {
            "key": "cerebras",
            "label": "Cerebras AI (inactive by cost policy)",
            "active": False,
            "env": "CEREBRAS_API_KEY",
            "required": False,
        },
        {
            "key": "mistral",
            "label": "Mistral AI (inactive by cost policy)",
            "active": False,
            "env": "MISTRAL_API_KEY",
            "required": False,
        },
        {
            "key": "cohere",
            "label": "Cohere Trial AI (Free Tier)",
            "active": True,
            "env": "COHERE_API_KEY",
            "required": False,
        },
        {
            "key": "nvidia",
            "label": "NVIDIA NIM (inactive by cost policy)",
            "active": False,
            "env": "NVIDIA_NIM_API_KEY",
            "required": False,
        },
        {
            "key": "huggingface",
            "label": "Hugging Face Moderation (opt-in only)",
            "active": os.getenv("HF_MODERATION_ENABLED", "false").lower() == "true",
            "env": "HUGGINGFACE_API_KEY",
            "required": False,
        },
        {
            "key": "redis",
            "label": "Redis Cache",
            "env": "REDIS_URL",
            "required": False,
        },
        {
            "key": "upload_storage",
            "label": "Upload Storage",
            "env": "UPLOAD_STORAGE_BACKEND",
            "required": False,
            "configured_override": upload_storage_configured(),
        },
        {
            "key": "jwt",
            "label": "JWT Secret",
            "env": "JWT_SECRET",
            "required": True,
        },
        {
            "key": "scheduler",
            "label": "Scheduler",
            "env": "ENABLE_SCHEDULER",
            "required": False,
        },
        {
            "key": "telegram",
            "label": "Telegram Bot Alerts",
            "env": "TELEGRAM_BOT_TOKEN",
            "required": False,
            "configured_override": telegram_configured(),
        },
    ]

    status: list[dict[str, str | bool]] = []
    for provider in providers:
        env_name = str(provider["env"])
        configured = bool(provider.get("configured_override", env_configured(env_name) or env_configured(f"USER_{env_name}") or env_configured(f"ADMIN_{env_name}")))
        active = bool(provider.get("active", True))
        status.append(
            {
                "key": str(provider["key"]),
                "label": str(provider["label"]),
                "env": env_name,
                "configured": configured,
                "active": active,
                "required": bool(provider["required"]),
                "state": "inactive" if not active else ("ready" if configured else ("missing" if provider["required"] else "fallback")),
            }
        )
    return status
