"""REST JSON API package exposing api_bp for React SPA integration."""
from .common import api_bp
from . import auth_api, portal_api, admin_api, saas_api  # noqa: F401, E402

__all__ = ["api_bp"]
