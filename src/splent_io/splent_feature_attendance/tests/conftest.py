from splent_framework.fixtures.fixtures import *  # noqa: F401,F403

import pytest
from splent_framework.db import db
from splent_framework.targets import register_target
from splent_framework.targets.registry import _kinds
from splent_io.splent_feature_attendance.tests.things import AtTalk
from splent_io.splent_feature_auth.models import User


@pytest.fixture
def ids(test_client, monkeypatch):
    """A talk of ana that expects bea and carl. dan is not expected."""
    app = test_client.application
    monkeypatch.setitem(app.config, "BABEL_SUPPORTED_LOCALES", ["en"])
    monkeypatch.setitem(app.config, "BABEL_DEFAULT_LOCALE", "en")
    kinds, found = dict(_kinds), {}
    register_target(
        "test_talk",
        AtTalk,
        label="Talk",
        title=lambda t: t.title,
        allows={
            "view": lambda t, user: user.id != found["dan"],
            "edit": lambda t, user: t.owner_id == user.id and not t.over,
        },
        offers={"attendance": {"people": lambda t: [found["bea"], found["carl"]]}},
    )
    with app.app_context():
        for name in ("ana", "bea", "carl", "dan"):
            user = User(email=f"{name}@us.es", active=True)
            user.set_password("test1234")
            db.session.add(user)
            db.session.flush()
            found[name] = user.id
        db.session.add(AtTalk(title="Opening", owner_id=found["ana"]))
        db.session.commit()
    yield found
    _kinds.clear()
    _kinds.update(kinds)
