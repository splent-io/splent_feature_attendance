from splent_framework.dates import utcnow
from splent_framework.db import db
from splent_framework.targets import TargetMixin

#: Somebody added them, or they signed the sheet.
ADDED, SIGNED = "added", "signed"


class Attendance(TargetMixin, db.Model):
    """One person at one thing."""

    __tablename__ = "attendance"
    __table_args__ = (db.UniqueConstraint("target_type", "target_id", "user_id"),)
    target_offer = "attendance"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    how = db.Column(db.String(16), nullable=False, default=ADDED)
    noted_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User")


class AttendanceSheet(TargetMixin, db.Model):
    """What people sign while it is there. Closing it deletes it, and its
    link stops working."""

    __tablename__ = "attendance_sheet"
    __table_args__ = (db.UniqueConstraint("target_type", "target_id"),)
    target_offer = "attendance"

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(64), nullable=False, unique=True)


class AttendanceTakenOff(TargetMixin, db.Model):
    """Somebody another place said was there and whoever keeps the list took
    off. It is not noted again unless they add it."""

    __tablename__ = "attendance_taken_off"
    __table_args__ = (db.UniqueConstraint("target_type", "target_id", "user_id"),)
    target_offer = "attendance"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )


class AttendanceList(db.Model):
    """People who are often noted together, for whoever made it."""

    __tablename__ = "attendance_list"
    __table_args__ = (db.UniqueConstraint("owner_id", "name"),)

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False
    )
    name = db.Column(db.String(120), nullable=False)

    people = db.relationship("AttendanceListPerson", cascade="all, delete-orphan")


class AttendanceListPerson(db.Model):
    __tablename__ = "attendance_list_person"

    list_id = db.Column(
        db.Integer,
        db.ForeignKey("attendance_list.id", ondelete="CASCADE"),
        primary_key=True,
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), primary_key=True
    )

    user = db.relationship("User")
