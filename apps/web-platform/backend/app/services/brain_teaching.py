"""Quota-safe Unified Brain helpers for Logixa-Flow (Soul + Memories + RAG + /teach)."""
from __future__ import annotations

import re
from uuid import uuid4

from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models
from ..rag.search import build_rag_context

_TEACH_PREFIX_RE = re.compile(
    r"^(?:/teach|remember(?:[ \t]+that)?|မှတ်ထားပါ|မှတ်ထား)(?:[ \t]*[:：\-][ \t]*|[ \t]+|$)",
    re.IGNORECASE,
)
_KV_RE = re.compile(
    r"^([A-Za-z0-9_.\-](?:[A-Za-z0-9_.\- ]{0,38}[A-Za-z0-9_.\-])?)[ \t]*[=:][ \t]*(.+)$"
)


def is_teach_command(text: str) -> bool:
    return bool(_TEACH_PREFIX_RE.match((text or "").strip()))


def parse_teach_instruction(
    text: str,
    mode: str = "auto",
    key: str | None = None,
    title: str | None = None,
) -> dict[str, str]:
    cleaned = _TEACH_PREFIX_RE.sub("", (text or "").strip(), count=1).strip() or (text or "").strip()
    explicit_key = (key or "").strip()

    if mode == "note":
        return {"target": "note", "title": (title or "").strip() or cleaned.splitlines()[0][:100], "content": cleaned}

    if explicit_key or mode == "rule":
        slug = re.sub(r"[^a-z0-9]+", "_", (explicit_key or cleaned[:40]).lower()).strip("_") or "user_rule"
        kv_match = _KV_RE.match(cleaned)
        value = kv_match.group(2).strip() if kv_match and not explicit_key else cleaned
        return {"target": "rule", "key": slug[:120], "value": value[:4000]}

    kv_match = _KV_RE.match(cleaned)
    if kv_match:
        raw_k, raw_v = kv_match.group(1).strip(), kv_match.group(2).strip()
        slug = re.sub(r"[^a-z0-9]+", "_", raw_k.lower()).strip("_") or "user_rule"
        return {"target": "rule", "key": slug[:120], "value": raw_v[:4000]}

    lowered = cleaned.lower()
    if lowered.startswith(("always ", "never ", "prefer ", "respond ", "use ")) or "အမြဲ" in cleaned:
        return {"target": "rule", "key": f"taught_{uuid4().hex[:6]}", "value": cleaned[:4000]}

    return {"target": "note", "title": (title or "").strip() or cleaned.splitlines()[0][:100], "content": cleaned}


def teach_brain_entry(
    db: Session,
    actor: str,
    *,
    text: str,
    mode: str = "auto",
    key: str | None = None,
    title: str | None = None,
) -> dict[str, str]:
    parsed = parse_teach_instruction(text, mode=mode, key=key, title=title)
    if parsed["target"] == "rule":
        existing = (
            db.query(models.BrainContext)
            .filter(models.BrainContext.context_key == parsed["key"])
            .first()
        )
        if existing:
            existing.context_value = parsed["value"]
            existing.description = existing.description or "Taught via Admin Chat"
            existing.is_active = True
            existing.last_updated_by = actor
        else:
            db.add(
                models.BrainContext(
                    context_key=parsed["key"],
                    context_value=parsed["value"],
                    description="Taught via Admin Chat",
                    is_active=True,
                    last_updated_by=actor,
                )
            )
        db.commit()
        return {
            "saved_as": "rule",
            "key": parsed["key"],
            "value": parsed["value"],
            "message": f"Saved permanent Soul rule '{parsed['key']}': {parsed['value']}",
        }

    memory = models.AiMemoryBrain(
        category="Operator Taught",
        source_title=parsed["title"][:255],
        prompt=text[:500],
        content=parsed["content"],
        summary=parsed["content"][:500],
        status="approved",
        is_public=False,
        confidence_score=1.0,
        hallucination_score=0.0,
        reviewer_id=actor,
    )
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return {
        "saved_as": "note",
        "id": str(memory.id),
        "title": memory.source_title,
        "message": f"Saved approved Brain memory #{memory.id}: {memory.source_title}",
    }


def _fetch_approved_memories_snippet(db: Session, query: str, limit: int = 4) -> str:
    terms = [t.strip()[:64] for t in (query or "").lower().split() if len(t.strip()) >= 2][:6]
    try:
        base_q = db.query(models.AiMemoryBrain).filter(models.AiMemoryBrain.status == "approved")
        rows: list[models.AiMemoryBrain] = []
        if terms:
            clauses = []
            for term in terms:
                pattern = f"%{term}%"
                clauses.append(models.AiMemoryBrain.source_title.ilike(pattern))
                clauses.append(models.AiMemoryBrain.summary.ilike(pattern))
                clauses.append(models.AiMemoryBrain.content.ilike(pattern))
            rows = (
                base_q.filter(or_(*clauses))
                .order_by(models.AiMemoryBrain.created_at.desc())
                .limit(limit)
                .all()
            )
        if not rows:
            rows = base_q.order_by(models.AiMemoryBrain.created_at.desc()).limit(min(2, limit)).all()
    except Exception:
        return ""

    if not rows:
        return ""
    lines = ["=== APPROVED BRAIN MEMORIES ==="]
    for item in rows:
        excerpt = (item.summary or item.content or "").strip()[:260]
        lines.append(f"- [memory:{item.id}] ({item.category}) {item.source_title}: {excerpt}")
    return "\n".join(lines)[:1100]


def build_unified_admin_context(db: Session, query: str, base_brain_prefix: str) -> str:
    """Combine Soul File + Weekly Synthesis + Approved Memories + Top-K RAG within free-tier token budget."""
    sections: list[str] = []
    if base_brain_prefix:
        sections.append(base_brain_prefix[:1500])

    mem_snippet = _fetch_approved_memories_snippet(db, query, limit=4)
    if mem_snippet:
        sections.append(mem_snippet)

    try:
        rag_snippet = build_rag_context(db, query)
        if rag_snippet and "No retrieved RAG context available." not in rag_snippet:
            sections.append("=== HYBRID RAG KNOWLEDGE ===\n" + rag_snippet[:1800])
    except Exception:
        pass

    if not sections:
        return ""
    return "\n\n".join(sections) + "\n\n"
