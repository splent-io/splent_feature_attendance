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
