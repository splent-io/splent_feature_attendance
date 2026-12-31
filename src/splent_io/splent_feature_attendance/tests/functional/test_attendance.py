"""Who was there, noted by somebody or signed with the link."""

import json
import threading

from flask_login import login_user
from splent_framework import people
from splent_framework.db import db
from splent_framework.helpers.test_helpers_auth import login
from splent_framework.hooks.template_hooks import get_template_hooks
from splent_framework.people import people_pairs
from splent_framework.targets import get_target_kind, target_of

from splent_io.splent_feature_attendance import kept
from splent_io.splent_feature_attendance.hooks import person_attendance
from splent_io.splent_feature_attendance.models import Attendance, AttendanceSheet
from splent_io.splent_feature_attendance.services import AttendanceService
from splent_io.splent_feature_attendance.tests.things import AtTalk
from splent_io.splent_feature_auth.account_data import export_account
from splent_io.splent_feature_auth.models import User

PATH = "/attendance/test_talk/1"


def _as(client, name):
    client.get("/logout")
    login(client, f"{name}@us.es", "test1234")


def _post(client, path=PATH, **data):
    return client.post(path, data=data, follow_redirects=True)


def _there(client, ids):
    with client.application.app_context():
        pairs = people_pairs("attended", "test_talk")
        return sorted(name for name, id in ids.items() if (id, 1) in pairs)


def test_added_by_whoever_edits(test_client, ids):
    _as(test_client, "dan")
    assert _post(test_client).status_code == 404
    _as(test_client, "bea")
    assert "no longer" in _post(test_client, people=ids["bea"]).get_data(as_text=True)
    _as(test_client, "ana")
    # dan is not expected, so a tick does not add them, and an address does.
    _post(test_client, people=[ids["bea"], ids["dan"]])
    assert _there(test_client, ids) == ["bea"]
    page = _post(test_client, emails="dan@us.es, no@us.es").get_data(as_text=True)
    assert "no@us.es: no account" in page and _there(test_client, ids) == ["bea"]
    _post(test_client, emails="DAN@us.es bea@us.es")
    assert _there(test_client, ids) == ["bea", "dan"]
    _as(test_client, "bea")
    _post(test_client, "/attendance/1/delete")
    assert _there(test_client, ids) == ["bea", "dan"]
    _as(test_client, "ana")
    _post(test_client, "/attendance/1/delete")
    assert _there(test_client, ids) == ["dan"]


def test_signed_with_the_link(test_client, ids):
    _as(test_client, "ana")
    _post(test_client, PATH + "/sheet", open="1")
    _post(test_client, PATH + "/sheet", open="1")
    with test_client.application.app_context():
        link = f"/attendance/sign/{AttendanceSheet.query.one().token}"
    # Whoever has the link signs, even without seeing the talk.
    _as(test_client, "dan")
    assert "Opening" in test_client.get(link).get_data(as_text=True)
    assert _there(test_client, ids) == []
    assert "is noted" in _post(test_client, link).get_data(as_text=True)
    assert _post(test_client, link).status_code == 200
    assert _there(test_client, ids) == ["dan"]
    _as(test_client, "ana")
    _post(test_client, PATH + "/sheet")
    assert _post(test_client, link).status_code == 404
    assert test_client.get("/attendance/sign/nothing").status_code == 404


def test_the_panel(test_client, ids):
    _as(test_client, "ana")
    _post(test_client, PATH + "/sheet", open="1")
    app = test_client.application

    def panel(name):
        from flask_login import login_user

        with app.test_request_context():
            login_user(db.session.get(User, ids[name]))
            talk = db.session.get(AtTalk, 1)
            hooks = get_template_hooks("target.page")
            return "".join(str(hook(talk)) for hook in hooks)

    page = panel("ana")
    assert "<svg" in page and "/attendance/sign/" in page and "bea@us.es" in page
    assert panel("bea") == ""
    _post(test_client, people=ids["bea"])
    page = panel("carl")
    assert "bea@us.es" in page and "/attendance/sign/" not in page


