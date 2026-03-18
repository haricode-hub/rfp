"""Document routes - upload, list, delete documents"""

import json
import re
import shutil
import traceback
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from llama_index.core import Document, Settings, VectorStoreIndex
from qdrant_client.http import models as rest

from app.core.config import settings
from app.core.dependencies import (
    get_processor,
    get_qdrant_client,
    get_storage_context,
    get_vector_store,
)
from app.services.processor import RFPProcessor

# Create separate routers for different endpoint groups
doc_router = APIRouter()  # For /documents (list, delete)
upload_router = APIRouter()  # For /upload (rfp, prebid)
diag_router = APIRouter()  # For /diagnostics

# Backward compatibility - keep router as alias to doc_router
router = doc_router

# Ensure upload directory exists
settings.upload_dir.mkdir(exist_ok=True)


@doc_router.get("")
async def list_documents():
    """List all uploaded documents"""
    try:
        files = []
        for f in settings.upload_dir.iterdir():
            if f.is_file():
                if f.suffix.lower() == ".pdf":
                    category = "RFP"
                elif f.suffix.lower() in [".xlsx", ".xls"]:
                    category = "Pre-bid"
                else:
                    category = "Other"
                files.append({"name": f.name, "type": category, "size": f.stat().st_size})
        return {"documents": files}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@diag_router.get("/diagnostics")
async def diagnostics(qdrant_client=Depends(get_qdrant_client)):
    """Diagnostic endpoint to check database state"""
    try:
        # Get RFP signatures
        sigs = qdrant_client.scroll(
            collection_name=settings.collection_name,
            scroll_filter=rest.Filter(
                must=[
                    rest.FieldCondition(
                        key="document_type", match=rest.MatchValue(value="rfp_signature")
                    )
                ]
            ),
            limit=20,
        )[0]

        rfp_files = []
        for sig in sigs:
            p = sig.payload
            rfp_files.append(
                {
                    "filename": p.get("filename") or p.get("metadata", {}).get("filename"),
                    "hash": (
                        p.get("full_text_hash") or p.get("metadata", {}).get("full_text_hash", "")
                    )[:16],
                }
            )

        # Get training chunks
        chunks = qdrant_client.scroll(
            collection_name=settings.collection_name,
            scroll_filter=rest.Filter(
                must=[
                    rest.FieldCondition(
                        key="document_type", match=rest.MatchValue(value="training_chunk")
                    )
                ]
            ),
            limit=500,
        )[0]

        excel_links = {}
        for chunk in chunks:
            p = chunk.payload
            excel_name = p.get("filename") or p.get("metadata", {}).get("filename")
            orig_rfp = p.get("original_rfp") or p.get("metadata", {}).get("original_rfp")

            if excel_name:
                if excel_name not in excel_links:
                    excel_links[excel_name] = {"rfp": orig_rfp, "count": 0}
                excel_links[excel_name]["count"] += 1

        return {
            "rfp_signatures": rfp_files,
            "excel_files": excel_links,
            "total_rfps": len(rfp_files),
            "total_excel": len(excel_links),
            "total_questions": sum(d["count"] for d in excel_links.values()),
        }
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@upload_router.post("/rfp")
async def upload_rfp(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
    storage_context=Depends(get_storage_context),
):
    """Upload and process RFP PDF - Phase 1 of workflow"""
    print(f"\n[DEBUG] START: upload_rfp - File: {file.filename}")
    if not file.filename.lower().endswith(".pdf"):
        print(f"[ERROR] Rejected non-PDF file: {file.filename}")
        raise HTTPException(
            status_code=400, detail="Only PDF files are accepted for RFP upload"
        )

    file_path = settings.upload_dir / file.filename
    try:
        # Save file
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Extract and clean text
        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        # Segment RFP into functional/technical sections
        docs = processor.segment_rfp(clean_text)
        print(f"[DEBUG] Segmentation complete. Found {len(docs)} sections.")

        if not docs:
            print("[ERROR] Segmentation failed to find any functional/technical sections.")
            raise HTTPException(
                status_code=400,
                detail="No functional or technical sections found in RFP. Please verify document structure.",
            )

        # Add metadata
        for doc in docs:
            doc.metadata["filename"] = file.filename
            doc.metadata["source"] = str(file_path)
            doc.metadata["document_type"] = "rfp_section"

        # Add full document signature for duplicate detection
        full_doc_hash = processor.calculate_hash(clean_text)
        signature_doc = Document(
            text=clean_text[:5000],
            metadata={
                "filename": file.filename,
                "document_type": "rfp_signature",
                "full_text_hash": full_doc_hash,
                "original_filename": file.filename,
            },
        )
        docs.append(signature_doc)

        # Index in vector store
        VectorStoreIndex.from_documents(docs, storage_context=storage_context)

        return {
            "message": f"RFP {file.filename} processed and indexed successfully",
            "segments": len(docs),
            "sections": [
                {"heading": doc.metadata.get("heading"), "type": doc.metadata.get("type")}
                for doc in docs
            ],
        }
    except Exception as e:
        traceback.print_exc()
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Error processing RFP: {str(e)}")


