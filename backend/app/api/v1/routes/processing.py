"""Processing routes - RFP analysis, classification, module allocation"""

import json
import re
import shutil
import traceback
from typing import Dict, List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from llama_index.core import Settings, VectorStoreIndex
from llama_index.core.vector_stores import ExactMatchFilter, MetadataFilters
from qdrant_client.http import models as rest

from app.core.config import settings
from app.core.dependencies import (
    get_processor,
    get_qdrant_client,
    get_storage_context,
    get_vector_store,
)
from app.services.processor import RFPProcessor

# Create separate routers
analyze_router = APIRouter()  # For /analyze (rfp analysis)
process_router = APIRouter()  # For /process (classify, extract-modules, etc.)

# Backward compatibility
router = process_router


@analyze_router.post("/rfp")
async def analyze_rfp(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
    vector_store=Depends(get_vector_store),
    storage_context=Depends(get_storage_context),
    qdrant_client=Depends(get_qdrant_client),
):
    """Analyze new RFP and generate pre-bid questions - Phase 2 of workflow"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"new_{file.filename}"
    try:
        # Save uploaded file
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # 1. Extract & Clean
        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        # --- PHASE 0: DUPLICATE RFP DETECTION (BYPASS LOGIC) ---
        print(f"\n[DEBUG] Checking for duplicate RFP: {file.filename}")
        matched_filenames = set()
        current_hash = processor.calculate_hash(clean_text)
        print(f"[DEBUG] Generated Hash: {current_hash[:10]}...")

        # 1. Exact Hash Search
        existing_signatures = qdrant_client.scroll(
            collection_name=settings.collection_name,
            scroll_filter=rest.Filter(
                must=[
                    rest.FieldCondition(
                        key="document_type", match=rest.MatchValue(value="rfp_signature")
                    ),
                    rest.Filter(
                        should=[
                            rest.FieldCondition(
                                key="full_text_hash", match=rest.MatchValue(value=current_hash)
                            ),
                            rest.FieldCondition(
                                key="metadata.full_text_hash",
                                match=rest.MatchValue(value=current_hash),
                            ),
                        ]
                    ),
                ]
            ),
            limit=1,
        )[0]

        if existing_signatures:
            m_payload = existing_signatures[0].payload
            matched_filename = m_payload.get("filename") or m_payload.get("metadata", {}).get(
                "filename"
            )
            print(f"[SUCCESS] Exact hash match found with: {matched_filename}")
            if matched_filename:
                matched_filenames.add(matched_filename)
                if "." in matched_filename:
                    matched_filenames.add(matched_filename.rsplit(".", 1)[0])
        else:
            # 2. Near-Match Similarity Search
            print(
                "[DEBUG] No exact hash match. Checking near-similarity across the ENTIRE repository..."
            )
            all_signatures = []
            offset = None

            while True:
                records, next_offset = qdrant_client.scroll(
                    collection_name=settings.collection_name,
                    scroll_filter=rest.Filter(
                        should=[
                            rest.FieldCondition(
                                key="document_type", match=rest.MatchValue(value="rfp_signature")
                            ),
                            rest.FieldCondition(
                                key="metadata.document_type",
                                match=rest.MatchValue(value="rfp_signature"),
                            ),
                            rest.FieldCondition(
                                key="document_type", match=rest.MatchValue(value="rfp_section")
                            ),
                            rest.FieldCondition(
                                key="metadata.document_type",
                                match=rest.MatchValue(value="rfp_section"),
                            ),
                        ]
                    ),
                    limit=1000,
                    offset=offset,
                    with_payload=True,
                )
                all_signatures.extend(records)
                offset = next_offset
                if offset is None:
                    break

            print(f"[DEBUG] Scanning {len(all_signatures)} historical segments...")
            for sig in all_signatures:
                payload = sig.payload
                hist_text = payload.get("text") or payload.get("metadata", {}).get("text")

                if not hist_text and "_node_content" in payload:
                    try:
                        node_data = json.loads(payload["_node_content"])
                        hist_text = node_data.get("text", "")
                    except Exception:
                        pass

                if hist_text:
                    sim_score = processor.calculate_similarity(
                        clean_text[:5000], hist_text[:5000]
                    )

                    containment_score = 0
                    if sim_score < 0.85 and len(hist_text) < 2500:
                        h_words = set(re.findall(r"\w+", hist_text.lower()))
                        n_words = set(re.findall(r"\w+", clean_text[:8000].lower()))
                        if h_words:
                            containment_score = len(h_words & n_words) / len(h_words)

                    if sim_score >= 0.85 or containment_score >= 0.90:
                        fname = (
                            payload.get("filename")
                            or payload.get("metadata", {}).get("filename")
                            or payload.get("file_name")
                            or payload.get("metadata", {}).get("file_name")
                            or payload.get("original_filename")
                        )
                        if fname:
                            matched_filenames.add(fname)
                            if "." in fname:
                                matched_filenames.add(fname.rsplit(".", 1)[0])

        # --- EXECUTE BYPASS (If any matches found) ---
        if matched_filenames:
            print(f"[SUCCESS] Found {len(matched_filenames)} similar documents: {matched_filenames}")

            # Find the Excel filename associated with this RFP
            linked_excel_candidates = {}

            scroll_filter = rest.Filter(
                must=[
                    rest.FieldCondition(
                        key="document_type", match=rest.MatchValue(value="training_chunk")
                    )
                ],
                should=[
                    rest.FieldCondition(key="original_rfp", match=rest.MatchValue(value=name))
                    for name in matched_filenames
                ]
                + [
                    rest.FieldCondition(
                        key="metadata.original_rfp", match=rest.MatchValue(value=name)
                    )
                    for name in matched_filenames
                ],
            )

            records = qdrant_client.scroll(
                collection_name=settings.collection_name,
                scroll_filter=scroll_filter,
                limit=100,
                with_payload=True,
            )[0]

            for r in records:
                p = r.payload
                excel_name = p.get("filename") or p.get("metadata", {}).get("filename")
                if excel_name:
                    linked_excel_candidates[excel_name] = (
                        linked_excel_candidates.get(excel_name, 0) + 1
                    )

            best_excel = None
            if linked_excel_candidates:
                best_excel = max(linked_excel_candidates, key=linked_excel_candidates.get)
                print(f"[DEBUG] Identified linked Excel file: {best_excel}")

            # If we found a linked Excel, read it directly
            final_questions = []

            if best_excel:
                excel_path = settings.upload_dir / best_excel
                if excel_path.exists():
                    print(f"[SUCCESS] Reading directly from historical source: {best_excel}")
                    try:
                        raw_data = processor.process_prebid_excel(str(excel_path))
                        for item in raw_data:
                            q_text = str(item.get("Question", "")).strip()
                            r_text = str(item.get("Reference", "")).strip()
                            if len(q_text) > 5:
                                final_questions.append(
                                    {
                                        "reference": r_text
                                        if r_text and len(r_text) > 2
                                        else f"HISTORICAL: {best_excel}",
                                        "section": "Historical Record",
                                        "question": q_text,
                                        "section_number": "N/A",
                                        "is_historical": True,
                                    }
                                )
                    except Exception as e:
                        print(f"[ERROR] Failed to read linked Excel: {e}")

            # Fallback: If no Excel linked, try to use the raw chunks
            if not final_questions:
                print("[WARN] No direct Excel link found. Falling back to vector store chunks...")

                all_historical = qdrant_client.scroll(
                    collection_name=settings.collection_name,
                    scroll_filter=rest.Filter(
                        must=[
                            rest.FieldCondition(
                                key="document_type", match=rest.MatchValue(value="training_chunk")
                            )
                        ]
                    ),
                    limit=2000,
                    with_payload=True,
                )[0]

                for record in all_historical:
                    p = record.payload
                    p_orig_rfp = (
                        p.get("original_rfp") or p.get("metadata", {}).get("original_rfp") or ""
                    )

                    if p_orig_rfp in matched_filenames:
                        orig_q = p.get("original_question") or p.get("metadata", {}).get(
                            "original_question"
                        )
                        if orig_q:
                            final_questions.append(
                                {
                                    "reference": "Historical Match",
                                    "section": "Stored Memory",
                                    "question": orig_q,
                                    "section_number": "N/A",
                                    "is_historical": True,
                                }
                            )

            # Check if we have results
            if final_questions:
                # Dedup
                seen = set()
                unique = []
                for q in final_questions:
                    k = re.sub(r"[\W_]+", "", q["question"].lower())
                    if k not in seen:
                        seen.add(k)
                        unique.append(q)

                print(
                    f"[SUCCESS] Returning {len(unique)} historical questions via Direct Access."
                )
                return {
                    "message": f"Historical data found via deep-link. Returning {len(unique)} verified questions.",
                    "rfp_filename": file.filename,
                    "matched_rfp": list(matched_filenames)[0],
                    "total_chunks": 0,
                    "questions_generated": len(unique),
                    "generated_questions": unique,
                    "analysis_details": {
                        "accuracy_metrics": {
                            "overall": 100.0,
                            "retrieval_confidence": 100.0,
                            "domain_relevance": 100.0,
                        }
                    },
                }
            else:
                print(
                    "[WARNING] No questions found in Knowledge Base for these matches. Proceeding to generation."
                )

        # 2. Normal Flow: Section Identification & Chunking
        chunks = processor.chunk_new_rfp(clean_text, chunk_size=512, chunk_overlap=100)

        if not chunks:
            raise HTTPException(
                status_code=400,
                detail="No functional/technical sections found in the new RFP",
            )

        # 3. Retrieve Similar Historical Chunks for each new chunk
        query_filters = MetadataFilters(
            filters=[ExactMatchFilter(key="document_type", value="training_chunk")]
        )

        index = VectorStoreIndex.from_vector_store(
            vector_store=vector_store, storage_context=storage_context
        )
        retriever = index.as_retriever(similarity_top_k=10, filters=query_filters)

        results = []
        for chunk in chunks:
            try:
                retrieval_results = retriever.retrieve(chunk.text)

                context_matches = []
                for res in retrieval_results:
                    node = res.node
                    meta = node.metadata
                    full_text = node.get_content()

                    context_matches.append(
                        {
                            "score": res.score if hasattr(res, "score") else 0.0,
                            "text": full_text,
                            "metadata": meta,
                        }
                    )

                if context_matches:
                    print(
                        f"[DEBUG] Chunk: {chunk.metadata.get('heading')} -> Found {len(context_matches)} historical pre-bid matches (Top score: {context_matches[0]['score']:.4f})"
                    )
                else:
                    print(
                        f"[DEBUG] Chunk: {chunk.metadata.get('heading')} -> No historical pre-bid matches found."
                    )
            except Exception as e:
                print(f"[ERROR] Filtered retrieval failed: {e}")
                traceback.print_exc()
                context_matches = []

            results.append(
                {
                    "chunk_id": str(id(chunk)),
                    "section_heading": chunk.metadata.get("heading", "Unknown"),
                    "section_number": chunk.metadata.get("section_number", ""),
                    "chunk_text": chunk.text,
                    "similar_historical_data": context_matches,
                }
            )

        # 4. Generate Pre-Bid Questions using LLM with RAG context
        generated_questions = processor.generate_prebid_questions(Settings.llm, results)
        message = "Analysis completed successfully"
        matched_rfp_name = None
        is_exact_match = False

        # 5. Calculate Accuracy Metrics
        retrieval_scores = [
            r["similar_historical_data"][0]["score"]
            for r in results
            if r["similar_historical_data"]
        ]
        avg_retrieval_conf = (
            (sum(retrieval_scores) / len(retrieval_scores)) if retrieval_scores else 0
        )

        core_keywords = [
            "ofsaa",
            "fccm",
            "aml",
            "kyc",
            "screening",
            "filtering",
            "ecm",
            "case management",
            "sanction",
            "watchlist",
            "threshold",
            "typology",
            "scenario",
            "alert",
            "investigation",
            "compliance",
            "analytical",
            "regulatory",
            "transaction monitoring",
            "str",
            "sar",
        ]
        domain_hits = 0
        for q in generated_questions:
            q_text = q["question"].lower()
            if any(kw in q_text for kw in core_keywords) and "?" in q_text:
                domain_hits += 1

        domain_relevance = (domain_hits / len(generated_questions)) if generated_questions else 0

        overall_accuracy = (avg_retrieval_conf * 0.4 + domain_relevance * 0.6) * 100

        return {
            "message": message,
            "rfp_filename": file.filename,
            "matched_rfp": matched_rfp_name,
            "is_exact_match": is_exact_match,
            "total_chunks": len(chunks),
            "questions_generated": len(generated_questions),
            "generated_questions": generated_questions,
            "analysis_details": {
                "accuracy_metrics": {
                    "overall": round(overall_accuracy, 1),
                    "retrieval_confidence": round(avg_retrieval_conf * 100, 1),
                    "domain_relevance": round(domain_relevance * 100, 1),
                }
            },
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error analyzing RFP: {str(e)}")
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


@router.post("/classify")
async def classify_document(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Step 3: Classify if document is Upgrade or New Implementation"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"classify_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        classification = processor.classify_document_type(clean_text)

        return {
            "filename": file.filename,
            "classification": classification,
            "message": f"Document classified as: {classification['type']}",
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error classifying document: {str(e)}")
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


@router.post("/extract-modules")
async def extract_modules(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Step 4: Extract Existing Modules (for upgrade documents)"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"extract_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        docs = processor.segment_rfp(clean_text)

        segments = []
        for doc in docs:
            segments.append(
                {
                    "content": doc.text,
                    "heading": doc.metadata.get("heading", ""),
                    "type": doc.metadata.get("type", ""),
                }
            )

        result = processor.extract_existing_modules(segments)

        return {
            "filename": file.filename,
            "extraction_result": result,
            "message": f"Found {result['total_modules_found']} existing modules",
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error extracting modules: {str(e)}")
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


@router.post("/analyze-requirements")
async def analyze_requirements(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Step 5: Analyze Requirements (for new implementation documents)"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"analyze_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        docs = processor.segment_rfp(clean_text)

        segments = []
        for doc in docs:
            segments.append(
                {
                    "content": doc.text,
                    "heading": doc.metadata.get("heading", ""),
                    "type": doc.metadata.get("type", ""),
                }
            )

        result = processor.analyze_requirements(segments)

        return {
            "filename": file.filename,
            "analysis_result": result,
            "message": f"Identified {result['total_use_cases']} use cases, {result['total_compliance_areas']} compliance areas",
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500, detail=f"Error analyzing requirements: {str(e)}"
        )
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


@router.post("/allocate-modules")
async def allocate_modules(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Step 6: Module Allocation - Understand requirements and assign appropriate OFS modules"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"allocate_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        docs = processor.segment_rfp(clean_text)

        segments = []
        for doc in docs:
            segments.append(
                {
                    "content": doc.text,
                    "heading": doc.metadata.get("heading", ""),
                    "type": doc.metadata.get("type", ""),
                }
            )

        allocated_modules = processor.allocate_modules(segments)

        return {
            "filename": file.filename,
            "allocated_modules": allocated_modules,
            "total_modules": len(allocated_modules),
            "message": f"Allocated {len(allocated_modules)} modules based on requirements",
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error allocating modules: {str(e)}")
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


@router.post("/generate-scope")
async def generate_scope(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Step 7: Scope Summary Generation - Uses templates and extracts variant-specific information"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"scope_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        classification = processor.classify_document_type(clean_text)

        docs = processor.segment_rfp(clean_text)
        segments = []
        for doc in docs:
            segments.append(
                {
                    "content": doc.text,
                    "heading": doc.metadata.get("heading", ""),
                    "type": doc.metadata.get("type", ""),
                }
            )

        scope_result = processor.generate_scope_summary(segments, classification["type"])

        return {
            "filename": file.filename,
            "scope_result": scope_result,
            "message": "Scope summary generated successfully",
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(
            status_code=500, detail=f"Error generating scope summary: {str(e)}"
        )
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


@router.post("/complete")
async def complete_process(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Complete sequential process: All steps (3-6) in one call"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"complete_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        # Step 3: Classify
        classification = processor.classify_document_type(clean_text)

        docs = processor.segment_rfp(clean_text)
        segments = []
        for doc in docs:
            segments.append(
                {
                    "content": doc.text,
                    "heading": doc.metadata.get("heading", ""),
                    "type": doc.metadata.get("type", ""),
                }
            )

        # Step 4 or 5: Based on classification
        if classification["type"] == "upgrade":
            step_4_result = processor.extract_existing_modules(segments)
            step_5_result = None
        elif classification["type"] == "new_implementation":
            step_4_result = None
            step_5_result = processor.analyze_requirements(segments)
        else:
            step_4_result = processor.extract_existing_modules(segments)
            step_5_result = processor.analyze_requirements(segments)

        # Step 6: Module Allocation (always run)
        allocated_modules = processor.allocate_modules(segments)

        # Step 7: Scope Generation
        scope_result = processor.generate_scope_summary(segments, classification["type"])

        return {
            "filename": file.filename,
            "step_3_classification": classification,
            "step_4_existing_modules": step_4_result,
            "step_5_requirements_analysis": step_5_result,
            "step_6_module_allocation": {
                "allocated_modules": allocated_modules,
                "total_modules": len(allocated_modules),
            },
            "step_7_scope_summary": scope_result,
            "message": "Complete process executed successfully",
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error in complete process: {str(e)}")
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


# ==========================================
# PHASE 4: EXECUTIVE SUMMARY GENERATION
# ==========================================

@router.post("/extract-bank-details")
async def extract_bank_details(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Step 8a: Extract bank details from RFP using LLM"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"bank_details_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        # Use LLM to extract bank details
        from llama_index.core import Settings as LlamaSettings
        llm = LlamaSettings.llm

        bank_details = processor.extract_bank_details_with_llm(llm, clean_text)

        return {
            "filename": file.filename,
            "bank_details": bank_details,
            "message": "Bank details extracted successfully"
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error extracting bank details: {str(e)}")
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass


@router.post("/executive-summary")
async def generate_executive_summary(
    file: UploadFile = File(...),
    processor: RFPProcessor = Depends(get_processor),
):
    """Step 8: Generate executive summary from RFP"""
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are accepted")

    file_path = settings.upload_dir / f"exec_summary_{file.filename}"
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        raw_text = processor.extract_text_from_pdf(str(file_path))
        clean_text = processor.clean_text(raw_text)

        # Get LLM from settings
        from llama_index.core import Settings as LlamaSettings
        llm = LlamaSettings.llm

        # Step 1: Extract bank details
        print("[DEBUG] Extracting bank details...")
        bank_details = processor.extract_bank_details_with_llm(llm, clean_text)

        # Step 2: Classify document and get segments
        print("[DEBUG] Classifying document...")
        classification = processor.classify_document_type(clean_text)

        # Step 3: Get segments for module allocation
        docs = processor.segment_rfp(clean_text)
        segments = [
            {
                "content": doc.text,
                "heading": doc.metadata.get("heading", ""),
                "type": doc.metadata.get("type", ""),
            }
            for doc in docs
        ]

        # Step 4: Allocate modules
        print("[DEBUG] Allocating modules...")
        allocated_modules = processor.allocate_modules(segments)

        # Step 5: Generate executive summary
        print("[DEBUG] Generating executive summary...")
        exec_summary = processor.generate_executive_summary(
            llm, clean_text, bank_details, allocated_modules
        )

        return {
            "filename": file.filename,
            "bank_details": bank_details,
            "classification": classification,
            "allocated_modules": allocated_modules,
            "executive_summary": exec_summary,
            "message": "Executive summary generated successfully"
        }

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error generating executive summary: {str(e)}")
    finally:
        if file_path.exists():
            try:
                file_path.unlink()
            except Exception:
                pass
