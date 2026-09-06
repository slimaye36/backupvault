from collections import defaultdict, deque
from time import monotonic
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.api.auth import router as auth_router
from app.api.files import router as files_router
from app.api.admin import router as admin_router
from app.config.settings import settings
from app.utils.network import client_ip

app = FastAPI(title=settings.app_name, version="0.1.0", docs_url="/docs" if settings.environment == "development" else None,
              redoc_url="/redoc" if settings.environment == "development" else None)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_credentials=False,
                   allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Authorization", "Content-Type"])

_requests: dict[str, deque[float]] = defaultdict(deque)

def _rate_limit(request: Request) -> tuple[bool, int]:
    if request.url.path == "/health": return True, 0
    now = monotonic(); window = 60.0
    key = f"{client_ip(request) or 'unknown'}:{'auth' if request.url.path.startswith('/api/auth/') else 'api'}"
    limit = settings.auth_rate_limit_per_minute if request.url.path.startswith("/api/auth/") else settings.rate_limit_per_minute
    bucket = _requests[key]
    while bucket and now - bucket[0] >= window: bucket.popleft()
    if len(bucket) >= limit: return False, max(1, int(window - (now - bucket[0])))
    bucket.append(now); return True, 0

@app.middleware("http")
async def security_middleware(request: Request, call_next):
    allowed, retry_after = _rate_limit(request)
    if not allowed:
        return JSONResponse({"detail": "Too many requests. Please try again later."}, status_code=429,
                            headers={"Retry-After": str(retry_after)})
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Cache-Control"] = "no-store" if request.url.path.startswith("/api/") else "no-cache"
    if request.url.scheme == "https" or settings.environment == "production":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

app.include_router(auth_router)
app.include_router(files_router)
app.include_router(admin_router)

@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "healthy"}
