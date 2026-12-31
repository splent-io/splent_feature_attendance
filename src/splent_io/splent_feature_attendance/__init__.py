"""attendance: who was at something.

A thing that offers ``attendance`` (``register_target``) gets a list of
people in its page. Whoever may edit it adds them, or opens a sheet that
each one signs with a link or its QR code. Any other feature asks who was
there with ``people_pairs("attended", kind)``.
"""

from flask_babel import lazy_gettext as _l
from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.optional import optional_module
from splent_framework.people import register_people
from splent_framework.periods import register_period_content, register_period_figure
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_attendance import kept, records
from splent_io.splent_feature_attendance.services import AttendanceService, attended

attendance_bp = create_blueprint(__name__)


def init_feature(app):
    register_service(app, "AttendanceService", AttendanceService)
    register_people("attended", attended)
    records.register(app)
    register_period_content("attendance", _l("Attendance"), kept.entries, order=50)
    register_period_figure("attendance", _l("Attendance"), kept.how_many, order=50)
    account_data = optional_module("splent_io.splent_feature_auth.account_data")
    if account_data is not None:
        account_data.register_account_exporter("attendance", AttendanceService().export)


def inject_context_vars(app):
    return {}
