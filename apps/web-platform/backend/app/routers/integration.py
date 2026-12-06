from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session
import base64
import hashlib
import hmac
import html
import os
import re
import time
from typing import Optional
from urllib.parse import urlencode

import requests

from .. import schemas, models
from ..cache import rate_limiter
from ..database import get_db
from ..integration_service import (
    import_draft_dict,
    import_drafts_from_folder,
    run_preview_agent,
    sync_default_feeds,
    configured_rss_feeds,
    import_rss_feed,
)
from ..security import require_admin, require_admin_or_agent_service
import json

router = APIRouter()


@router.post("/admin/integration/sync-feeds")
def integration_sync_feeds(
    limit_per_feed: int = Query(default=5, ge=1, le=20),
    ingest_rag: bool = Query(default=True),
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin_or_agent_service),
) -> dict:
    """Import RSS items into intelligence_sources, optionally deferring RAG ingestion."""
    if ingest_rag:
        return sync_default_feeds(db, limit_per_feed=limit_per_feed)
    return sync_default_feeds(db, limit_per_feed=limit_per_feed, ingest_rag=False)


@router.post("/admin/integration/import-drafts")
def integration_import_drafts(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin_or_agent_service),
) -> dict:
    """Import recent JSON drafts from apps/web-platform/backend/agents/data/drafts into brain queue (pending)."""
    return import_drafts_from_folder(db, limit=limit)


@router.post("/admin/integration/import-draft", response_model=schemas.AiMemoryOut)
def integration_import_one_draft(
    payload: schemas.CliDraftImport,
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin_or_agent_service),
) -> schemas.AiMemoryOut:
    memory = import_draft_dict(db, payload.model_dump())
    if not memory:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Draft payload invalid or empty")
    return memory


@router.post("/admin/integration/pipeline-preview")
async def integration_pipeline_preview(
    sync_feeds: bool = Query(default=True),
    import_cli_drafts: bool = Query(default=True),
    run_agent: bool = Query(default=True),
    ingest_rag: bool = Query(default=True),
    feed_limit: int = Query(default=5, ge=1, le=20),
    draft_limit: int = Query(default=5, ge=0, le=50),
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin_or_agent_service),
) -> dict:
    """
    One-shot preview pipeline (never publishes):
    1) Sync default RSS feeds → sources
    2) Import recent CLI drafts → brain pending
    3) Run web agent → new brain pending
    """
    result: dict = {"publish": False, "steps": {}}
    if sync_feeds:
        result["steps"]["sync_feeds"] = sync_default_feeds(db, limit_per_feed=feed_limit)
    if import_cli_drafts and draft_limit > 0:
        result["steps"]["import_drafts"] = import_drafts_from_folder(db, limit=draft_limit)
    if run_agent:
        result["steps"]["agent_run"] = await run_preview_agent(db)
    if ingest_rag:
        from ..rag.ingest import ingest_all_sources

        result["steps"]["rag_ingest"] = ingest_all_sources(db, limit=200)
    return result


# ===== NEW: Feed Management CRUD with Database Persistence =====

@router.get("/admin/integration/feeds")
def list_integration_feeds(db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    """List all feed sources from database."""
    feeds = db.query(models.FeedSource).filter(models.FeedSource.is_active == True).all()
    return {
        "feeds": [
            {
                "id": f.id,
                "url": f.url,
                "title": f.title,
                "category": f.category,
                "trust_level": f.trust_level,
                "is_active": f.is_active,
                "last_scrape_at": f.last_scrape_at.isoformat() if f.last_scrape_at else None,
                "last_scrape_status": f.last_scrape_status,
                "scrape_count": f.scrape_count,
            }
            for f in feeds
        ]
    }


@router.post("/admin/integration/feeds")
def add_integration_feed(
    payload: dict,
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin),
) -> dict:
    """Add a new feed URL to database. Expects JSON { "url": "https://...", "title": "...", "category": "...", "trust_level": "..." }"""
    url = (payload.get("url") or "").strip()
    if not url:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing url")
    
    # Check if feed already exists
    existing = db.query(models.FeedSource).filter(models.FeedSource.url == url).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Feed URL already exists")
    
    title = (payload.get("title") or url).strip()[:255]
    category = (payload.get("category") or "Supply Chain").strip()[:80]
    trust_level = (payload.get("trust_level") or "standard").strip()[:40]
    
    feed = models.FeedSource(
        url=url,
        title=title,
        category=category,
        trust_level=trust_level,
        is_active=True,
    )
    db.add(feed)
    db.commit()
    db.refresh(feed)
    
    return {
        "id": feed.id,
        "url": feed.url,
        "title": feed.title,
        "category": feed.category,
        "trust_level": feed.trust_level,
        "message": "Feed added successfully",
    }


