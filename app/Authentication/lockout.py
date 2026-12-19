"""Sign-in lockout for one account, and for one client IP across accounts.

After MAX_FAILED_ATTEMPTS wrong passwords for one account inside LOCKOUT_SECONDS,
sign-in for that account is refused until the window ends. The account limit
follows the account, not the IP, so changing X-Forwarded-For does not get around it.

IP_MAX_FAILED_ATTEMPTS stops one address from guessing across many accounts.
The client IP comes from the connection, or from the trusted proxy hop when
NUM_PROXIES is set.

Keys are hashed, so emails and addresses are never stored in the cache as plain text.
"""
import hashlib

from django.core.cache import cache
from rest_framework.settings import api_settings
from rest_framework.throttling import BaseThrottle

MAX_FAILED_ATTEMPTS = 5
# Per client IP, across all accounts. Higher than the per-account limit so a shared
# network (office, campus, mobile carrier NAT) is not locked out by one person's typos.
IP_MAX_FAILED_ATTEMPTS = 20
LOCKOUT_SECONDS = 15 * 60
LOCKOUT_MESSAGE = "Too many failed sign-in attempts. Please try again in about 15 minutes."


def _key(scope, identifier):
    digest = hashlib.sha256(identifier.strip().lower().encode('utf-8')).hexdigest()
    return f"signin-fail:{scope}:{digest}"


def is_locked_out(scope, identifier, limit=MAX_FAILED_ATTEMPTS):
    if not identifier:
        return False
    return (cache.get(_key(scope, identifier)) or 0) >= limit


def record_failed_attempt(scope, identifier):
    if not identifier:
        return
    key = _key(scope, identifier)
    # add() starts the window on the first failure; incr() counts the rest.
    cache.add(key, 0, LOCKOUT_SECONDS)
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, LOCKOUT_SECONDS)


def clear_failed_attempts(scope, identifier):
    if identifier:
        cache.delete(_key(scope, identifier))


def sign_in_client_ip(request):
    """Client IP for the sign-in lock.

    Without NUM_PROXIES, DRF trusts X-Forwarded-For, which a client can set.
    Use the connection address in that case. On Render, NUM_PROXIES is 1, so
    DRF reads the address added by the proxy.
    """
    if api_settings.NUM_PROXIES is None:
        return request.META.get('REMOTE_ADDR', '')
    return BaseThrottle().get_ident(request)
