"""API v1 module"""

from fastapi import APIRouter

from app.api.v1.routes import documents, exports, processing

api_router = APIRouter()

# Documents routes (list, delete)
api_router.include_router(documents.doc_router, prefix="/documents", tags=["documents"])

# Upload routes at /upload
api_router.include_router(documents.upload_router, prefix="/upload", tags=["upload"])

# Diagnostics at root /diagnostics
api_router.include_router(documents.diag_router, tags=["diagnostics"])

# Analysis routes at root /analyze
api_router.include_router(processing.analyze_router, prefix="/analyze", tags=["analysis"])

# Processing routes at /process (classify, extract-modules, etc.)
api_router.include_router(processing.process_router, prefix="/process", tags=["processing"])

# Export routes at /export
api_router.include_router(exports.router, prefix="/export", tags=["exports"])
