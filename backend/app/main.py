"""Backend entry point: creates the FastAPI app and registers the routes."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.alerts.routes import router as alerts_router
from app.audit.routes import router as audit_router
from app.auth.middleware import require_login
from app.auth.routes import router as auth_router
from app.crew_scheduling.routes import router as crew_scheduling_router
from app.health.routes import router as health_router

app = FastAPI(title="SkyConnect Prototype API")

app.middleware("http")(require_login)


@app.exception_handler(RequestValidationError)
def invalid_input(request: Request, error: RequestValidationError) -> JSONResponse:
    """Return 400 with a clear message (brief section 8).

    FastAPI's default repeats the input, which could send a password back.
    """
    problems = [
        f"{'.'.join(str(part) for part in problem['loc'][1:])}: {problem['msg']}"
        for problem in error.errors()
    ]
    return JSONResponse(
        {"detail": "Invalid input. " + "; ".join(problems)}, status.HTTP_400_BAD_REQUEST
    )


app.include_router(health_router)
app.include_router(auth_router)
app.include_router(crew_scheduling_router)
app.include_router(alerts_router)
app.include_router(audit_router)
