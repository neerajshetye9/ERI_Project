"""
FastAPI Application Entrypoint for CSE-AI-04 Rider Behaviour Analysis System.
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.config import settings
from src.db.database import init_db
from src.api.routes_telemetry import router as telemetry_router
from src.api.routes_scoring import router as scoring_router
from src.api.websocket_stream import router as websocket_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: initialize database schemas on startup."""
    try:
        await init_db()
    except Exception as e:
        print(f"[API INIT] Database initialization warning (running in degraded mode): {e}")
    yield


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Microservice API for Time-Series Rider Behaviour Classification, Scoring, and Reporting.",
    lifespan=lifespan,
)

# Enable Cross-Origin Resource Sharing (CORS) for Frontend Dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(telemetry_router)
app.include_router(scoring_router)
app.include_router(websocket_router)


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint for Docker container orchestration."""
    return {
        "status": "HEALTHY",
        "service": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/", tags=["Root"])
async def root():
    """Root redirect and welcome message."""
    return {
        "message": "CSE-AI-04: AI-Based Rider Behaviour Analysis System API",
        "docs_url": "/docs",
        "health_url": "/health",
    }
