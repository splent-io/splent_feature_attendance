"""Alembic migration environment for splent_feature_attendance."""

from splent_io.splent_feature_attendance import models  # noqa
from splent_framework.migrations.feature_env import run_feature_migrations

FEATURE_NAME = "splent_feature_attendance"
FEATURE_TABLES = {"attendance", "attendance_sheet"}

run_feature_migrations(FEATURE_NAME, FEATURE_TABLES)
