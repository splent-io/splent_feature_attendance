"""What other programs read of who was where."""

from flask_babel import lazy_gettext as _l
from splent_framework.records import register_records

from splent_io.splent_feature_attendance.models import Attendance
from splent_io.splent_feature_attendance.services import AttendanceService


def _rows(attendances, period_id):
    return [
        {
            "id": attendance.id,
            "user_id": attendance.user_id,
            "at": attendance.target_type,
            "at_id": attendance.target_id,
            "how": attendance.how,
            "noted_at": attendance.noted_at,
        }
        for attendance in attendances
    ]


def register(app) -> None:
    register_records(
        app,
        "attendance",
        _l("Attendance"),
        # Not of a period: what they were at is.
        query=lambda user, period_id: AttendanceService.read_by(user),
        rows=_rows,
        key=Attendance.id,
        fields={
            "id": "integer",
            "user_id": "integer",
            "at": "string",
            "at_id": "integer",
            "how": "string",
            "noted_at": "date-time",
        },
    )
