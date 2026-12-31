import secrets

from flask_babel import gettext as _
from splent_framework.db import db
from splent_framework.people import PeopleSourceError, people_sources, person_names
from splent_framework.periods import current_period
from splent_framework.targets import changing, every_target, get_target_kinds

from splent_io.splent_feature_attendance.models import (
    ADDED,
    SIGNED,
    Attendance,
    AttendanceList,
    AttendanceListPerson,
    AttendanceSheet,
    AttendanceTakenOff,
)
from splent_io.splent_feature_auth.models import User

OFFER = "attendance"


class AttendanceRefused(ValueError):
    """What is wrong, in words for whoever tried."""


def _accounts(emails: str) -> list[User]:
    """The accounts of the addresses somebody wrote."""
    wanted = (emails or "").replace(",", " ").replace(";", " ").lower().split()
    found = User.query.filter(User.email.in_(wanted)).all() if wanted else []
    lost = set(wanted) - {user.email.lower() for user in found}
    if lost:
        raise AttendanceRefused(
            _("%(emails)s: no account here.", emails=", ".join(sorted(lost)))
        )
    return found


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

    def add(self, key: str, id: int, by, ids=(), emails: str = "", list_id=None) -> int:
        """Those ticked among the expected, those written and those of one of
        their lists. How many were not there yet."""
        found = _accounts(emails)
        if list_id:
            found += [person.user for person in self.list_of(by, list_id).people]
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
            self._taken_off(target).filter(
                AttendanceTakenOff.user_id.in_(chosen)
            ).delete()
            db.session.commit()
            return len(new)

    def bring(self, key: str, id: int, by, user_ids, source: str) -> tuple[int, int]:
        """Those another place says were there, ``source`` its name. Whoever
        came from it before and is not among them goes, and whoever was taken
        off does not come back. How many are new and how many went. ``by`` is
        None when nobody asked for it, as each night."""
        with changing(key, id) as target:
            if by or not self._brings_alone(target):
                self._editable(target, by)
            there = self.of(target.item)
            new = set(user_ids) - {a.user_id for a in there}
            new -= {off.user_id for off in self._taken_off(target)}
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
            noted = db.session.get(Attendance, attendance_id)
            if noted and noted.how not in (ADDED, SIGNED):
                off = AttendanceTakenOff(user_id=noted.user_id)
                db.session.add(off.point_at(target.item))
            Attendance.query.filter_by(id=attendance_id).delete()
            db.session.commit()

    # -- each night ----------------------------------------------------------------

    @staticmethod
    def _taken_off(target):
        return AttendanceTakenOff.query.filter(AttendanceTakenOff.about(target.item))

    @staticmethod
    def _brings_alone(target) -> bool:
        """A thing says until when with ``{"attendance": {"open": test}}``."""
        if target is None or not target.offers(OFFER):
            return False
        still = target.terms(OFFER).get("open")
        return bool(still is None or still(target.item))

    def bring_all(self) -> tuple[int, int, list[str]]:
        """What the other places know of the things of this period. How many
        people are new, how many went and what could not be asked."""
        new, gone, wrong = 0, 0, []
        kinds, now = [kind.key for kind in get_target_kinds(OFFER)], current_period()
        for target in every_target(kinds):
            key, id, title = target.key, target.id, target.title
            if getattr(target.item, "period_id", None) != now:
                continue
            if not self._brings_alone(target):
                continue
            for source in people_sources("attended", target.item):
                try:
                    said = source.people(target.item)
                    more, less = self.bring(key, id, None, said.user_ids, source.key)
                    new, gone = new + more, gone + less
                except (PeopleSourceError, AttendanceRefused) as error:
                    wrong.append(f"{title}: {error}")
        return new, gone, wrong

    # -- lists ---------------------------------------------------------------------

    @staticmethod
    def lists_of(user) -> list[AttendanceList]:
        query = AttendanceList.query.filter_by(owner_id=user.id)
        return query.order_by(AttendanceList.name).all()

    @staticmethod
    def list_of(user, id: int) -> AttendanceList:
        found = AttendanceList.query.filter_by(owner_id=user.id, id=id).first()
        if found is None:
            raise AttendanceRefused(_("That list is gone."))
        return found

    def keep_list(self, user, name: str, emails: str = "", ids=(), id=None):
        """A list of theirs, new or as it is now."""
        name = " ".join((name or "").split())[:120]
        if not name:
            raise AttendanceRefused(_("Write a name."))
        same = AttendanceList.query.filter_by(owner_id=user.id, name=name).first()
        if same and same.id != id:
            raise AttendanceRefused(_("You have another list with that name."))
        wanted = {found.id for found in _accounts(emails)} | set(ids)
        if not wanted:
            raise AttendanceRefused(_("Say who is in it."))
        kept = self.list_of(user, id) if id else AttendanceList(owner_id=user.id)
        kept.name = name
        there = {person.user_id: person for person in kept.people}
        kept.people = [
            there.get(user_id) or AttendanceListPerson(user_id=user_id)
            for user_id in sorted(wanted)
        ]
        db.session.add(kept)
        db.session.commit()
        return kept

    def drop_list(self, user, id: int) -> None:
        db.session.delete(self.list_of(user, id))
        db.session.commit()

    # -- signing -------------------------------------------------------------------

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

    @staticmethod
    def export(user) -> dict:
        """What somebody was at, and the lists of people they keep."""
        found = Attendance.query.filter_by(user_id=user.id).order_by(Attendance.id)
        return {
            "attended": [
                {
                    "kind": a.target_type,
                    "title": a.target and a.target.title,
                    "how": a.how,
                    "noted_at": a.noted_at,
                }
                for a in found
            ],
            "lists": [
                {"name": kept.name, "people": len(kept.people)}
                for kept in AttendanceService.lists_of(user)
            ],
        }
