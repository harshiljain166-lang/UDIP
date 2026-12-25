from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings

from app.api.routes.ingestion import router as ingestion_router
from app.api.routes.interpretation import router as interpretation_router
from app.api.routes.representation import router as representation_router
from app.api.routes.quality import router as quality_router
from app.api.routes.data_cleaning import router as data_cleaning_router
from app.api.routes.data_integration import router as data_integration_router
from app.api.routes.workflow import router as workflow_router
from app.api.routes.analytics import router as analytics_router

from app.security.governance_routes import router as governance_router
from app.security.routes import router as security_router


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = (
            "strict-origin-when-cross-origin"
        )
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=()"
        )

        if request.url.path.startswith("/api/v1/security"):
            response.headers["Cache-Control"] = "no-store"

        return response


app = FastAPI(
    title="UDIP - Universal Data Intelligence Platform",
    description=(
        "A modular platform for universal data ingestion, "
        "interpretation, processing and intelligence."
    ),
    version="0.1.0",
)


@app.get("/")
def home():
    return {
        "project": "UDIP",
        "message": "Universal Data Intelligence Platform is running.",
        "version": "0.1.0",
        "status": "operational",
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "UDIP Backend",
    }


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
    ],
)

app.add_middleware(SecurityHeadersMiddleware)

app.include_router(ingestion_router)
app.include_router(interpretation_router)
app.include_router(representation_router)
app.include_router(quality_router)
app.include_router(data_cleaning_router)
app.include_router(data_integration_router)
app.include_router(workflow_router)
app.include_router(analytics_router)

app.include_router(security_router)
app.include_router(governance_router)