@router.patch("/admin/integration/feeds/{feed_id}")
def update_integration_feed(
    feed_id: int,
    payload: dict,
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin),
) -> dict:
    """Update a feed by ID."""
    feed = db.query(models.FeedSource).filter(models.FeedSource.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feed not found")
    
    if "url" in payload:
        new_url = (payload.get("url") or "").strip()
        if new_url:
            existing = db.query(models.FeedSource).filter(
                models.FeedSource.url == new_url,
                models.FeedSource.id != feed_id
            ).first()
            if existing:
                raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="URL already in use")
            feed.url = new_url
    
    if "title" in payload:
        feed.title = (payload.get("title") or "").strip()[:255]
    
    if "category" in payload:
        feed.category = (payload.get("category") or "Supply Chain").strip()[:80]
    
    if "trust_level" in payload:
        feed.trust_level = (payload.get("trust_level") or "standard").strip()[:40]
    
    if "is_active" in payload:
        feed.is_active = bool(payload.get("is_active"))
    
    db.commit()
    db.refresh(feed)
    
    return {
        "id": feed.id,
        "url": feed.url,
        "title": feed.title,
        "category": feed.category,
        "trust_level": feed.trust_level,
        "is_active": feed.is_active,
        "message": "Feed updated successfully",
    }


@router.delete("/admin/integration/feeds/{feed_id}")
def delete_integration_feed(
    feed_id: int,
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin),
) -> dict:
    """Delete a feed by ID."""
    feed = db.query(models.FeedSource).filter(models.FeedSource.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feed not found")
    
    db.delete(feed)
    db.commit()
    
    return {"message": "Feed deleted successfully", "id": feed_id}


@router.post("/admin/integration/feeds/{feed_id}/scrape")
def scrape_feed(
    feed_id: int,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin),
) -> dict:
    """Manually trigger a scrape for a single feed."""
    feed = db.query(models.FeedSource).filter(models.FeedSource.id == feed_id).first()
    if not feed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Feed not found")
    
    # Update status to scraping
    feed.last_scrape_status = "scraping"
    db.commit()
    
    try:
        # Perform the scrape
        imported, skipped = import_rss_feed(
            db,
            feed.url,
            category=feed.category,
            trust_level=feed.trust_level,
            limit=limit,
        )
        
        # Update feed metadata
        feed.last_scrape_status = "done"
        feed.scrape_count += 1
        feed.last_scrape_at = models.utc_now()
        db.commit()
        db.refresh(feed)
        
        return {
            "feed_id": feed.id,
            "imported": imported,
            "skipped": skipped,
            "status": "done",
            "last_scrape_at": feed.last_scrape_at.isoformat() if feed.last_scrape_at else None,
            "scrape_count": feed.scrape_count,
        }
    except Exception as exc:
        feed.last_scrape_status = "error"
        db.commit()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Scrape failed: {str(exc)}")


