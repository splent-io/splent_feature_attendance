"""What other programs read of who was where."""

import pytest
from splent_framework.db import db
from splent_framework.helpers.test_helpers_records import records_read_by

from splent_io.splent_feature_attendance.models import Attendance
from splent_io.splent_feature_auth.models import User


@pytest.mark.parametrize(
    ("role", "names"), [("user", ["bea"]), ("admin", ["bea", "carl"])]
)
def test_what_each_one_reads(test_client, ids, role, names):
    app = test_client.application
    with app.test_request_context():
        for name in ("bea", "carl"):
            db.session.add(
                Attendance(user_id=ids[name], target_type="test_talk", target_id=1)
            )
        user = db.session.get(User, ids["bea"])
        user.role = role
        db.session.commit()
        found = records_read_by(app, "attendance", user)
    assert [row["user_id"] for row in found] == [ids[name] for name in names]
    assert {(row["at"], row["at_id"]) for row in found} == {("test_talk", 1)}
