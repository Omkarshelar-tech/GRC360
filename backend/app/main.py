from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.api.v1.auth import router as auth_router
from app.api.v1.organizations import router as org_router
from app.core.config import settings

app = FastAPI(
    title="GRC360 API",
    description="GRC360 Backend Development Environment Service",
    version="0.1.0",
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(org_router, prefix="/api/v1/organizations", tags=["organizations"])

class HealthResponse(BaseModel):
    status: str

@app.get("/health", response_model=HealthResponse)
def get_health() -> dict[str, str]:
    """Simple health check endpoint returning status: healthy."""
    return {"status": "healthy"}
