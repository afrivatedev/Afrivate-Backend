"""JWT helpers for Remember me sessions.

Unchecked sign-in keeps the current 6-hour refresh token.
Checked Remember me keeps a 30-day refresh token, and refresh keeps that choice.
"""
from datetime import timedelta

from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
from rest_framework_simplejwt.utils import datetime_from_epoch

SESSION_REFRESH_LIFETIME = timedelta(hours=6)
REMEMBER_REFRESH_LIFETIME = timedelta(days=30)


def refresh_lifetime(remember):
    return REMEMBER_REFRESH_LIFETIME if remember else SESSION_REFRESH_LIFETIME


def apply_refresh_lifetime(refresh, remember):
    """Stamp the Remember me choice onto a refresh token and set its expiry."""
    remember = bool(remember)
    refresh["remember"] = remember
    refresh.set_exp(lifetime=refresh_lifetime(remember))
    OutstandingToken.objects.filter(jti=refresh["jti"]).update(
        token=str(refresh),
        expires_at=datetime_from_epoch(refresh["exp"]),
    )
    return refresh
