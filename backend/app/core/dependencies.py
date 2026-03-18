"""Dependency injection for FastAPI routes"""

from functools import lru_cache
from typing import Generator

import qdrant_client
from llama_index.core import Settings as LlamaSettings
from llama_index.core import StorageContext
from llama_index.embeddings.openai import OpenAIEmbedding
from llama_index.llms.openrouter import OpenRouter
from llama_index.vector_stores.qdrant import QdrantVectorStore

from app.core.config import settings
from app.services.processor import RFPProcessor


class VectorStoreManager:
    """Manages vector store and Qdrant client lifecycle"""

    def __init__(self):
        self._client: qdrant_client.QdrantClient | None = None
        self._vector_store: QdrantVectorStore | None = None
        self._storage_context: StorageContext | None = None
        self._initialized = False

    def initialize(self) -> None:
        """Initialize vector store and LlamaIndex settings"""
        if self._initialized:
            return

        if not settings.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables.")

        # Configure LLM
        LlamaSettings.llm = OpenRouter(
            api_key=settings.openrouter_api_key,
            model=settings.openrouter_model,
            max_tokens=2048,  # Increased for complete executive summary generation
        )

        # Configure embeddings
        LlamaSettings.embed_model = OpenAIEmbedding(
            model=settings.embedding_model,
            api_key=settings.openrouter_api_key,
            api_base="https://openrouter.ai/api/v1",
        )

        # Initialize Qdrant Client (Local)
        self._client = qdrant_client.QdrantClient(path=settings.qdrant_path)

        # Create collection if it doesn't exist
        try:
            self._client.get_collection(settings.collection_name)
        except Exception:
            pass  # Collection doesn't exist, will be created on first insert

        self._vector_store = QdrantVectorStore(
            client=self._client,
            collection_name=settings.collection_name,
        )

        self._storage_context = StorageContext.from_defaults(vector_store=self._vector_store)
        LlamaSettings.chunk_size = settings.chunk_size
        LlamaSettings.chunk_overlap = settings.chunk_overlap

        self._initialized = True

    @property
    def client(self) -> qdrant_client.QdrantClient:
        """Get Qdrant client"""
        if not self._initialized:
            self.initialize()
        return self._client

    @property
    def vector_store(self) -> QdrantVectorStore:
        """Get vector store"""
        if not self._initialized:
            self.initialize()
        return self._vector_store

    @property
    def storage_context(self) -> StorageContext:
        """Get storage context"""
        if not self._initialized:
            self.initialize()
        return self._storage_context


# Global instances
vector_store_manager = VectorStoreManager()


@lru_cache
def get_processor() -> RFPProcessor:
    """Get cached RFP processor instance"""
    return RFPProcessor()


def get_vector_store_manager() -> VectorStoreManager:
    """Get vector store manager"""
    if not vector_store_manager._initialized:
        vector_store_manager.initialize()
    return vector_store_manager


def get_qdrant_client() -> qdrant_client.QdrantClient:
    """Get Qdrant client dependency"""
    return get_vector_store_manager().client


def get_vector_store() -> QdrantVectorStore:
    """Get vector store dependency"""
    return get_vector_store_manager().vector_store


def get_storage_context() -> StorageContext:
    """Get storage context dependency"""
    return get_vector_store_manager().storage_context
