from flask import abort, flash, redirect, render_template, request, url_for
from flask_babel import gettext as _
from flask_login import current_user, login_required
from splent_framework.db import db
from splent_framework.papers import render_paper
from splent_framework.people import PeopleSourceError, people_sources, person_names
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
    return _change(
        target,
        _("Saved."),
        attendance.add,
        key,
        item_id,
        current_user,
        ids,
        request.form.get("emails", ""),
        request.form.get("list", type=int),
    )


@attendance_bp.route("/attendance/<key>/<int:item_id>/paper", methods=["GET"])
@login_required
def paper(key, item_id):
    """The list to print, with room to sign for whoever is not noted."""
    target = resolve_target(key, item_id)
    if (
        target is None
        or not target.offers("attendance")
        or not target.allows("view", current_user)
    ):
        abort(404)
    when = target.terms("attendance").get("when")
    there = {noted.user_id: noted for noted in attendance.of(target.item)}
    names = person_names(noted.user for noted in there.values())
    if target.allows("edit", current_user):
        names |= dict(attendance.expected(target))
    return render_paper(
        "attendance/paper.html",
        title=f"{_('Signatures')} {target.title}",
        back=target.url or url_for("attendance.done"),
        target=target,
        when=when and when(target.item),
        there=there,
        names=sorted(names.items(), key=lambda pair: pair[1].casefold()),
        blank=5 if target.allows("edit", current_user) else 0,
    )


@attendance_bp.route("/attendance/lists", methods=["GET", "POST"])
@login_required
def lists():
    """Those of whoever looks. Each one is changed in its own form."""
    if request.method == "POST":
        if not ActionForm().validate_on_submit():
            abort(400)
        id, data = request.form.get("id", type=int), request.form
        try:
            if data.get("delete"):
                attendance.drop_list(current_user, id)
                flash(_("Deleted."), "success")
            else:
                attendance.keep_list(
                    current_user, data.get("name"), data.get("emails"), id=id
                )
                flash(_("Saved."), "success")
        except AttendanceRefused as refused:
            flash(str(refused), "danger")
        return redirect(url_for("attendance.lists"))
    return render_template(
        "attendance/lists.html",
        lists=attendance.lists_of(current_user),
        form=ActionForm(),
    )


@attendance_bp.route("/attendance/<key>/<int:item_id>/list", methods=["POST"])
@login_required
def save_list(key, item_id):
    """Those noted there, as a list of whoever asks."""
    target = _target(key, item_id)
    if not target.allows("edit", current_user):
        abort(403)
    ids = [noted.user_id for noted in attendance.of(target.item)]
    name = request.form.get("name")
    return _change(
        target, _("Saved."), attendance.keep_list, current_user, name, ids=ids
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
