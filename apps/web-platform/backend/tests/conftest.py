import os
import pytest

# Test environment isolation sentinels
os.environ.setdefault('ENVIRONMENT', 'test')
os.environ['TRUSTED_HOSTS'] = 'testserver,localhost,127.0.0.1,logixa-flow-api.onrender.com,logixa-flow.onrender.com'


@pytest.fixture(autouse=True)
def _isolate_unit_test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent local .env optional service vars from leaking into isolated unit tests."""
    for key in (
        "QSTASH_TOKEN",
        "QSTASH_URL",
        "QSTASH_DESTINATION_URL",
        "QSTASH_CURRENT_SIGNING_KEY",
        "QSTASH_NEXT_SIGNING_KEY",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "TELEGRAM_TOPIC_ID",
        "TELEGRAM_ALLOWED_TOPIC_IDS",
        "TELEGRAM_ALLOWED_USER_IDS",
        "TELEGRAM_ALLOWED_CHAT_IDS",
    ):
        monkeypatch.delenv(key, raising=False)

