import pytest


@pytest.fixture(autouse=True)
def _no_external_notifications(settings):
    """Aucun service push réel : les tests utilisent un adaptateur sans effet."""
    settings.PUSH_BACKEND = "disabled"