@router.get("/admin/integration/feeds/status")
def get_feeds_status(db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    """Get status and last scrape info for all feeds."""
    feeds = db.query(models.FeedSource).all()
    return {
        "feeds": [
            {
                "id": f.id,
                "url": f.url,
                "title": f.title,
                "last_scrape_at": f.last_scrape_at.isoformat() if f.last_scrape_at else None,
                "last_scrape_status": f.last_scrape_status,
                "scrape_count": f.scrape_count,
                "is_active": f.is_active,
            }
            for f in feeds
        ]
    }


# ===== Duplicate Detection Helper =====

def check_duplicate_source(db: Session, title: str, url: Optional[str]) -> bool:
    """Check if a similar source already exists."""
    if url:
        existing = db.query(models.IntelligenceSource).filter(
            models.IntelligenceSource.url == url
        ).first()
        if existing:
            return True
    
    # Check by title similarity (simple substring match)
    existing = db.query(models.IntelligenceSource).filter(
        models.IntelligenceSource.title.ilike(f"%{title[:50]}%")
    ).first()
    return existing is not None


# --- Integration trigger endpoints: email, pdf, webhook ---
@router.post("/admin/integration/trigger-email")
def trigger_email_endpoint(payload: dict, db: Session = Depends(get_db), _: dict = Depends(require_admin)) -> dict:
    """Trigger a test email (queued via Celery if configured). Payload: { to, subject, body? }"""
    actor_id = str((_.get("sub") if isinstance(_, dict) else None) or "unknown-admin")
    if not rate_limiter.allow(f"email:test:{actor_id}", limit=3, window_seconds=3600):
        raise HTTPException(status_code=429, detail="Email test-send quota exceeded; retry later.")
    recipient = payload.get("to")
    subject_value = payload.get("subject", "Test email from Logixa Flow")
    body = payload.get("body", "This is a test email from Logixa Flow.")
    if not isinstance(recipient, str):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A valid recipient email address is required")
    to = recipient.strip()
    if len(to) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", to):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A valid recipient email address is required")
    if not isinstance(subject_value, str):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email subject")
    subject = subject_value.strip()
    if len(subject) > 200 or any(ch in subject for ch in "\r\n"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid email subject")
    if not isinstance(body, str) or len(body) > 20000:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email body exceeds the allowed size")
    try:
        from ..tasks import send_email_task

        # prefer queuing via Celery
        try:
            send_email_task.delay(to, subject, body)
            return {"message": "Email queued"}
        except Exception:
            # fallback to synchronous apply
            res = send_email_task.apply(args=(to, subject, body))
            return {"message": "Email sent (sync)", "result": res.get()}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Email delivery failed") from exc

# Central integration catalog. This controls workflow-library availability only;
# it never mutates provider credentials or disconnects an external account.
INTEGRATION_CATALOG = [
    {"id": "openrouter", "name": "OpenRouter", "category": "AI", "description": "Primary AI model gateway", "required_env": ["OPENROUTER_API_KEY"]},
    {"id": "gemini", "name": "Google Gemini", "category": "AI", "description": "Gemini model provider", "required_env": ["GEMINI_API_KEY"]},
    {"id": "groq", "name": "Groq", "category": "AI", "description": "Low-latency model provider", "required_env": ["GROQ_API_KEY"]},
    {"id": "mistral", "name": "Mistral", "category": "AI", "description": "Mistral model provider", "required_env": ["MISTRAL_API_KEY"]},
    {"id": "cohere", "name": "Cohere", "category": "AI", "description": "Cohere model provider", "required_env": ["COHERE_API_KEY"]},
    {"id": "cloudflare_ai", "name": "Cloudflare AI", "category": "AI", "description": "Cloudflare AI gateway/provider", "required_env": ["CLOUDFLARE_API_TOKEN", "CLOUDFLARE_ACCOUNT_ID"]},
    {"id": "cloudinary", "name": "Cloudinary", "category": "Storage", "description": "Image and media asset storage", "required_env": ["CLOUDINARY_CLOUD_NAME", "CLOUDINARY_API_KEY", "CLOUDINARY_API_SECRET"]},
    {"id": "supabase_storage", "name": "Supabase Storage", "category": "Storage", "description": "Managed object storage", "required_env": ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"]},
    {"id": "backblaze_b2", "name": "Backblaze B2", "category": "Storage", "description": "S3-compatible private object storage", "required_env": ["S3_ENDPOINT_URL", "S3_ACCESS_KEY_ID", "S3_SECRET_ACCESS_KEY", "S3_BUCKET"]},
    {"id": "google_drive", "name": "Google Drive", "category": "Productivity", "description": "OAuth-based document export and backup", "required_env": ["GOOGLE_CLIENT_ID", "GOOGLE_CLIENT_SECRET", "GOOGLE_DRIVE_REFRESH_TOKEN"]},
    {"id": "telegram", "name": "Telegram", "category": "Messaging", "description": "Human approval notifications and callbacks", "required_env": ["TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"]},
    {"id": "qstash", "name": "Upstash QStash", "category": "Automation", "description": "Signed workflow dispatch and delayed jobs", "required_env": ["QSTASH_TOKEN", "QSTASH_CURRENT_SIGNING_KEY", "QSTASH_NEXT_SIGNING_KEY"]},
]


def _integration_catalog_item(db: Session, item: dict) -> dict:
    missing = [key for key in item["required_env"] if not os.getenv(key, "").strip()]
    setting = db.query(models.AppSetting).filter(
        models.AppSetting.key == f"integration_catalog_enabled:{item['id']}"
    ).first()
    configured = not missing
    # Existing configured providers remain available by default; unconfigured
    # providers cannot be enabled until their server-side credentials exist.
    enabled = (setting.value.lower() == "true") if setting else configured
    return {
        "id": item["id"],
        "name": item["name"],
        "category": item["category"],
        "description": item["description"],
        "configured": configured,
        "missing_requirements": len(missing),
        "enabled": bool(configured and enabled),
        "availability_scope": "workflow_library",
    }


@router.get("/admin/integrations/catalog")
def get_integration_catalog(
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin),
) -> dict:
    """Return integration readiness without exposing environment variable names or values."""
    items = [_integration_catalog_item(db, item) for item in INTEGRATION_CATALOG]
    return {"items": items, "scope": "workflow_library"}


@router.patch("/admin/integrations/catalog/{integration_id}")
def set_integration_catalog_enabled(
    integration_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    _: dict = Depends(require_admin),
) -> dict:
    """Enable/disable a configured connector in the workflow module library only."""
    item = next((entry for entry in INTEGRATION_CATALOG if entry["id"] == integration_id), None)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found")
    enabled = payload.get("enabled")
    if not isinstance(enabled, bool):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="enabled must be a boolean")
    current = _integration_catalog_item(db, item)
    if enabled and not current["configured"]:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Configure the provider credentials before enabling it.")
    key = f"integration_catalog_enabled:{integration_id}"
    setting = db.query(models.AppSetting).filter(models.AppSetting.key == key).first()
    if setting is None:
        setting = models.AppSetting(key=key, value=str(enabled).lower())
        db.add(setting)
    else:
        setting.value = str(enabled).lower()
    db.commit()
    return _integration_catalog_item(db, item)


