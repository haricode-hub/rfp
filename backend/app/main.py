"""FastAPI Application Entry Point"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import settings
from app.core.dependencies import get_vector_store_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan - initialize resources on startup"""
    # Initialize vector store on startup
    print("Initializing vector store...")
    get_vector_store_manager().initialize()
    print("Vector store initialized successfully")

    # Ensure upload directory exists
    settings.upload_dir.mkdir(exist_ok=True)

    yield

    # Cleanup on shutdown (if needed)
    print("Shutting down...")


def create_application() -> FastAPI:
    """Create and configure FastAPI application"""
    app = FastAPI(
        title=settings.app_name,
        debug=settings.debug,
        lifespan=lifespan,
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=settings.cors_allow_methods,
        allow_headers=settings.cors_allow_headers,
    )

    # Include API router at root level for backward compatibility with frontend
    app.include_router(api_router)

    # Root endpoint
    @app.get("/")
    async def root():
        return {"message": "RFP Knowledge Ingestion API is running"}

    # Health check endpoint
    @app.get("/health")
    async def health_check():
        """Health check endpoint"""
        try:
            manager = get_vector_store_manager()
            collections = manager.client.get_collections()
            return {
                "status": "healthy",
                "vector_store": "connected",
                "collections": [c.name for c in collections.collections],
            }
        except Exception as e:
            return {"status": "unhealthy", "error": str(e)}

    return app


app = create_application()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