def test_nobody_is_there_twice_and_it_goes_with_the_thing(test_client, ids):
    app, service = test_client.application, AttendanceService()
    with app.app_context():
        ana = db.session.get(User, ids["ana"])
        service.open_sheet("test_talk", 1, ana)
        token = AttendanceSheet.query.one().token
        db.session.remove()

    def sign():
        with app.app_context():
            service.sign(service.by_token(token), db.session.get(User, ids["bea"]))

    threads = [threading.Thread(target=sign) for _ in range(5)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    with app.app_context():
        assert Attendance.query.count() == 1
        talk = db.session.get(AtTalk, 1)
        assert target_of(talk).offers("attendance")
        db.session.delete(talk)
        db.session.commit()
        assert Attendance.query.count() == AttendanceSheet.query.count() == 0


def test_not_by_their_own_hand_when_the_thing_says_so(test_client, ids):
    terms = get_target_kind("test_talk").offers["attendance"]
    _as(test_client, "ana")
    _post(test_client, PATH + "/sheet", open="1")
    with test_client.application.app_context():
        link = f"/attendance/sign/{AttendanceSheet.query.one().token}"
    terms["own"] = False
    assert "your own" in _post(test_client, emails="ana@us.es").text
    assert "your own" in _post(test_client, link).text
    assert _there(test_client, ids) == []
    terms["own"] = True
    _post(test_client, link)
    assert _there(test_client, ids) == ["ana"]


def test_brought_from_another_place(test_client, ids):
    service = AttendanceService()
    with test_client.application.app_context():
        ana = db.session.get(User, ids["ana"])
        service.add("test_talk", 1, ana, emails="bea@us.es")
        came = {ids["bea"], ids["carl"], ids["dan"]}
        assert service.bring("test_talk", 1, ana, came, "tickets") == (2, 0)
        assert service.bring("test_talk", 1, ana, {ids["dan"]}, "tickets") == (0, 1)
    # bea was noted by hand, so the other place does not take them out.
    assert _there(test_client, ids) == ["bea", "dan"]


def test_the_button_that_brings_them(test_client, ids, monkeypatch):
    monkeypatch.setattr(people, "_sources", {})
    said = people.Brought({ids["bea"]}, ["zoe@else.org"])
    shop = people.PeopleSource("shop", "Shop", lambda item: True, lambda item: said)
    people.register_people_source("attended", shop)
    _as(test_client, "bea")
    assert _post(test_client, PATH + "/bring/shop").status_code == 404
    _as(test_client, "ana")
    assert _post(test_client, PATH + "/bring/other").status_code == 404
    assert "zoe@else.org" in _post(test_client, PATH + "/bring/shop").text
    assert _there(test_client, ids) == ["bea"]


def test_what_a_period_keeps_and_the_page_of_a_person(test_client, ids):
    _as(test_client, "ana")
    _post(test_client, people=[ids["bea"]])
    with test_client.application.test_request_context():
        assert kept.how_many(None) == 1 and kept.how_many(3) == 0
        ((_name, sheet),) = kept.entries(None)
        assert "Talk;Opening;bea@us.es" in sheet and list(kept.entries(3)) == []
        bea = db.session.get(User, ids["bea"])
        login_user(db.session.get(User, ids["ana"]))
        assert "Opening" in person_attendance(bea)
        login_user(db.session.get(User, ids["dan"]))
        assert person_attendance(bea) == ""


def test_the_signatures_on_paper(test_client, ids):
    _as(test_client, "ana")
    _post(test_client, people=[ids["bea"]])
    page = test_client.get(PATH + "/paper").text
    assert "bea@us.es" in page and "Noted" in page and "carl@us.es" in page
    # Who only sees the talk sees who was there, not who is expected.
    _as(test_client, "bea")
    page = test_client.get(PATH + "/paper").text
    assert "bea@us.es" in page and "carl@us.es" not in page
    _as(test_client, "dan")
    assert test_client.get(PATH + "/paper").status_code == 404


def test_a_list_is_noted_at_once(test_client, ids):
    def save(**data):
        return _post(test_client, "/attendance/lists", **data).text

    _as(test_client, "ana")
    assert "Write a name" in save(name=" ", emails="bea@us.es")
    assert "Say who" in save(name="Core", emails="")
    assert "no account" in save(name="Core", emails="no@us.es")
    assert "bea@us.es" in save(name="Core", emails="bea@us.es dan@us.es")
    assert "another list" in save(name="Core", emails="carl@us.es")
    _post(test_client, list="1")
    assert _there(test_client, ids) == ["bea", "dan"]
    # What is there can be kept as another one.
    _post(test_client, PATH + "/list", name="Regulars")
    assert "Regulars" in test_client.get("/attendance/lists").text
    save(id="1", name="Core", emails="carl@us.es")
    _post(test_client, list="1")
    assert _there(test_client, ids) == ["bea", "carl", "dan"]
    # They are of nobody else.
    _as(test_client, "bea")
    assert "Core" not in test_client.get("/attendance/lists").text
    assert "is gone" in save(id="1", name="Mine", emails="bea@us.es")
    assert "is gone" in save(id="1", delete="1")
    assert test_client.post(PATH + "/list", data={"name": "x"}).status_code == 403
    _as(test_client, "ana")
    assert "Core" not in save(id="1", delete="1")


def test_each_night_it_asks_the_other_places(test_client, ids, monkeypatch):
    said = {"who": {ids["bea"], ids["carl"]}}

    def people_there(item):
        if said["who"] is None:
            raise people.PeopleSourceError("It does not answer.")
        return people.Brought(set(said["who"]))

    monkeypatch.setattr(people, "_sources", {})
    people.register_people_source(
        "attended", people.PeopleSource("shop", "Shop", lambda item: True, people_there)
    )
    service, terms = AttendanceService(), get_target_kind("test_talk").offers
    with test_client.application.app_context():
        assert service.bring_all() == (2, 0, [])
        assert service.bring_all() == (0, 0, [])
    # Whoever was taken off by hand does not come back.
    _as(test_client, "ana")
    with test_client.application.app_context():
        noted = Attendance.query.filter_by(user_id=ids["bea"]).one().id
    _post(test_client, f"/attendance/{noted}/delete")
    with test_client.application.app_context():
        assert service.bring_all() == (0, 0, [])
    assert _there(test_client, ids) == ["carl"]
    # Unless they are added.
    _post(test_client, emails="bea@us.es")
    assert _there(test_client, ids) == ["bea", "carl"]
    with test_client.application.app_context():
        said["who"] = set()
        assert service.bring_all() == (0, 1, [])
        said["who"] = {ids["carl"]}
        monkeypatch.setitem(terms["attendance"], "open", lambda item: False)
        assert service.bring_all() == (0, 0, [])
        monkeypatch.setitem(terms["attendance"], "open", lambda item: True)
        said["who"] = None
        assert service.bring_all() == (0, 0, ["Opening: It does not answer."])


def _export(client, email):
    """What the account of ``email`` downloads, once it is JSON."""
    with client.application.app_context():
        user = User.query.filter_by(email=email).one()
        return json.loads(json.dumps(export_account(user)))


def test_the_export_has_what_they_were_at(test_client, ids):
    _as(test_client, "ana")
    _post(test_client, people=[ids["bea"]])
    [was] = _export(test_client, "bea@us.es")["attendance"]["attended"]
    assert was["title"] == "Opening" and was["noted_at"]
    assert _export(test_client, "dan@us.es")["attendance"] == {
        "attended": [],
        "lists": [],
    }
