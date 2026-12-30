from flask import abort, flash, redirect, render_template, request, url_for
from flask_babel import gettext as _
from flask_login import current_user, login_required
from splent_framework.db import db
from splent_framework.people import PeopleSourceError, people_sources
from splent_framework.services.service_locator import service_proxy
from splent_framework.targets import resolve_target

from splent_io.splent_feature_attendance import attendance_bp
from splent_io.splent_feature_attendance.forms import ActionForm
from splent_io.splent_feature_attendance.models import Attendance
from splent_io.splent_feature_attendance.services import AttendanceRefused

attendance = service_proxy("AttendanceService")

#: How many of those without an account are named.
SHOWN = 20


def _target(key, item_id):
    if not ActionForm().validate_on_submit():
        abort(400)
    target = resolve_target(key, item_id)
    if target is None or not target.allows("view", current_user):
        abort(404)
    return target


def _change(target, done: str, change, *args, **kwargs):
    # Asked for now: what changes it may leave it without a page.
    back = target.url or url_for("attendance.done")
    try:
        change(*args, **kwargs)
        flash(done, "success")
    except AttendanceRefused as refused:
        flash(str(refused), "danger")
    return redirect(back)


@attendance_bp.route("/attendance/<key>/<int:item_id>", methods=["POST"])
@login_required
def add(key, item_id):
    target = _target(key, item_id)
    ids = request.form.getlist("people", type=int)
    emails = request.form.get("emails", "")
    return _change(
        target, _("Saved."), attendance.add, key, item_id, current_user, ids, emails
    )


@attendance_bp.route("/attendance/<key>/<int:item_id>/bring/<name>", methods=["POST"])
@login_required
def bring(key, item_id, name):
    """Those another place says were there."""
    target = _target(key, item_id)
    source = next(
        (s for s in people_sources("attended", target.item) if s.key == name), None
    )
    if source is None or not target.allows("edit", current_user):
        abort(404)
    back = target.url or url_for("attendance.done")
    try:
        said = source.people(target.item)
        new, gone = attendance.bring(
            key, item_id, current_user, said.user_ids, source.key
        )
    except (PeopleSourceError, AttendanceRefused) as refused:
        flash(str(refused), "danger")
        return redirect(back)
    flash(_("%(new)d new, %(gone)d taken off.", new=new, gone=gone), "success")
    if said.unknown:
        who = ", ".join(sorted(said.unknown)[:SHOWN])
        more = len(said.unknown) - SHOWN
        who += f" (+{more})" if more > 0 else ""
        flash(_("Without an account here: %(who)s.", who=who), "warning")
    return redirect(back)


@attendance_bp.route("/attendance/<int:id>/delete", methods=["POST"])
@login_required
def remove(id):
    noted = db.session.get(Attendance, id) or abort(404)
    target = _target(noted.target_type, noted.target_id)
    return _change(target, _("Taken off."), attendance.remove, noted, current_user)


@attendance_bp.route("/attendance/<key>/<int:item_id>/sheet", methods=["POST"])
@login_required
def sheet(key, item_id):
    target = _target(key, item_id)
    if request.form.get("open"):
        change, done = attendance.open_sheet, _("It can be signed now.")
    else:
        change, done = attendance.close_sheet, _("The sheet is closed.")
    return _change(target, done, change, key, item_id, current_user)


@attendance_bp.route("/attendance/sign/<token>", methods=["GET", "POST"])
@login_required
def sign(token):
    sheet = attendance.by_token(token)
    target = sheet and sheet.target
    if target is None:
        return render_template("attendance/sign.html", target=None), 404
    if request.method == "POST":
        if not ActionForm().validate_on_submit():
            abort(400)
        try:
            attendance.sign(sheet, current_user._get_current_object())
        except AttendanceRefused as refused:
            page = render_template(
                "attendance/sign.html", target=None, reason=str(refused)
            )
            return page, 404
        return redirect(url_for("attendance.done"))
    return render_template("attendance/sign.html", target=target, form=ActionForm())


@attendance_bp.route("/attendance/done", methods=["GET"])
@login_required
def done():
    return render_template("attendance/done.html")