def _drive_env(*names: str) -> str:
    for name in names:
        val = os.getenv(name, "").strip()
        if val:
            return val
    return ""


def _drive_state_secret() -> bytes:
    secret = _drive_env("GOOGLE_OAUTH_STATE_SECRET", "JWT_SECRET", "GOOGLE_CLIENT_SECRET")
    if not secret:
        raise RuntimeError("GOOGLE_OAUTH_STATE_SECRET or JWT_SECRET is required")
    return secret.encode("utf-8")


def _sign_drive_state(ttl_seconds: int = 600) -> str:
    issued = str(int(time.time()))
    sig = hmac.new(_drive_state_secret(), issued.encode("ascii"), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{issued}.{sig}".encode("ascii")).decode("ascii").rstrip("=")


def _verify_drive_state(state: str, max_age_seconds: int = 600) -> bool:
    try:
        padded = state + "=" * (-len(state) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii")
        issued_str, sig = raw.split(".", 1)
        issued = int(issued_str)
    except Exception:
        return False
    if abs(int(time.time()) - issued) > max_age_seconds:
        return False
    try:
        expected = hmac.new(_drive_state_secret(), issued_str.encode("ascii"), hashlib.sha256).hexdigest()
    except RuntimeError:
        return False
    return hmac.compare_digest(sig, expected)


@router.get("/integrations/google-drive/status")
def google_drive_status(
    verify: bool = False,
    _: dict = Depends(require_admin),
) -> dict:
    client_id = _drive_env("GOOGLE_CLIENT_ID", "GOOGLE_DRIVE_CLIENT_ID")
    client_secret = _drive_env("GOOGLE_CLIENT_SECRET", "GOOGLE_DRIVE_CLIENT_SECRET")
    redirect_uri = _drive_env("GOOGLE_DRIVE_REDIRECT_URI", "GOOGLE_REDIRECT_URI")
    refresh_token = _drive_env("GOOGLE_DRIVE_REFRESH_TOKEN", "GOOGLE_REFRESH_TOKEN")
    creds_json = bool(_drive_env("GOOGLE_DRIVE_CREDENTIALS_JSON"))
    payload: dict[str, object] = {
        "oauth_client_configured": bool(client_id and client_secret and redirect_uri),
        "refresh_token_configured": bool(refresh_token),
        "credentials_json_configured": creds_json,
        "redirect_uri": redirect_uri or None,
        "folder_id_configured": bool(_drive_env("GOOGLE_DRIVE_FOLDER_ID", "GOOGLE_DRIVE_EXPORT_FOLDER_ID")),
    }
    if verify:
        if not (client_id and client_secret and refresh_token):
            payload["token_health"] = {"configured": False, "valid": False, "error": "missing_credentials"}
        else:
            try:
                resp = requests.post(
                    "https://oauth2.googleapis.com/token",
                    data={
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "refresh_token": refresh_token,
                        "grant_type": "refresh_token",
                    },
                    timeout=(4, 8),
                )
                if resp.status_code == 200:
                    payload["token_health"] = {"configured": True, "valid": True, "error": None}
                else:
                    data = resp.json() if "json" in resp.headers.get("content-type", "") else {}
                    payload["token_health"] = {
                        "configured": True,
                        "valid": False,
                        "status_code": resp.status_code,
                        "error": str(data.get("error") or f"http_{resp.status_code}"),
                    }
            except requests.RequestException as exc:
                payload["token_health"] = {"configured": True, "valid": False, "error": type(exc).__name__}
    return payload


@router.get("/integrations/google-drive/authorize")
def google_drive_authorize(
    force: bool = False,
    redirect: bool = False,
    _: dict = Depends(require_admin),
):
    client_id = _drive_env("GOOGLE_CLIENT_ID", "GOOGLE_DRIVE_CLIENT_ID")
    client_secret = _drive_env("GOOGLE_CLIENT_SECRET", "GOOGLE_DRIVE_CLIENT_SECRET")
    redirect_uri = _drive_env("GOOGLE_DRIVE_REDIRECT_URI", "GOOGLE_REDIRECT_URI")
    refresh_token = _drive_env("GOOGLE_DRIVE_REFRESH_TOKEN", "GOOGLE_REFRESH_TOKEN")
    if refresh_token and not force:
        return {
            "status": "configured",
            "message": "Google Drive refresh token is already set. Pass ?force=true to re-consent.",
        }
    if not (client_id and client_secret and redirect_uri):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, and GOOGLE_DRIVE_REDIRECT_URI are required",
        )
    params = {
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "https://www.googleapis.com/auth/drive.file",
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": _sign_drive_state(),
    }
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)
    if redirect:
        return RedirectResponse(url=url, status_code=302)
    return {"authorization_url": url, "redirect_uri": redirect_uri}


