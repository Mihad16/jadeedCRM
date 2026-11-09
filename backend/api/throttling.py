"""
Rate limiting throttles for Jadeed Al Jazeera CRM API.

Provides rate-limiting classes to protect authentication endpoints from
brute-force attacks and credential stuffing.
"""

from rest_framework.throttling import SimpleRateThrottle


class LoginRateThrottle(SimpleRateThrottle):
    """
    Limits repeated login attempts to prevent brute force and credential stuffing.

    The rate limit is configured in Django settings via
    REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']['login'] (e.g. '5/minute').
    Identifies clients by their remote IP address (or X-Forwarded-For if proxied).
    """

    scope = "login"

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        if not ident:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": ident,
        }
