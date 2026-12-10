"""Backend entry point: creates the FastAPI app and registers the routes."""

from fastapi import FastAPI

from app.health.routes import router as health_router

app = FastAPI(title="SkyConnect Prototype API")

app.include_router(health_router)
