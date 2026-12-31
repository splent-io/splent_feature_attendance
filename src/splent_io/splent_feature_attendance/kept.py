"""Who was at what in a period."""

from flask_babel import gettext as _
from splent_framework.people import person_names
from splent_framework.sheets import as_sheet
from splent_framework.targets import resolve_targets

from splent_io.splent_feature_attendance.models import Attendance


def of_period(period_id, user_id: int | None = None) -> list[tuple]:
    """``(attendance, target)`` of the things of that period."""
    query = Attendance.query.order_by(Attendance.target_type, Attendance.target_id)
    if user_id is not None:
        query = query.filter_by(user_id=user_id)
    found = query.all()
    targets = resolve_targets((a.target_type, a.target_id) for a in found)
    pairs = [(a, targets.get((a.target_type, a.target_id))) for a in found]
    return [
        (attendance, target)
        for attendance, target in pairs
        if target and getattr(target.item, "period_id", None) == period_id
    ]


def how_many(period_id) -> int:
    return len(of_period(period_id))


def entries(period_id):
    found = of_period(period_id)
    if not found:
        return
    names = person_names(a.user for a, _target in found)
    header = [_("Kind"), _("Title"), _("Name"), _("Address"), _("Noted")]
    rows = [
        [target.label, target.title, names[a.user_id], a.user.email, a.noted_at]
        for a, target in found
    ]
    yield f"{_('Attendance')}.csv", as_sheet(header, rows)
