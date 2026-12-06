"""
FastAPI Application Entrypoint for CSE-AI-04 2-Wheeler Rider Behaviour Analysis System.
"""

from contextlib import asynccontextmanager
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.api.routes_auth import router as auth_router, seed_demo_users
from src.api.routes_scoring import router as scoring_router
from src.api.routes_telemetry import router as telemetry_router
from src.api.routes_users import router as users_router
from src.api.websocket_stream import router as websocket_router
from src.config import settings
from src.db.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize database schemas and demo accounts."""
    try:
        await init_db()
        await seed_demo_users()
    except Exception as e:
        print(f"[API INIT] Database initialization warning (running in degraded mode): {e}")
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Multi-User Elespa ERI v2 2-Wheeler Telemetry, PyTorch Bi-LSTM Behaviour Classifier, Scoring & 3D Visualization API.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(users_router)
app.include_router(telemetry_router)
app.include_router(scoring_router)
app.include_router(websocket_router)

_frontend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend"))
if os.path.isdir(_frontend_dir):
    app.mount("/dashboard", StaticFiles(directory=_frontend_dir, html=True), name="dashboard")


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "HEALTHY",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/", tags=["Root"])
async def root():
    return {
        "message": "CSE-AI-04: 2-Wheeler Rider Behaviour Intelligence Platform (Elespa ERI v2)",
        "docs_url": "/docs",
        "dashboard_url": "/dashboard",
        "health_url": "/health",
    }
