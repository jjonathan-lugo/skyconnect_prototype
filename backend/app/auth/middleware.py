"""Login check for every request: the prototype's "gateway" (ADR-03, NFRSec-06)."""

from collections.abc import Awaitable, Callable

from fastapi import Request, Response, status
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from app.auth import service
from app.database import SessionLocal

COOKIE_NAME = "skyconnect_session"

# Everything not listed here needs a logged-in user (brief section 9).
PUBLIC_ROUTES = {
    ("POST", "/auth/login"),
    ("GET", "/health"),
    # Dev only; disable in production.
    ("GET", "/docs"),
    ("GET", "/openapi.json"),
}


def _find_user(token: str) -> service.CurrentUser | None:
    with SessionLocal() as session:
        return service.get_user_from_token(session, token)


async def require_login(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    if (request.method, request.url.path) not in PUBLIC_ROUTES:
        token = request.cookies.get(COOKIE_NAME)
        user = await run_in_threadpool(_find_user, token) if token else None
        if user is None:
            return JSONResponse({"detail": "Please log in"}, status.HTTP_401_UNAUTHORIZED)
        request.state.user = user
    return await call_next(request)
