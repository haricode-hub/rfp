# RFP OFSAA Backend

A FastAPI-based backend for RFP (Request for Proposal) knowledge ingestion and processing, specialized for Oracle OFSAA/FCCM compliance solutions.

## Features

- **RFP Document Processing**: Upload and analyze PDF RFPs with automatic segmentation
- **Pre-bid Question Extraction**: Extract Q&A pairs from Excel files
- **Intelligent Analysis**: AI-powered pre-bid question generation using RAG
- **Document Classification**: Automatic classification of upgrade vs new implementation
- **Module Allocation**: Smart allocation of OFS modules based on requirements
- **Scope Generation**: Automated scope summary generation using templates
- **Export Options**: Export to Excel, Word (DOCX), and PDF formats

## Project Structure

```
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # Application entry point
│   ├── api/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       └── routes/
│   │           ├── documents.py   # Document upload/management
│   │           ├── processing.py  # RFP analysis & processing
│   │           └── exports.py     # Export functionality
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # Application configuration
│   │   └── dependencies.py  # Dependency injection
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py       # Pydantic models
│   └── services/
│       ├── __init__.py
│       └── processor.py     # Core RFP processing logic
├── pyproject.toml           # UV/Python project config
├── .env.example             # Example environment variables
└── README.md
```

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) - Fast Python package manager

## Quick Start with UV

### 1. Install UV

```bash
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# macOS/Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Setup Project

```bash
# Navigate to backend directory
cd backend

# Create virtual environment and install dependencies
uv sync

# Copy environment variables template
copy .env.example .env  # Windows
cp .env.example .env    # macOS/Linux

# Edit .env with your API keys
```

### 3. Configure Environment

Edit `.env` file with your settings:

```env
OPENROUTER_API_KEY=your_key_here
```

### 4. Run the Server

```bash
# Development mode with auto-reload
uv run uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Or using the module directly
uv run python -m app.main
```

The API will be available at `http://localhost:8000`

## API Documentation

Once running, access:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### Documents
- `GET /api/v1/documents` - List all documents
- `POST /api/v1/documents/upload/rfp` - Upload RFP PDF
- `POST /api/v1/documents/upload/prebid` - Upload pre-bid Excel
- `DELETE /api/v1/documents/{filename}` - Delete document
- `GET /api/v1/documents/diagnostics` - System diagnostics

### Processing
- `POST /api/v1/process/analyze/rfp` - Analyze RFP and generate questions
- `POST /api/v1/process/classify` - Classify document type
- `POST /api/v1/process/extract-modules` - Extract existing modules
- `POST /api/v1/process/analyze-requirements` - Analyze requirements
- `POST /api/v1/process/allocate-modules` - Smart module allocation
- `POST /api/v1/process/generate-scope` - Generate scope summary
- `POST /api/v1/process/complete` - Run complete workflow

### Exports
- `POST /api/v1/export/questions` - Export questions to Excel
- `POST /api/v1/export/modules` - Export modules to Excel
- `POST /api/v1/export/scope` - Export scope to DOCX/PDF

### Health
- `GET /` - Root endpoint
- `GET /health` - Health check

## Development

### Running Tests

```bash
uv run pytest
```

### Code Formatting & Linting

```bash
# Format code
uv run ruff format .

# Lint code
uv run ruff check .
```

### Adding Dependencies

```bash
# Add a production dependency
uv add package-name

# Add a development dependency
uv add --dev package-name
```

## Configuration

All configuration is managed through environment variables. See `.env.example` for available options.

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENROUTER_API_KEY` | OpenRouter API key | Required |
| `OPENROUTER_MODEL` | LLM model to use | `openai/gpt-4o-mini` |
| `EMBEDDING_MODEL` | Embedding model | `text-embedding-3-large` |
| `UPLOAD_DIR` | Upload directory | `uploads` |
| `QDRANT_PATH` | Qdrant data path | `./qdrant_data` |
| `DEBUG` | Debug mode | `false` |
| `CHUNK_SIZE` | Document chunk size | `1024` |
| `CHUNK_OVERLAP` | Chunk overlap | `200` |

## License

Proprietary - All rights reserved
