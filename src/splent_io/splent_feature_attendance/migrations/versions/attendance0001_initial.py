"""attendance: who was at something, and the sheets to sign

Revision ID: attendance0001
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "attendance0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "attendance",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("how", sa.String(length=16), nullable=False),
        sa.Column("noted_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("target_type", "target_id", "user_id"),
    )
    op.create_index("ix_attendance_target_id", "attendance", ["target_id"])
    op.create_index("ix_attendance_user_id", "attendance", ["user_id"])
    op.create_table(
        "attendance_sheet",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.Integer(), nullable=False),
        sa.Column("token", sa.String(length=64), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("target_type", "target_id"),
        sa.UniqueConstraint("token"),
    )
    op.create_index("ix_attendance_sheet_target_id", "attendance_sheet", ["target_id"])


def downgrade():
    op.drop_table("attendance_sheet")
    op.drop_table("attendance")