@router.get("/integrations/google-drive/callback", response_class=HTMLResponse)
def google_drive_callback(code: str, state: str) -> HTMLResponse:
    if not _verify_drive_state(state):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="OAuth state is invalid or expired")
    client_id = _drive_env("GOOGLE_CLIENT_ID", "GOOGLE_DRIVE_CLIENT_ID")
    client_secret = _drive_env("GOOGLE_CLIENT_SECRET", "GOOGLE_DRIVE_CLIENT_SECRET")
    redirect_uri = _drive_env("GOOGLE_DRIVE_REDIRECT_URI", "GOOGLE_REDIRECT_URI")
    if not (client_id and client_secret and redirect_uri):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Google Drive OAuth is not configured")
    try:
        resp = requests.post(
            "https://oauth2.googleapis.com/token",
            data={
                "code": code,
                "client_id": client_id,
                "client_secret": client_secret,
                "redirect_uri": redirect_uri,
                "grant_type": "authorization_code",
            },
            timeout=(5, 15),
        )
    except requests.RequestException as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Google OAuth token exchange failed") from exc
    if resp.status_code >= 400:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Google OAuth token exchange rejected")
    token_data = resp.json()
    refresh_token = str(token_data.get("refresh_token") or "").strip()
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Google did not return a refresh_token; revoke consent and re-authorize.",
        )
    body = (
        "<h2>Logixa Flow Google Drive Authorization Complete</h2>"
        "<p>Copy this refresh token into Render env var <code>GOOGLE_DRIVE_REFRESH_TOKEN</code> "
        "(and update local <code>04_Logixa-Flow_ENV.txt</code>):</p>"
        f"<textarea readonly rows='6' cols='100'>{html.escape(refresh_token)}</textarea>"
    )
    return HTMLResponse(content=body, headers={"Cache-Control": "no-store"})

