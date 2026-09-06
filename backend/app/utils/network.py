from fastapi import Request

from app.config.settings import settings


def client_ip(request: Request | None) -> str | None:
    """Best-effort client IP resolution.

    By default this trusts only the direct socket peer. When
    `settings.trust_proxy_headers` is enabled (only appropriate once a
    trusted reverse proxy such as Nginx is terminating all external
    connections and setting X-Forwarded-For itself), the left-most entry of
    X-Forwarded-For is used instead, since that is the original client as
    seen by the first trusted hop.
    """
    if request is None:
        return None
    if settings.trust_proxy_headers:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None