@doc_router.delete("/{filename}")
async def delete_document(filename: str, qdrant_client=Depends(get_qdrant_client)):
    """Delete a document from filesystem and vector store."""
    try:
        file_path = settings.upload_dir / filename

        # Delete associated points from Qdrant
        qdrant_client.delete(
            collection_name=settings.collection_name,
            points_selector=rest.Filter(
                should=[
                    rest.FieldCondition(key="filename", match=rest.MatchValue(value=filename)),
                    rest.FieldCondition(
                        key="metadata.filename", match=rest.MatchValue(value=filename)
                    ),
                    rest.FieldCondition(key="original_rfp", match=rest.MatchValue(value=filename)),
                    rest.FieldCondition(
                        key="metadata.original_rfp", match=rest.MatchValue(value=filename)
                    ),
                ]
            ),
        )

        # Delete file from filesystem
        if file_path.exists():
            file_path.unlink()
            return {"message": f"Document {filename} deleted successfully"}
        else:
            return {
                "message": f"Document {filename} removed from vector store (file not found on disk)"
            }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error deleting document: {str(e)}")


@upload_router.post("/prebid")
async def upload_prebid(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
    vector_store=Depends(get_vector_store),
    storage_context=Depends(get_storage_context),
):
    """Upload pre-bid questions and align with RFP context - Phase 1 of workflow"""
    if not file.filename.lower().endswith((".xlsx", ".xls")):
        raise HTTPException(
            status_code=400,
            detail="Only Excel files (.xlsx, .xls) are accepted for pre-bid upload",
        )

    file_path = settings.upload_dir / file.filename
    try:
        # Save file
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Process Excel to extract Q&A pairs
        questions = processor.process_prebid_excel(str(file_path))

        if not questions:
            raise HTTPException(status_code=400, detail="No questions found in Excel file")

        # Create index from existing vector store for querying
        index = VectorStoreIndex.from_vector_store(
            vector_store=vector_store, storage_context=storage_context
        )
        query_engine = index.as_query_engine(similarity_top_k=2)

        aligned_docs = []
        skipped = 0

        for q in questions:
            q_text = str(q.get("Question", "")).strip()
            a_text = str(q.get("Answer", "")).strip()
            ref_text = str(q.get("Reference", "")).strip()

            if not q_text or len(q_text) < 10:
                skipped += 1
                continue

            # Explicitly exclude common header noise
            noise_headers = ["sl.no", "sl no", "serial", "s.no", "ref", "index"]
            if any(
                h == q_text.lower() or q_text.lower().startswith(h) for h in noise_headers
            ) and len(q_text) < 10:
                skipped += 1
                continue

            # Semantic Alignment: Find RFP sections related to this question
            source_rfp = "Unknown"
            context = "Context not found in knowledge base."

            try:
                response = query_engine.query(
                    f"Find the RFP section that discusses: {q_text}"
                )
                context = str(response)
                if hasattr(response, "source_nodes") and response.source_nodes:
                    node_meta = response.source_nodes[0].node.metadata
                    source_rfp = (
                        node_meta.get("filename")
                        or node_meta.get("file_name")
                        or "Unknown"
                    )
            except Exception as e:
                print(
                    f"Warning: Could not retrieve context for question: {q_text[:50]}... Error: {e}"
                )

            # ENHANCED: If semantic search failed, try intelligent filename matching
            if source_rfp == "Unknown":
                excel_keywords = set(re.findall(r"\w+", file.filename.lower()))
                noise_words = {
                    "prebid",
                    "queries",
                    "query",
                    "copy",
                    "of",
                    "xlsx",
                    "xls",
                    "pdf",
                    "document",
                    "bid",
                }
                excel_core = {
                    k for k in excel_keywords if len(k) >= 4 and k not in noise_words
                }

                best_match = None
                best_score = 0

                for uploaded_file in settings.upload_dir.glob("*.pdf"):
                    rfp_keywords = set(re.findall(r"\w+", uploaded_file.name.lower()))
                    rfp_core = {
                        k for k in rfp_keywords if len(k) >= 4 and k not in noise_words
                    }

                    overlap = len(excel_core & rfp_core)
                    if overlap > best_score:
                        best_score = overlap
                        best_match = uploaded_file.name

                if best_match and best_score >= 1:
                    source_rfp = best_match
                    print(
                        f"[SMART LINK] Matched '{file.filename}' to '{best_match}' (overlap: {best_score} keywords)"
                    )

            # Create training chunk with structure
            content = f"""RFP Context: {context}

Pre-Bid Question: {q_text}

Answer Provided: {a_text}"""

            aligned_docs.append(
                Document(
                    text=content,
                    metadata={
                        "filename": file.filename,
                        "document_type": "training_chunk",
                        "original_question": q_text,
                        "original_reference": ref_text,
                        "original_rfp": source_rfp,
                        "alignment": "semantic",
                        "has_answer": bool(a_text),
                    },
                )
            )

        if not aligned_docs:
            raise HTTPException(
                status_code=400,
                detail=f"No valid questions could be processed. Skipped: {skipped}",
            )

        # Index the aligned training chunks
        VectorStoreIndex.from_documents(aligned_docs, storage_context=storage_context)

        return {
            "message": f"Pre-bid document {file.filename} processed successfully",
            "total_questions": len(questions),
            "aligned_chunks": len(aligned_docs),
            "skipped": skipped,
        }
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(
            status_code=500, detail=f"Error processing pre-bid document: {str(e)}"
        )
