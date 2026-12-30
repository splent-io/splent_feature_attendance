import secrets

from flask_babel import gettext as _
from splent_framework.db import db
from splent_framework.people import person_names
from splent_framework.targets import changing
from splent_io.splent_feature_auth.models import User

from splent_io.splent_feature_attendance.models import (
    ADDED,
    SIGNED,
    Attendance,
    AttendanceSheet,
)

OFFER = "attendance"


class AttendanceRefused(ValueError):
    """What is wrong, in words for whoever tried."""


def attended(key: str, user_id: int | None = None) -> list[tuple]:
    """Who was at the things of a kind, for the framework's people_pairs."""
    pairs = db.session.query(Attendance.user_id, Attendance.target_id)
    pairs = pairs.filter(Attendance.target_type == key)
    if user_id is not None:
        pairs = pairs.filter(Attendance.user_id == user_id)
    return [tuple(pair) for pair in pairs]


def notes_own(target) -> bool:
    """Whether who keeps the list may be in it by their own hand. A thing
    says no with ``{"attendance": {"own": False}}``."""
    return target.terms(OFFER).get("own", True)


class AttendanceService:
    AttendanceRefused = AttendanceRefused

    @staticmethod
    def of(item) -> list[Attendance]:
        return Attendance.query.filter(Attendance.about(item)).all()

    @staticmethod
    def sheet_of(item) -> AttendanceSheet | None:
        return AttendanceSheet.query.filter(AttendanceSheet.about(item)).first()

    @staticmethod
    def expected(target) -> list[tuple]:
        """``(id, name)`` of those the thing expects, by name."""
        people = target.terms(OFFER).get("people")
        ids = set(people(target.item)) if people else set()
        accounts = User.query.filter(User.id.in_(ids), User.active.is_(True))
        return sorted(person_names(accounts).items(), key=lambda p: p[1].casefold())

    def add(self, key: str, id: int, by, ids=(), emails: str = "") -> int:
        """Those ticked among the expected, and those written. How many were
        not there yet."""
        wanted = emails.replace(",", " ").replace(";", " ").lower().split()
        found = User.query.filter(User.email.in_(wanted)).all() if wanted else []
        lost = set(wanted) - {user.email.lower() for user in found}
        if lost:
            raise AttendanceRefused(
                _("%(emails)s: no account here.", emails=", ".join(sorted(lost)))
            )
        with changing(key, id) as target:
            self._editable(target, by)
            expected = {id for id, _name in self.expected(target)}
            chosen = (set(ids) & expected) | {user.id for user in found}
            if by.id in chosen and not notes_own(target):
                db.session.rollback()
                raise AttendanceRefused(_("You cannot note your own attendance."))
            new = chosen - {a.user_id for a in self.of(target.item)}
            for user_id in new:
                db.session.add(
                    Attendance(user_id=user_id, how=ADDED).point_at(target.item)
                )
            db.session.commit()
            return len(new)

    def bring(self, key: str, id: int, by, user_ids, source: str) -> tuple[int, int]:
        """Those another place says were there, ``source`` its name. Whoever
        came from it before and is not among them goes. How many are new and
        how many went."""
        with changing(key, id) as target:
            self._editable(target, by)
            there = self.of(target.item)
            new = set(user_ids) - {a.user_id for a in there}
            gone = [a for a in there if a.how == source and a.user_id not in user_ids]
            for user_id in new:
                noted = Attendance(user_id=user_id, how=source)
                db.session.add(noted.point_at(target.item))
            for attendance in gone:
                db.session.delete(attendance)
            db.session.commit()
            return len(new), len(gone)

    def remove(self, attendance: Attendance, by) -> None:
        attendance_id = attendance.id
        with changing(attendance.target_type, attendance.target_id) as target:
            self._editable(target, by)
            Attendance.query.filter_by(id=attendance_id).delete()
            db.session.commit()

    def open_sheet(self, key: str, id: int, by) -> None:
        with changing(key, id) as target:
            self._editable(target, by)
            if self.sheet_of(target.item) is None:
                sheet = AttendanceSheet(token=secrets.token_urlsafe(18))
                db.session.add(sheet.point_at(target.item))
            db.session.commit()

    def close_sheet(self, key: str, id: int, by) -> None:
        with changing(key, id) as target:
            self._editable(target, by)
            sheet = self.sheet_of(target.item)
            if sheet:
                db.session.delete(sheet)
            db.session.commit()

    @staticmethod
    def by_token(token: str) -> AttendanceSheet | None:
        return AttendanceSheet.query.filter_by(token=token).first()

    def sign(self, sheet: AttendanceSheet, user) -> None:
        token = sheet.token
        with changing(sheet.target_type, sheet.target_id) as target:
            # It may have been closed while they were reading it.
            if target is None or self.by_token(token) is None:
                db.session.rollback()
                raise AttendanceRefused(_("The sheet is closed."))
            if target.allows("edit", user) and not notes_own(target):
                db.session.rollback()
                raise AttendanceRefused(_("You cannot note your own attendance."))
            if user.id not in {a.user_id for a in self.of(target.item)}:
                signed = Attendance(user_id=user.id, how=SIGNED)
                db.session.add(signed.point_at(target.item))
            db.session.commit()

    @staticmethod
    def _editable(target, user) -> None:
        if (
            target is None
            or not target.offers(OFFER)
            or not target.allows("edit", user)
        ):
            db.session.rollback()
            raise AttendanceRefused(_("It can no longer be changed."))
