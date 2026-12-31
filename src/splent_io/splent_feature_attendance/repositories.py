from __future__ import annotations

from splent_framework.db import db
from splent_framework.repositories.BaseRepository import BaseRepository

from splent_io.splent_feature_attendance.models import (
    Attendance,
    AttendanceList,
    AttendanceSheet,
    AttendanceTakenOff,
)
from splent_io.splent_feature_auth.models import User


class AttendanceRepository(BaseRepository):
    def __init__(self):
        super().__init__(Attendance)

    def at(self, item) -> list[Attendance]:
        return Attendance.query.filter(Attendance.about(item)).all()

    def of_user(self, user_id: int):
        return Attendance.query.filter_by(user_id=user_id).order_by(Attendance.id)

    def every(self):
        return Attendance.query

    def by_target(self, user_id: int | None = None) -> list[Attendance]:
        query = Attendance.query.order_by(Attendance.target_type, Attendance.target_id)
        if user_id is not None:
            query = query.filter_by(user_id=user_id)
        return query.all()

    def pairs(self, key: str, user_id: int | None = None) -> list[tuple]:
        """``(account, item)`` of the things of a kind."""
        pairs = db.session.query(Attendance.user_id, Attendance.target_id)
        pairs = pairs.filter(Attendance.target_type == key)
        if user_id is not None:
            pairs = pairs.filter(Attendance.user_id == user_id)
        return [tuple(pair) for pair in pairs]

    def take_out(self, id: int) -> None:
        Attendance.query.filter_by(id=id).delete()

    # -- whom somebody took off -------------------------------------------------

    def taken_off(self, item) -> set[int]:
        found = AttendanceTakenOff.query.filter(AttendanceTakenOff.about(item))
        return {off.user_id for off in found}

    def forget_taken_off(self, item, user_ids) -> None:
        AttendanceTakenOff.query.filter(AttendanceTakenOff.about(item)).filter(
            AttendanceTakenOff.user_id.in_(user_ids)
        ).delete()


class SheetRepository(BaseRepository):
    def __init__(self):
        super().__init__(AttendanceSheet)

    def of(self, item) -> AttendanceSheet | None:
        return AttendanceSheet.query.filter(AttendanceSheet.about(item)).first()

    def by_token(self, token: str) -> AttendanceSheet | None:
        return AttendanceSheet.query.filter_by(token=token).first()


class ListRepository(BaseRepository):
    def __init__(self):
        super().__init__(AttendanceList)

    def of(self, owner_id: int) -> list[AttendanceList]:
        query = AttendanceList.query.filter_by(owner_id=owner_id)
        return query.order_by(AttendanceList.name).all()

    def one_of(self, owner_id: int, **which) -> AttendanceList | None:
        return AttendanceList.query.filter_by(owner_id=owner_id, **which).first()


class AccountRepository(BaseRepository):
    def __init__(self):
        super().__init__(User)

    def active(self, ids):
        return User.query.filter(User.id.in_(ids), User.active.is_(True))

    def at(self, emails) -> list[User]:
        return User.query.filter(User.email.in_(emails)).all() if emails else []
