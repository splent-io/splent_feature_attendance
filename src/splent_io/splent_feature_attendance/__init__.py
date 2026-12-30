"""attendance: who was at something.

A thing that offers ``attendance`` (``register_target``) gets a list of
people in its page. Whoever may edit it adds them, or opens a sheet that
each one signs with a link or its QR code. Any other feature asks who was
there with ``people_pairs("attended", kind)``.
"""

from splent_framework.blueprints.base_blueprint import create_blueprint
from splent_framework.people import register_people
from splent_framework.services.service_locator import register_service

from splent_io.splent_feature_attendance.services import AttendanceService, attended

attendance_bp = create_blueprint(__name__)


def init_feature(app):
    register_service(app, "AttendanceService", AttendanceService)
    register_people("attended", attended)


def inject_context_vars(app):
    return {}
