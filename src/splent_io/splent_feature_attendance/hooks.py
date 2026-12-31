"""Who was there, in the page of the thing, and where somebody was, in theirs."""

import segno
from flask import render_template, url_for
from flask_login import current_user
from markupsafe import Markup
from splent_framework.hooks.template_hooks import register_template_hook
from splent_framework.people import people_sources, person_names
from splent_framework.periods import period_shown
from splent_framework.targets import target_of

from splent_io.splent_feature_attendance.forms import ActionForm
from splent_io.splent_feature_attendance.kept import of_period
from splent_io.splent_feature_attendance.services import OFFER, AttendanceService


def qr_code(url: str) -> Markup:
    code = segno.make(url, error="m")
    return Markup(code.svg_inline(scale=5, border=2, light="#fff", dark="#000"))


def attendance_panel(item):
    target = target_of(item)
    if not target.offers(OFFER) or not target.allows("view", current_user):
        return ""
    service = AttendanceService()
    editable, there = target.allows("edit", current_user), service.of(item)
    if not there and not editable:
        return ""
    names = person_names(a.user for a in there)
    sheet = service.sheet_of(item) if editable else None
    link = sheet and url_for("attendance.sign", token=sheet.token, _external=True)
    return render_template(
        "attendance/_panel.html",
        target=target,
        there=sorted(there, key=lambda a: names[a.user_id].casefold()),
        names=names,
        editable=editable,
        expected=[p for p in service.expected(target) if p[0] not in names]
        if editable
        else [],
        sources=people_sources("attended", item) if editable else [],
        lists=service.lists_of(current_user) if editable else [],
        link=link,
        code=link and qr_code(link),
        form=ActionForm(),
    )


def person_attendance(user):
    targets = [target for _a, target in of_period(period_shown(), user.id)]
    targets = [t for t in targets if t.allows("view", current_user)]
    if not targets:
        return ""
    return render_template("attendance/_person.html", targets=targets)


register_template_hook("target.page", attendance_panel, order=60)
register_template_hook("person.page", person_attendance, order=40)
