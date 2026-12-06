from __future__ import annotations

from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import models
from app.database import Base
from app.routers.chat import generate_ai_response
from app.services.brain_teaching import is_teach_command, teach_brain_entry


def _make_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    return Session()


def test_teach_command_saves_rule_and_memory_without_llm():
    db = _make_db()
    assert is_teach_command("/teach response_style = concise")
    assert is_teach_command("မှတ်ထား: Always cite supplier lead times")

    res_rule = teach_brain_entry(db, "admin-1", text="/teach response_style = concise")
    assert res_rule["saved_as"] == "rule"
    saved_ctx = db.query(models.BrainContext).filter_by(context_key="response_style").first()
    assert saved_ctx is not None
    assert saved_ctx.context_value == "concise"

    res_note = teach_brain_entry(
        db,
        "admin-1",
        text="remember: Yangon port customs clearance averages 2.1 days.",
    )
    assert res_note["saved_as"] == "note"
    saved_mem = db.query(models.AiMemoryBrain).filter_by(status="approved").first()
    assert saved_mem is not None
    assert "Yangon port customs" in saved_mem.content


def test_generate_ai_response_combines_soul_memories_and_rag():
    db = _make_db()
    db.add(
        models.BrainContext(
            context_key="tone",
            context_value="Myanmar + English practical logistics",
            description="Preferred tone",
            is_active=True,
            last_updated_by="admin-1",
        )
    )
    db.add(
        models.AiMemoryBrain(
            category="Operations",
            source_title="Mawlamyine Route Note",
            prompt="route",
            content="Monsoon buffer requires 3 extra transit days.",
            summary="Monsoon buffer 3 extra transit days.",
            status="approved",
            is_public=False,
        )
    )
    db.commit()

    captured = {}

    class _DummyRouter:
        def __init__(self, db_session, role="admin"):
            pass

        def generate_with_provider(self, prompt: str):
            captured["prompt"] = prompt
            return "Use 3 extra monsoon transit days per Mawlamyine memory.", "dummy-free"

    with (
        patch("app.routers.chat.LLMRouter", _DummyRouter),
        patch(
            "app.services.brain_teaching.build_rag_context",
            return_value="Retrieved grounded context:\n1. [knowledge:9] Q3 freight KPI target.",
        ),
    ):
        reply = generate_ai_response("Mawlamyine freight delay plan?", [], "default", db, role="admin")

    assert reply["model_used"] == "dummy-free"
    assert "Preferred tone: Myanmar + English" in captured["prompt"]
    assert "Mawlamyine Route Note" in captured["prompt"]
    assert "Q3 freight KPI target" in captured["prompt"]
