"""RFP Processor Service - Core business logic for RFP processing"""

import hashlib
import re
from collections import Counter
from typing import Any, Dict, List

import fitz
import pandas as pd
from llama_index.core import Document, PromptTemplate
from llama_index.core.node_parser import SentenceSplitter


class RFPProcessor:
    """Processor for RFP documents with OFSAA/FCCM domain knowledge"""

    def __init__(self):
        self.node_parser = SentenceSplitter(chunk_size=1024, chunk_overlap=200)

        # Classification keywords
        self.upgrade_keywords = [
            "upgrade",
            "migration",
            "enhancement",
            "modernization",
            "replacement",
            "transition",
        ]
        self.new_keywords = [
            "implementation",
            "installation",
            "deployment",
            "setup",
            "commissioning",
            "greenfield",
        ]

        self.TEMPLATES = {
            "INSTALLATION": {
                "title": "PROJECT SCOPE TEMPLATE – INSTALLATION",
                "content": """Project Scope
To align with the goals of {bank_name}, JMR proposes an initial implementation of the Oracle FCCM / OFSAA solution as an out-of-the-box implementation. The project would be deployed {deployment_model}. This approach would help the Compliance teams of the Bank to gain first-hand experience and expertise in using a world-class system efficiently. It also helps in ensuring that Customer Experience is not impacted by deployment of real-time features of Customer Screening and Customer Profiling.
Keeping these critical aspects in view, JMR has drawn up the below scope and deliverables. The implementation would be carried out in phases, and the modules in scope would be aligned to the Bill of Material proposed by Oracle. The project would be implemented in an onsite/offshore delivery model.
________________________________________
Scope of Activities
The broad scope of JMR's engagement in this project is for an out-of-the-box solution implementation of Oracle OFSAA business solutions for the modules listed.
The scope of activities includes the following:
•	Installation, parameterization, and configuration of the OFSAA modules in scope.
•	Conducting an initial workshop to determine the reports to be implemented. This workshop would be conducted at a single location to ensure standardization of requirements and sharing of ideas and thoughts.
•	Detailed walkthrough of solution features and functionalities.
•	Execution of batches using golden data to demonstrate system working and mitigate implementation risks.
•	Data assessment activities to ensure the quality of data moving into OFSAA modules is of acceptable standards.
•	Sharing APIs for OFSAA Customer Screening and Transaction Filtering modules. The Bank would make necessary changes to source systems for consuming the results.
•	Execution of System Integration Testing (SIT), including running batches and validating scenarios in the Bank's environment.
•	Deployment of out-of-the-box reports along with agreed additional custom reports, subject to availability of prerequisite analytics components.
•	Delivery of standard project documentation and project-related artefacts in English.
•	Assistance in Go-Live activities.
•	Provision of post-go-live support for a period as specified in the RFP.
________________________________________
Training
•	Delivery of detailed onsite functional and technical training to the Bank's teams, covering OFSAA modules in scope, scenarios, case management, risk scoring methodologies, and compliance best practices.
•	Training would be conducted for the agreed duration and number of users as defined in the RFP.""",
            },
            "UPGRADE": {
                "title": "PROJECT SCOPE TEMPLATE – UPGRADATION",
                "content": """Project Scope – Upgrade
The requirement of {bank_name} is complex and exhaustive. JMR believes that the entire requirement needs to be addressed in a phased approach to meet the AML goals of the Bank. As part of the initial phase of the project, JMR recommends conducting an AS-IS system and compliance program health check. This exercise would help in identifying areas that need to be strengthened for alignment with the technology transformation being undertaken.
This exercise would be delivered by industry experts with experience in delivering similar engagements globally. At the end of the assessment, JMR will deliver a comprehensive report outlining areas requiring further focus and best practices that can be integrated as part of the upgrade program.
________________________________________
Scope for Upgrade
Following activities are planned as part of the upgrade project. JMR would follow its time-tested Oracle methodology for this engagement.
The scope includes the following activities:
•	Conducting initial workshops to outline features and functionalities of the target OFSAA AML, KYC, ECM, CS, and TF modules.
•	Review of policies and processes.
•	Risk categorization to support adoption of a risk-based approach.
•	Review of the existing compliance program.
•	Execution of an AS-IS system and application health check.
•	Sharing of global best practices relevant to AML and compliance.
•	Assessment of impact of version changes and guidance on sourcing additional data elements, if required.
•	Extraction, transformation, and loading of data from source systems.
•	Configuration changes required to support upgrade to the target OFSAA version.
•	Retrofitting and testing of existing custom scenarios.
•	Migration of existing data to the upgraded environment.
•	Replication of reports and dashboards in the upgraded environment using Oracle analytics tools.
•	Execution of System Integration Testing (SIT) by JMR.
•	Assistance to the Bank during User Acceptance Testing (UAT) for the agreed duration.
•	Delivery of standard project documentation and project-related artefacts.
•	Provision of post-implementation support for a defined period from the date of go-live.
________________________________________
Upgrade Approach
The upgrade will be executed in the following phases:
Assessment Phase
•	Assessment of metadata, configurations, and customizations.
•	Definition of migration and upgrade strategy.
Upgrade Phase
•	Enhancement of data models to align with the target OFSAA version.
•	Execution of version-to-version upgrade in a phased manner as prescribed by Oracle.
•	Automated metadata migration using Oracle migration tools.
•	Replication of reports and dashboards in the upgraded environment.
User Acceptance Testing
•	Verification of target reports against source reports.
•	Validation of record counts and access rights in the target environment.
Go-Live & Post-Production Support
•	Assistance during go-live activities.
•	Provision of post-production support for the period specified in the RFP.""",
            },
        }

        self.VARIANT_CONTENT = {
            "INSTALLATION": [
                "OFSAA infrastructure & FCCM installation",
                "FSDM deployment",
                "Baseline parameterization",
                "Two rounds of data assessment",
                "New out-of-the-box AML & Fraud scenarios",
                "Standard reports + 10 custom reports",
                "Two weeks of end-user training",
            ],
            "UPGRADE": [
                "AS-IS health check & gap analysis",
                "Version impact assessment",
                "Data migration to latest OFSAA version",
                "Retrofitting of existing custom scenarios & rules",
                "Enablement of new features (e.g., KYC RAOR)",
                "One round of data assessment",
                "Report & dashboard replication",
                "One week of focused training",
            ],
        }

        # Module definitions with keywords and descriptions
        self.modules = {
            "OFS Analytical Applications Infrastructure": {
                "keywords": [
                    "infrastructure",
                    "analytical infrastructure",
                    "aai",
                    "ofs aai",
                    "platform setup",
                    "system architecture",
                    "deployment",
                    "server configuration",
                    "application server",
                    "database",
                    "schema",
                    "tablespace",
                    "environment setup",
                    "installation",
                    "upgrade",
                    "patching",
                    "framework",
                    "metadata framework",
                    "security configuration",
                    "user management",
                    "role management",
                    "access control",
                    "system administration",
                    "admin console",
                    "integration framework",
                    "batch framework",
                ],
                "description": (
                    "Provides the core analytical platform, data processing engines, "
                    "security framework, and administrative services required to deploy, "
                    "run, and manage all OFS applications."
                ),
            },
            "OFS Know Your Customer": {
                "keywords": [
                    "kyc",
                    "know your customer",
                    "customer onboarding",
                    "onboarding workflow",
                    "due diligence",
                    "customer due diligence",
                    "cdd",
                    "enhanced due diligence",
                    "edd",
                    "risk rating",
                    "customer risk rating",
                    "customer profile",
                    "customer lifecycle",
                    "beneficial owner",
                    "ubo",
                    "periodic review",
                    "customer refresh",
                ],
                "description": (
                    "Manages customer onboarding and lifecycle risk through "
                    "due diligence, risk scoring, beneficial ownership analysis, "
                    "and periodic customer reviews."
                ),
            },
            "OFS Anti Money Laundering": {
                "keywords": [
                    "aml",
                    "anti money laundering",
                    "transaction monitoring",
                    "tm",
                    "suspicious transaction",
                    "suspicious activity",
                    "scenario",
                    "rule-based scenario",
                    "threshold",
                    "alert generation",
                    "pattern detection",
                    "behavioral monitoring",
                    "money laundering typology",
                    "structuring",
                    "smurfing",
                ],
                "description": (
                    "Identifies suspicious financial behavior using scenario-based "
                    "transaction monitoring, thresholds, and pattern detection techniques."
                ),
            },
            "OFS Customer Screening": {
                "keywords": [
                    "customer screening",
                    "name screening",
                    "watchlist screening",
                    "sanctions screening",
                    "pep",
                    "politically exposed person",
                    "sdn",
                    "ofac",
                    "eu sanctions",
                    "un sanctions",
                    "blacklist",
                    "watchlist",
                    "adverse media",
                    "negative news",
                    "fuzzy matching",
                    "name matching",
                ],
                "description": (
                    "Screens customers against sanctions, PEP, and adverse media lists "
                    "using fuzzy matching and configurable screening rules."
                ),
            },
            "Oracle Enterprise Data Quality": {
                "keywords": [
                    "data quality",
                    "edq",
                    "oracle edq",
                    "data profiling",
                    "data assessment",
                    "data cleansing",
                    "data enrichment",
                    "standardization",
                    "normalization",
                    "parsing",
                    "address validation",
                    "deduplication",
                    "duplicate detection",
                    "data matching",
                    "record linkage",
                    "golden record",
                ],
                "description": (
                    "Ensures high-quality, standardized, and de-duplicated data through "
                    "profiling, cleansing, matching, and enrichment processes."
                ),
            },
            "OFS Financial Crime and Compliance Management Analytics": {
                "keywords": [
                    "analytics",
                    "advanced analytics",
                    "management reporting",
                    "regulatory reporting",
                    "dashboard",
                    "executive dashboard",
                    "kpi",
                    "key performance indicator",
                    "statistics",
                    "trend analysis",
                    "risk metrics",
                    "compliance metrics",
                    "bi",
                    "business intelligence",
                    "fccm analytics",
                ],
                "description": (
                    "Provides analytical insights, dashboards, and management reporting "
                    "to monitor financial crime risks and compliance effectiveness."
                ),
            },
            "OFS Investigation Tool Kit": {
                "keywords": [
                    "investigation tool kit",
                    "itk",
                    "visual investigation",
                    "link analysis",
                    "relationship analysis",
                    "network analysis",
                    "entity relationship",
                    "graph analysis",
                    "network visualization",
                    "social network analysis",
                    "case visualization",
                ],
                "description": (
                    "Supports investigators with advanced visualization, link analysis, "
                    "and network discovery to uncover complex relationships."
                ),
            },
            "OFS Transaction Filtering": {
                "keywords": [
                    "transaction filtering",
                    "payment screening",
                    "real-time screening",
                    "swift message",
                    "swift mt",
                    "wire transfer",
                    "cross-border payment",
                    "payment message",
                    "sanctions filtering",
                    "embargo",
                    "blocked transaction",
                    "tf",
                ],
                "description": (
                    "Performs real-time screening of payments and wire transfers "
                    "against sanctions and embargo lists."
                ),
            },
            "OFS Enterprise Case Management": {
                "keywords": [
                    "case management",
                    "enterprise case management",
                    "ecm",
                    "alert management",
                    "alert handling",
                    "workflow",
                    "case workflow",
                    "investigation workflow",
                    "case assignment",
                    "escalation",
                    "case closure",
                    "disposition",
                    "regulatory filing",
                    "sar filing",
                    "audit trail",
                ],
                "description": (
                    "Centralizes alert handling, investigation workflows, "
                    "case documentation, and regulatory reporting."
                ),
            },
            "OFS Fraud": {
                "keywords": [
                    "fraud",
                    "fraud detection",
                    "internal fraud",
                    "external fraud",
                    "account takeover",
                    "application fraud",
                    "credit card fraud",
                    "payment fraud",
                    "first party fraud",
                    "merchant fraud",
                    "fraud scenario",
                ],
                "description": (
                    "Detects and prevents fraudulent activities across channels "
                    "including internal, payment, and application fraud."
                ),
            },
        }

        # Signature keywords for high-precision module detection
        self.signature_map = {
            "OFS Analytical Applications Infrastructure": [
                "aai",
                "ofs aai",
                "analytical applications infrastructure",
                "foundational framework",
                "infrastructure setup",
            ],
            "OFS Know Your Customer": [
                "kyc",
                "customer onboarding",
                "due diligence",
                "cdd",
                "edd",
            ],
            "OFS Anti Money Laundering": [
                "aml",
                "transaction monitoring",
                "money laundering",
                "suspicious activity",
            ],
            "OFS Customer Screening": [
                "customer screening",
                "watchlist",
                "sanctions",
                "pep screening",
            ],
            "Oracle Enterprise Data Quality": [
                "edq",
                "data quality",
                "data cleansing",
                "data profiling",
            ],
            "OFS Financial Crime and Compliance Management Analytics": [
                "fccm analytics",
                "compliance analytics",
                "regulatory reporting",
                "executive dashboard",
            ],
            "OFS Investigation Tool Kit": [
                "itk",
                "investigation tool kit",
                "link analysis",
                "network analysis",
            ],
            "OFS Transaction Filtering": [
                "transaction filtering",
                "swift screening",
                "payment screening",
                "filter engine",
            ],
            "OFS Enterprise Case Management": [
                "ecm",
                "case management",
                "enterprise case management",
                "alert management",
            ],
            "OFS Fraud": [
                "internal fraud",
                "account takeover",
                "application fraud",
                "fraud detection",
            ],
        }

    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """Extract text from PDF file"""
        text = ""
        try:
            with fitz.open(pdf_path) as doc:
                for page in doc:
                    text += page.get_text()
            return text
        except Exception as e:
            raise Exception(f"Error extracting text from PDF: {str(e)}")

    def clean_text(self, text: str) -> str:
        """Remove noise and normalize text while PRESERVING structural newlines."""
        # 1. Normalize horizontal whitespace (tabs, non-breaking spaces -> single space)
        text = re.sub(r"[ \t\r\f\v]+", " ", text)

        # 2. Remove page numbers (e.g., "Page 1 of 50")
        text = re.sub(r"Page \d+ of \d+", "", text, flags=re.IGNORECASE)

        # 3. Collapse multiple newlines into max 2 (paragraph breaks)
        text = re.sub(r"\n\s*\n", "\n\n", text)

        # 4. Remove control characters but keep newlines
        text = re.sub(r"[\x00-\x09\x0b\x0c\x0e-\x1f\x7f]", "", text)

        return text.strip()

    def calculate_hash(self, text: str) -> str:
        """Calculate SHA-256 hash of normalized text for exact match detection."""
        # Normalize text to handle minor whitespace differences
        normalized = re.sub(r"\s+", "", text).lower()
        return hashlib.sha256(normalized.encode()).hexdigest()

    def calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate cosine similarity between two texts using word frequency."""
        # Tokenize (simple word-based)
        words1 = re.findall(r"\w+", text1.lower())
        words2 = re.findall(r"\w+", text2.lower())

        if not words1 or not words2:
            return 0.0

        counter1 = Counter(words1)
        counter2 = Counter(words2)

        # Get all unique words
        all_words = set(counter1.keys()) | set(counter2.keys())

        # Calculate dot product and vectors' magnitudes
        dot_product = sum(counter1[w] * counter2[w] for w in all_words)
        magnitude1 = sum(v**2 for v in counter1.values()) ** 0.5
        magnitude2 = sum(v**2 for v in counter2.values()) ** 0.5

        if not magnitude1 or not magnitude2:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)

    def segment_rfp(self, text: str) -> List[Document]:
        """Hierarchical segmentation of RFP into functional/technical sections."""
        sections = []
        lines = text.split("\n")
        print(f"[DEBUG] Segmenting text with {len(lines)} lines...")

        # Header patterns
        header_patterns = [
            r"^(\d+(?:\.\d+)+)\s+(.*)",  # Strict x.x.x Title
            r"^(\d+\.)\s+(.*)",  # 1. Title
            r"^(SECTION|PART|CHAPTER|ANNEX|ANNEXURE)\s+([A-Z0-9]+)[:.\s]+(.*)",
        ]

        # Classification keywords
        tech_keywords = [
            "technical",
            "architecture",
            "system",
            "infrastructure",
            "hardware",
            "software",
            "security",
            "specification",
            "solution",
            "it ",
        ]
        func_keywords = [
            "functional",
            "scope",
            "requirement",
            "feature",
            "capability",
            "business",
            "process",
            "workflow",
            "operational",
            "objective",
        ]
        exclude_keywords = [
            "commercial",
            "pricing",
            "legal",
            "contract",
            "terms",
            "condi",
            "bid",
            "submission",
            "instruction",
            "profile",
            "background",
            "eligibility",
            "evaluation",
            "payment",
            "checklist",
        ]

        current_hierarchy = {}
        current_section_lines = []
        current_heading_number = "0"
        current_heading_text = "General Information"
        current_type = "technical"

        def get_inherited_type(number_part):
            if "." in number_part:
                parent = number_part.rsplit(".", 1)[0]
                return current_hierarchy.get(parent, "technical")
            return "technical"

        found_count = 0

        for line in lines:
            line = line.strip()
            if not line:
                continue

            match = None
            found_num = ""
            found_text = ""

            # Check for Header
            is_header = False
            for pat in header_patterns:
                m = re.match(pat, line, re.IGNORECASE)
                if m:
                    if len(line) > 150:
                        continue

                    is_header = True
                    match = m
                    groups = m.groups()
                    if len(groups) == 2:
                        found_num = groups[0].strip().rstrip(".")
                        found_text = groups[1].strip()
                    elif len(groups) == 3:
                        found_num = f"{groups[0]} {groups[1]}"
                        found_text = groups[2].strip()
                    break

            # Detect implicit headers (All Caps short lines might be headers)
            if not is_header and len(line) < 100 and line.isupper() and len(line) > 4:
                if not any(stop in line.lower() for stop in [".", ",", ";"]):
                    is_header = True
                    found_num = "Heading"
                    found_text = line

            if is_header and len(found_text) > 3:
                # Save Previous Section
                if current_section_lines:
                    full_text = "\n".join(current_section_lines)
                    if len(full_text) > 50:
                        sections.append(
                            Document(
                                text=full_text,
                                metadata={
                                    "heading": f"{current_heading_number} {current_heading_text}",
                                    "type": current_type,
                                    "section_number": current_heading_number,
                                },
                            )
                        )

                # Reset for New Section
                current_section_lines = []
                current_heading_number = found_num
                current_heading_text = found_text
                found_count += 1

                # Classify New Section
                lower_full = f"{found_num} {found_text}".lower()

                if any(kw in lower_full for kw in exclude_keywords):
                    current_type = "excluded"
                elif any(kw in lower_full for kw in tech_keywords):
                    current_type = "technical"
                elif any(kw in lower_full for kw in func_keywords):
                    current_type = "functional"
                else:
                    current_type = get_inherited_type(found_num)

                current_hierarchy[found_num] = current_type
                print(
                    f"[DEBUG] Section: {current_heading_number} - {current_heading_text[:30]}... [{current_type}]"
                )
            else:
                current_section_lines.append(line)

        # Final section
        if current_section_lines:
            sections.append(
                Document(
                    text="\n".join(current_section_lines),
                    metadata={
                        "heading": f"{current_heading_number} {current_heading_text}",
                        "type": current_type,
                        "section_number": current_heading_number,
                    },
                )
            )

        print(f"[DEBUG] Segmentation finished. Found {found_count} headers, {len(sections)} chunks.")

        if not sections and len(text) > 500:
            print("Warning: Strict parsing failed. Using Consolidated Content block.")
            sections.append(
                Document(
                    text=text,
                    metadata={
                        "heading": "Consolidated Requirements",
                        "type": "technical",
                        "section_number": "Main",
                    },
                )
            )

        return sections

    def process_prebid_excel(self, excel_path: str) -> List[Dict]:
        """Extract question-answer pairs from Excel file with high robustness."""
        try:
            print(f"--- Starting Excel Process: {excel_path} ---")
            xl = pd.ExcelFile(excel_path)
            print(f"Sheets found: {xl.sheet_names}")

            df = None
            for sheet_name in xl.sheet_names:
                temp_df = pd.read_excel(excel_path, sheet_name=sheet_name)
                if not temp_df.empty:
                    df = temp_df
                    print(f"Using sheet: {sheet_name}")
                    break

            if df is None or df.empty:
                print("Error: All sheets in the Excel file appear to be empty.")
                return []

            # Robust header detection
            header_keywords = ["question", "query", "requirement", "clarification", "description"]

            cols_joined = "".join([str(c).lower() for c in df.columns])
            if not any(kw in cols_joined for kw in ["question", "query", "requirement"]):
                print("Current headers look suspicious. Searching for a better header row...")
                df_raw = pd.read_excel(excel_path, header=None)
                for i, row in df_raw.iterrows():
                    row_vals = [str(v).lower() for v in row.values if pd.notna(v)]
                    row_text = " ".join(row_vals)

                    matches = 0
                    test_keywords = [
                        "question",
                        "query",
                        "requirement",
                        "clarification",
                        "answer",
                        "response",
                        "sl no",
                        "reference",
                    ]
                    for kw in test_keywords:
                        if kw in row_text:
                            matches += 1

                    if matches >= 2:
                        print(f"Found validated header at row {i} (matches: {matches}): {row_vals}")
                        df = pd.read_excel(excel_path, skiprows=i)
                        break
                    elif "question" in row_text and (
                        "answer" in row_text or "response" in row_text
                    ):
                        print(f"Found Q&A header at row {i}: {row_vals}")
                        df = pd.read_excel(excel_path, skiprows=i)
                        break

            # Normalize column names
            df.columns = [str(c).strip().lower() for c in df.columns]
            print(f"Final normalized columns: {list(df.columns)}")

            # Expanded keyword matching
            question_cols = [
                "question",
                "query",
                "pre-bid question",
                "requirement",
                "clarification needed",
                "queries",
            ]
            answer_cols = [
                "answer",
                "response",
                "clarification",
                "proposed response",
                "reply",
                "remarks",
                "bank response",
            ]

            # Find question column
            q_col = None
            for col in df.columns:
                if any(q_name in col for q_name in question_cols):
                    q_col = col
                    print(f"Mapped Question Column -> {q_col}")
                    break

            # Find answer column
            a_col = None
            for col in df.columns:
                if col == q_col:
                    continue
                if any(a_name in col for a_name in answer_cols):
                    a_col = col
                    print(f"Mapped Answer Column -> {a_col}")
                    break

            # Find Reference Column
            ref_col = None
            ref_keywords = ["section", "clause", "reference", "page", "rfp ref", "ref no"]
            exclude_ref = ["sl", "s.no", "serial", "id", "user", "date"]

            for col in df.columns:
                if col in [q_col, a_col]:
                    continue
                col_lower = col.lower()
                if any(k in col_lower for k in ref_keywords) and not any(
                    k in col_lower for k in exclude_ref
                ):
                    ref_col = col
                    print(f"Mapped Reference Column -> {ref_col}")
                    break

            # Fallback: Scrape the column with the longest average string length
            if not q_col:
                print("Keyword mapping failed for questions. Guessing by content length...")
                max_len = 0
                for col in df.columns:
                    avg_len = df[col].astype(str).map(len).mean()
                    if avg_len > max_len:
                        max_len = avg_len
                        q_col = col
                print(f"Guessed Question Column -> {q_col}")

            if not q_col:
                print("Still no question column found.")
                return []

            results = []
            for _, row in df.iterrows():
                q_val = row.get(q_col)
                a_val = row.get(a_col) if a_col else ""
                r_val = row.get(ref_col) if ref_col else ""

                question = str(q_val).strip() if pd.notna(q_val) else ""
                answer = str(a_val).strip() if pd.notna(a_val) else ""
                reference = str(r_val).strip() if pd.notna(r_val) else ""

                if len(question) > 5 and question.lower() not in [
                    "nan",
                    "none",
                    "question",
                    "query",
                    "requirement",
                ]:
                    results.append(
                        {
                            "Question": question,
                            "Answer": answer if answer.lower() not in ["nan", "none"] else "",
                            "Reference": reference
                            if reference.lower() not in ["nan", "none"]
                            else "General",
                        }
                    )

            print(f"Successfully extracted {len(results)} valid Q&A pairs.")
            return results

        except Exception as e:
            import traceback

            print(f"CRITICAL ERROR in Excel Processing: {str(e)}")
            traceback.print_exc()
            return []

    def chunk_new_rfp(
        self, text: str, chunk_size: int = 512, chunk_overlap: int = 100
    ) -> List[Document]:
        """Chunk new RFP into smaller pieces for analysis."""
        # First segment by sections
        sections = self.segment_rfp(text)

        # Filter for functional/technical sections only
        relevant_sections = [
            s for s in sections if s.metadata.get("type") in ["functional", "technical"]
        ]

        if not relevant_sections:
            print("Warning: No functional/technical sections found. Using all sections.")
            relevant_sections = sections

        # Sub-chunk into smaller pieces
        splitter = SentenceSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)

        final_chunks = []
        for section in relevant_sections:
            nodes = splitter.get_nodes_from_documents([section])

            for node in nodes:
                chunk_metadata = section.metadata.copy()
                chunk_metadata["chunk_type"] = "new_rfp_analysis"

                final_chunks.append(Document(text=node.text, metadata=chunk_metadata))

        return final_chunks

    def generate_prebid_questions(self, llm, chunks_with_context: List[Dict]) -> List[Dict]:
        """STRICT PATTERN ANALOGY ENGINE for generating pre-bid questions."""

        prompt_template = """SYSTEM ROLE: SENIOR OFSAA & FCCM TECHNICAL ARCHITECT

PRIMARY OBJECTIVE:
Generate pre-bid clarification questions for a NEW RFP section by strictly matching its technical requirements against HISTORICAL PRE-BID PATTERNS.
Prefer correctness and failure over speculation.

────────────────────────────────────────
EXECUTION MODE
────────────────────────────────────────
Fail-closed. If any rule below is violated, output "NONE" and stop.

────────────────────────────────────────
SECTION ELIGIBILITY
────────────────────────────────────────
Proceed ONLY if the section is functional or technical.
All sub-sections inherit the parent section classification.
If the section is commercial, legal, bid-related, or informational → output "NONE".

────────────────────────────────────────
MANDATORY DOMAIN FILTER (STRICT)
────────────────────────────────────────
ALLOWED DOMAINS ONLY:
- OFSAA Analytical Applications
- FCCM
- AML Scenario Configuration (Logic, Typologies, Thresholds)
- KYC (Risk Rating, CDD, EDD)
- Customer Screening
- Transaction Filtering
- Enterprise Case Management (Workflows, Alerts, Dispositioning)

BLOCKED DOMAINS (HARD STOP):
- FlexCube (any mention)
- AML Guidelines or Regulatory Summaries
- Data Migration, ETL, Data Integration
- Bid / Submission Instructions
- Commercials, Pricing, SLAs, Timelines

────────────────────────────────────────
HISTORICAL PATTERN LIBRARY (AUTHORITATIVE)
────────────────────────────────────────
Use ONLY the following historical context.
A valid match requires alignment on at least TWO:
1. Same OFSAA / FCCM module
2. Same technical dimension (configuration, thresholds, workflow, performance)
3. Same system behavior (batch, real-time, rules-based, model-driven)

{history}

────────────────────────────────────────
NEW RFP TEXT (ANALYSIS TARGET)
────────────────────────────────────────
SECTION {section_number}:
{new_chunk}

────────────────────────────────────────
ANTI-HALLUCINATION RULES
────────────────────────────────────────
- Do NOT infer missing requirements
- Do NOT generalize best practices
- Every question must be anchored to:
  (a) explicit NEW RFP text
  (b) a specific historical question

If not → output "NONE".

────────────────────────────────────────
QUESTION RULES
────────────────────────────────────────
- One question per genuine technical ambiguity
- Max TWO questions per section
- Must NOT be answerable by Yes/No
- No documentation, timelines, confirmations
- Architect-level implementation focus only

────────────────────────────────────────
OUTPUT FORMAT
────────────────────────────────────────
{section_number} | <Question text>

Multiple questions separated by: |||
If none valid: output exactly "NONE"
"""

        qa_prompt = PromptTemplate(prompt_template)

        unique_questions = []
        seen_questions_normalized = set()

        # HARD DOMAIN FILTERS
        allowed_domain_keywords = [
            "ofsaa",
            "fccm",
            "aml",
            "kyc",
            "screening",
            "filtering",
            "ecm",
            "scenario",
            "typology",
            "threshold",
            "case management",
            "workflow",
            "alert",
            "risk rating",
            "cdd",
            "edd",
            "investigation",
        ]

        blocked_keywords = [
            "flexcube",
            "migration",
            "integration",
            "etl",
            "data load",
            "pricing",
            "commercial",
            "bid",
            "submission",
            "timeline",
            "eligibility",
            "guideline",
            "sla",
            "contract",
        ]

        for item in chunks_with_context:
            chunk_text = item["chunk_text"]
            section_heading = item["section_heading"]
            section_number = item.get("section_number", "Unknown")
            section_type = item.get("section_type", "technical")

            if section_type not in ["technical", "functional"]:
                continue

            if any(bk in section_heading.lower() for bk in blocked_keywords):
                continue

            if any(bk in chunk_text.lower() for bk in blocked_keywords):
                continue

            if not any(adk in chunk_text.lower() for adk in allowed_domain_keywords):
                continue

            # Build historical pattern block
            history_text = ""
            if item.get("similar_historical_data"):
                for i, hist in enumerate(item["similar_historical_data"], 1):
                    meta = hist.get("metadata", {})
                    q = meta.get("original_question")
                    ctx = meta.get("context")

                    if q and ctx:
                        history_text += (
                            f"\n[PATTERN {i}]\n"
                            f"ORIGINAL RFP CONTEXT: {ctx[:300]}...\n"
                            f"HISTORICAL QUESTION: {q}\n"
                        )

            if not history_text:
                history_text = "No valid historical pattern found. Output NONE unless a direct match exists."

            try:
                formatted_prompt = qa_prompt.format(
                    new_chunk=chunk_text, history=history_text, section_number=section_number
                )

                response = llm.complete(formatted_prompt)
                response_text = response.text.strip()

                if not response_text or response_text.upper() == "NONE":
                    continue

                for seg in response_text.split("|||"):
                    seg = seg.strip()
                    if "|" not in seg:
                        continue

                    _, q_text = seg.split("|", 1)
                    q_text = q_text.strip()
                    q_lower = q_text.lower()

                    # FINAL OUTPUT GUARDRAILS
                    if len(q_text) < 20:
                        continue
                    if "?" not in q_text:
                        continue
                    if any(bk in q_lower for bk in blocked_keywords):
                        continue
                    if not any(adk in q_lower for adk in allowed_domain_keywords):
                        continue

                    q_norm = re.sub(r"[^a-z0-9]", "", q_lower)
                    if q_norm in seen_questions_normalized:
                        continue

                    seen_questions_normalized.add(q_norm)
                    unique_questions.append(
                        {
                            "reference": section_heading
                            if section_heading and len(section_heading) > 3
                            else f"Section {section_number}",
                            "section": section_heading,
                            "question": q_text,
                            "section_number": section_number,
                        }
                    )

            except Exception as e:
                print(f"LLM execution error: {e}")
                continue

        return unique_questions

    def classify_document_type(self, text: str) -> Dict[str, Any]:
        """Step 3: Classify if document is Upgrade or New Implementation"""
        text_lower = text.lower()

        upgrade_count = sum(1 for keyword in self.upgrade_keywords if keyword in text_lower)
        new_count = sum(1 for keyword in self.new_keywords if keyword in text_lower)

        total_matches = upgrade_count + new_count
        if total_matches == 0:
            return {
                "type": "unknown",
                "confidence": 0.0,
                "upgrade_score": 0,
                "new_score": 0,
                "evidence": [],
            }

        upgrade_confidence = upgrade_count / total_matches
        new_confidence = new_count / total_matches

        if upgrade_count > new_count:
            doc_type = "upgrade"
            confidence = upgrade_confidence
        elif new_count > upgrade_count:
            doc_type = "new_implementation"
            confidence = new_confidence
        else:
            doc_type = "unknown"
            confidence = 0.5

        # Extract evidence
        evidence = []
        sentences = re.split(r"[.!?]", text)
        for sentence in sentences[:100]:
            sentence_lower = sentence.lower()
            if doc_type == "upgrade":
                for keyword in self.upgrade_keywords:
                    if keyword in sentence_lower:
                        evidence.append(sentence.strip())
                        break
            elif doc_type == "new_implementation":
                for keyword in self.new_keywords:
                    if keyword in sentence_lower:
                        evidence.append(sentence.strip())
                        break

            if len(evidence) >= 5:
                break

        return {
            "type": doc_type,
            "confidence": round(confidence, 2),
            "upgrade_score": upgrade_count,
            "new_score": new_count,
            "evidence": evidence[:5],
        }

    def extract_existing_modules(self, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Step 4: Extract Existing Modules (for upgrade documents)"""
        all_text = " ".join([seg.get("content", "") for seg in segments]).lower()

        found_modules = {}

        for module_name, module_data in self.modules.items():
            keywords = module_data["keywords"]
            signature_keywords = self.signature_map.get(module_name, [])

            signature_matches = [kw for kw in signature_keywords if kw in all_text]
            keyword_matches = [kw for kw in keywords if kw in all_text]

            if signature_matches or len(keyword_matches) >= 2:
                version_pattern = r"version\s+(\d+\.?\d*\.?\d*)"
                versions = re.findall(version_pattern, all_text)

                custom_keywords = ["customization", "custom", "tailored", "modified", "configured"]
                customizations = [kw for kw in custom_keywords if kw in all_text]

                gap_keywords = ["gap", "limitation", "missing", "not available", "unavailable"]
                gaps = [kw for kw in gap_keywords if kw in all_text]

                found_modules[module_name] = {
                    "detected": True,
                    "confidence": "high" if signature_matches else "medium",
                    "signature_matches": signature_matches,
                    "keyword_matches": keyword_matches[:10],
                    "versions": list(set(versions))[:3],
                    "has_customizations": len(customizations) > 0,
                    "has_gaps": len(gaps) > 0,
                    "description": module_data["description"],
                }

        return {"total_modules_found": len(found_modules), "modules": found_modules}

    def analyze_requirements(self, segments: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Step 5: Analyze Requirements (for new implementation documents)"""
        all_text = " ".join([seg.get("content", "") for seg in segments]).lower()

        # Identify key use cases
        use_case_keywords = {
            "customer_onboarding": ["onboarding", "customer registration", "account opening"],
            "transaction_monitoring": ["transaction monitoring", "suspicious activity", "alert"],
            "screening": ["screening", "sanctions", "watchlist", "pep"],
            "case_management": ["case management", "investigation", "workflow"],
            "reporting": ["reporting", "dashboard", "analytics", "kpi"],
            "data_quality": ["data quality", "cleansing", "deduplication"],
        }

        identified_use_cases = {}
        for use_case, keywords in use_case_keywords.items():
            matches = [kw for kw in keywords if kw in all_text]
            if matches:
                identified_use_cases[use_case] = {"detected": True, "keywords_found": matches}

        # Determine scope
        scope_indicators = {
            "enterprise": ["enterprise-wide", "organization-wide", "all branches", "centralized"],
            "departmental": ["department", "division", "unit-specific"],
            "pilot": ["pilot", "proof of concept", "poc", "trial"],
        }

        scope = "standard"
        for scope_type, indicators in scope_indicators.items():
            if any(ind in all_text for ind in indicators):
                scope = scope_type
                break

        # Assess compliance needs
        compliance_keywords = {
            "regulatory": ["regulatory", "compliance", "regulation"],
            "aml_cft": ["aml", "cft", "anti-money laundering", "counter financing terrorism"],
            "kyc": ["kyc", "know your customer", "cdd", "edd"],
            "gdpr": ["gdpr", "data protection", "privacy"],
            "local_regulations": ["central bank", "local regulation", "national requirement"],
        }

        compliance_needs = {}
        for compliance_type, keywords in compliance_keywords.items():
            matches = [kw for kw in keywords if kw in all_text]
            if matches:
                compliance_needs[compliance_type] = matches

        # Define integrations
        integration_keywords = {
            "core_banking": ["core banking", "cbs", "banking system"],
            "external_data": ["external data", "third party data", "data provider"],
            "existing_systems": ["existing system", "legacy system", "current system"],
            "reporting_tools": ["reporting tool", "bi tool", "analytics platform"],
        }

        integrations = {}
        for integration_type, keywords in integration_keywords.items():
            matches = [kw for kw in keywords if kw in all_text]
            if matches:
                integrations[integration_type] = matches

        return {
            "use_cases": identified_use_cases,
            "scope": scope,
            "compliance_needs": compliance_needs,
            "integrations": integrations,
            "total_use_cases": len(identified_use_cases),
            "total_compliance_areas": len(compliance_needs),
            "total_integrations": len(integrations),
        }

    def allocate_modules(self, segments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Step 6: Module Allocation - Ultra-High Precision requirement mapping"""
        allocation_map = {}

        all_text = " ".join([seg.get("content", "") for seg in segments]).lower()
        headings_text = " ".join([seg.get("heading", "") for seg in segments]).lower()
        combined_text = (headings_text * 3) + " " + all_text

        for module_name, module_data in self.modules.items():
            keywords = module_data["keywords"]
            signature_keywords = self.signature_map.get(module_name, [])

            signature_matches = [kw for kw in signature_keywords if kw in combined_text]
            keyword_matches = [kw for kw in keywords if kw in combined_text]
            keyword_count = len(keyword_matches)

            if signature_matches:
                match_score = min(100, 70 + (keyword_count * 3))
                confidence = "high"
            elif keyword_count >= 5:
                match_score = min(70, 40 + (keyword_count * 2))
                confidence = "medium"
            elif keyword_count >= 2:
                match_score = 20 + (keyword_count * 5)
                confidence = "low"
            else:
                continue

            relevant_requirements = []
            for seg in segments:
                content = seg.get("content", "").lower()
                heading = seg.get("heading", "").lower()

                segment_matches = [kw for kw in keywords if kw in content or kw in heading]
                if segment_matches:
                    relevant_requirements.append(
                        {
                            "heading": seg.get("heading", "N/A"),
                            "snippet": seg.get("content", "")[:200] + "...",
                            "matched_keywords": segment_matches[:5],
                        }
                    )

            if relevant_requirements or signature_matches:
                allocation_map[module_name] = {
                    "allocated": True,
                    "confidence": confidence,
                    "match_score": match_score,
                    "signature_matches": signature_matches,
                    "keyword_matches": keyword_matches[:15],
                    "total_keyword_matches": keyword_count,
                    "relevant_requirements": relevant_requirements[:5],
                    "justification": self._generate_justification(
                        module_name, signature_matches, keyword_matches, relevant_requirements
                    ),
                    "description": module_data["description"],
                }

        allocated_modules = []
        for module_name, data in sorted(
            allocation_map.items(), key=lambda x: x[1]["match_score"], reverse=True
        ):
            allocated_modules.append({"module_name": module_name, **data})

        return allocated_modules

    def _generate_justification(
        self,
        module_name: str,
        signature_matches: List[str],
        keyword_matches: List[str],
        requirements: List[Dict],
    ) -> str:
        """Generate human-readable justification for module allocation"""

        justifications = []

        if signature_matches:
            justifications.append(f"Strong signature detected: {', '.join(signature_matches[:3])}")

        if len(keyword_matches) >= 5:
            justifications.append(f"Multiple relevant keywords found ({len(keyword_matches)} matches)")

        if requirements:
            justifications.append(f"Requirements identified in {len(requirements)} section(s)")

        module_specific = {
            "OFS Analytical Applications Infrastructure": "Required as foundational platform for all OFS applications",
            "OFS Know Your Customer": "Needed for customer onboarding and due diligence processes",
            "OFS Anti Money Laundering": "Essential for transaction monitoring and suspicious activity detection",
            "OFS Customer Screening": "Required for sanctions and PEP screening compliance",
            "Oracle Enterprise Data Quality": "Necessary for data standardization and quality assurance",
            "OFS Financial Crime and Compliance Management Analytics": "Provides management reporting and compliance analytics",
            "OFS Investigation Tool Kit": "Supports advanced investigation and link analysis",
            "OFS Transaction Filtering": "Required for real-time payment screening",
            "OFS Enterprise Case Management": "Centralizes alert and case management workflows",
            "OFS Fraud": "Detects and prevents fraudulent activities",
        }

        if module_name in module_specific:
            justifications.append(module_specific[module_name])

        return ". ".join(justifications) + "."

    def extract_variant_details(
        self, segments: List[Dict[str, Any]], items: List[str]
    ) -> List[str]:
        """Search document segments for information related to specific variant items."""
        extracted = []
        for item in items:
            item_lower = item.lower()
            found_detail = None

            for segment in segments:
                content = segment.get("content", "")
                if item_lower in content.lower():
                    match = re.search(
                        f"([^.!?\\n]*{re.escape(item)}[^.!?\\n]*)", content, re.IGNORECASE
                    )
                    if match:
                        found_detail = match.group(1).strip()
                        break

            if found_detail:
                extracted.append(f"{item}: {found_detail}")
            else:
                keywords = [kw for kw in item_lower.split() if len(kw) > 3]
                best_match = None
                for segment in segments:
                    content = segment.get("content", "")
                    if any(kw in content.lower() for kw in keywords):
                        sentences = re.split(r"[.!?\n]", content)
                        max_hits = 0
                        for s in sentences:
                            if len(s.strip()) < 10:
                                continue
                            hits = sum(1 for kw in keywords if kw in s.lower())
                            if hits > max_hits:
                                max_hits = hits
                                best_match = s.strip()

                if best_match:
                    extracted.append(f"{item}: {best_match}")
                else:
                    extracted.append(
                        f"{item}: Infrastructure and baseline setup as per RFP requirements."
                    )

        return extracted

    def generate_scope_summary(
        self, segments: List[Dict[str, Any]], doc_type: str
    ) -> Dict[str, Any]:
        """Step 7: Scope Summary Generation"""
        template_key = "INSTALLATION" if doc_type == "new_implementation" else "UPGRADE"

        bank_name = self._extract_bank_name(segments)
        variant_items = self.VARIANT_CONTENT.get(template_key, [])
        detailed_variants = self.extract_variant_details(segments, variant_items)

        template = self.TEMPLATES.get(template_key, {})
        content = template.get("content", "").format(
            bank_name=bank_name, deployment_model="on-premise/cloud"
        )

        variant_section = "\n\nVariant-Specific Scope Items:\n" + "\n".join(
            [f"• {v}" for v in detailed_variants]
        )
        full_content = content + variant_section

        return {
            "title": template.get("title", "Project Scope"),
            "content": full_content,
            "bank_name": bank_name,
            "doc_type": template_key,
            "variants": detailed_variants,
        }

    def _extract_bank_name(self, segments: List[Dict[str, Any]]) -> str:
        """Extract bank name from segments"""
        for segment in segments[:5]:
            content = segment.get("content", "")

            match = re.search(r"to\s+([A-Z][A-Za-z\s]+Bank)", content)
            if match:
                return match.group(1).strip()

            match = re.search(r"([A-Z][A-Za-z\s]+Bank)\s+(?:RFP|Proposal|Project)", content)
            if match:
                return match.group(1).strip()

            match = re.search(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)*\s+Bank)", content)
            if match:
                return match.group(1).strip()

        return "the Bank"

    # ==========================================
    # PHASE 4: EXECUTIVE SUMMARY GENERATION
    # ==========================================

    def load_jmr_profile(self, docx_path: str = None) -> Dict[str, Any]:
        """Load JMR company profile from JMR_Credentials_Partnership_Experience.docx file"""
        from pathlib import Path
        from docx import Document

        # Default path to JMR credentials document in workspace root
        if docx_path is None:
            workspace_root = Path(__file__).parent.parent.parent.parent
            docx_path = workspace_root / "JMR_Credentials_Partnership_Experience.docx"

        try:
            return self._parse_jmr_credentials_docx(str(docx_path))
        except Exception as e:
            print(f"[WARNING] Could not load JMR profile from DOCX: {e}")
            return self._get_default_jmr_profile()

    def _parse_jmr_credentials_docx(self, docx_path: str) -> Dict[str, Any]:
        """Parse JMR credentials from DOCX file and extract structured profile"""
        from docx import Document

        doc = Document(docx_path)
        profile = {
            "company": {},
            "partnerships": {"oracle": {}},
            "credentials": {"implementations": {}},
            "products_expertise": {"ofsaa_modules": {}},
            "differentiators": [],
            "experience": {"client_references": []},
            "team": [],
            "contacts": []
        }

        # Extract text paragraphs
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]

        # Extract all tables
        tables = doc.tables

        # Parse company statistics (Table 1)
        if len(tables) >= 1:
            stats_row = [cell.text.strip() for cell in tables[0].rows[0].cells]
            profile["credentials"]["years_in_operation"] = "18+"
            profile["credentials"]["successful_projects"] = "400+"
            profile["credentials"]["countries_served"] = "75+"
            profile["credentials"]["professionals"] = "600+"
            profile["credentials"]["satisfied_customers"] = "200+"

        # Parse company registration details (Table 2)
        if len(tables) >= 2:
            for row in tables[1].rows:
                cells = [cell.text.strip() for cell in row.cells]
                if len(cells) >= 2:
                    key, value = cells[0], cells[1]
                    if "Registered Name" in key:
                        profile["company"]["name"] = value
                        profile["company"]["short_name"] = "JMR"
                    elif "Date Established" in key:
                        profile["company"]["established"] = value
                    elif "Country of Registration" in key:
                        profile["company"]["country"] = value
                    elif "Head Office" in key:
                        profile["company"]["headquarters"] = value
                    elif "Email" in key:
                        profile["company"]["email"] = value
                    elif "Website" in key:
                        profile["company"]["website"] = value
                    elif "Directors" in key:
                        profile["company"]["directors"] = value

        # Parse Oracle partnership details (Table 3)
        if len(tables) >= 3:
            for row in tables[2].rows:
                cells = [cell.text.strip() for cell in row.cells]
                if len(cells) >= 2:
                    key, value = cells[0], cells[1]
                    if "Partnership Level" in key:
                        profile["partnerships"]["oracle"]["status"] = value
                    elif "Association Since" in key:
                        profile["partnerships"]["oracle"]["since"] = value
                    elif "Product Expertise" in key:
                        profile["partnerships"]["oracle"]["expertise"] = value

        # Parse OFSAA modules (Table 4)
        if len(tables) >= 4:
            for row in tables[3].rows[1:]:  # Skip header row
                cells = [cell.text.strip() for cell in row.cells]
                if len(cells) >= 3:
                    module_num, module_name, scope = cells[0], cells[1], cells[2]
                    # Extract module abbreviation
                    module_abbr = ""
                    if "AAI" in module_name:
                        module_abbr = "AAI"
                    elif "AML" in module_name:
                        module_abbr = "AML"
                    elif "KYC" in module_name:
                        module_abbr = "KYC"
                    elif "ECM" in module_name:
                        module_abbr = "ECM"
                    elif "TF" in module_name or "Transaction Filtering" in module_name:
                        module_abbr = "TF"
                    elif "CS" in module_name or "Customer Screening" in module_name:
                        module_abbr = "CS"
                    elif "EDQ" in module_name:
                        module_abbr = "EDQ"
                    elif "Analytics" in module_name:
                        module_abbr = "Analytics"
                    elif "Investigation" in module_name:
                        module_abbr = "Investigation Hub"
                    elif "TBAML" in module_name:
                        module_abbr = "TBAML"
                    elif "Regulatory Reporting" in module_name or "SAR" in module_name:
                        module_abbr = "CTR"

                    if module_abbr:
                        profile["products_expertise"]["ofsaa_modules"][module_abbr] = {
                            "full_name": module_name,
                            "scope": scope
                        }

        # Parse experience stats (Table 5)
        if len(tables) >= 5:
            profile["credentials"]["fccm_projects"] = "75+"
            profile["credentials"]["african_mea_banks"] = "20+"
            profile["credentials"]["ofsaa_experience_years"] = "10+"
            profile["credentials"]["implementations"]["ofsaa_specific"] = "75+"
            profile["credentials"]["implementations"]["total"] = "150+"
            profile["credentials"]["experience_years"] = "18+"

        # Parse client references (Table 6)
        if len(tables) >= 6:
            for row in tables[5].rows[1:]:  # Skip header row
                cells = [cell.text.strip() for cell in row.cells]
                if len(cells) >= 3:
                    client, status, scope = cells[0], cells[1], cells[2]
                    if client and "Client" not in client:  # Skip header
                        profile["experience"]["client_references"].append({
                            "client": client,
                            "status": status,
                            "scope": scope
                        })

        # Parse team members (Tables 7-10)
        team_tables = [6, 7, 8, 9]  # 0-indexed
        team_roles = ["Engagement Advisor", "Project Delivery Lead", "Project Manager", "Lead Architect"]
        for idx, table_idx in enumerate(team_tables):
            if len(tables) > table_idx:
                role = team_roles[idx] if idx < len(team_roles) else "Team Member"
                for row in tables[table_idx].rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    if cells and len(cells) >= 1:
                        text = " | ".join(cells)
                        if "years" in text.lower() or "experience" in text.lower():
                            profile["team"].append({
                                "role": role,
                                "details": text
                            })
                            break

        # Parse contacts (Table 11)
        if len(tables) >= 11:
            for row in tables[10].rows:
                cells = [cell.text.strip() for cell in row.cells]
                contact_text = " | ".join([c for c in cells if c])
                if "@" in contact_text:  # Has email
                    profile["contacts"].append(contact_text)

        # Add differentiators from text
        profile["differentiators"] = [
            "Oracle Financial Services Platinum Partner",
            "75+ FCCM projects delivered globally",
            "Dedicated Oracle Centre of Excellence for Risk & Compliance",
            "Team includes ex-Oracle employees with product-level expertise",
            "CAMS-certified AML professionals on the team",
            "ISO 27001 and ISO 9001:2015 certified",
            "Strategic AS-IS consulting before technology implementation"
        ]

        # Add mission/vision
        profile["company"]["mission"] = "To be the most Trusted & Respected Global Technology Solution & Services Provider — delivering excellence across Core Banking, Risk & Compliance, and Digital Transformation for financial institutions worldwide."

        # Add certifications
        profile["credentials"]["certifications"] = [
            "ISO 27001 — Information Security Management System",
            "ISO 9001:2015 — Quality Management System",
            "Oracle Partner Network — Platinum Partner",
            "ACAMS-Certified AML Professionals (CAMS)"
        ]

        return profile

    def _get_default_jmr_profile(self) -> Dict[str, Any]:
        """Return default JMR profile if DOCX file is unavailable"""
        return {
            "company": {
                "name": "JMR Infotech Middle East FZC",
                "short_name": "JMR",
                "headquarters": "P.O Box 120894, SAIFZ, Sharjah, UAE",
                "established": "16th January 2007",
                "country": "United Arab Emirates (UAE)"
            },
            "partnerships": {
                "oracle": {
                    "status": "Oracle Financial Services Platinum Partner",
                    "since": "One of the earliest Platinum Partners (2000s)",
                    "expertise": "OFSAA FCCM, Oracle FLEXCUBE, Oracle Banking Digital Experience"
                }
            },
            "credentials": {
                "experience_years": "18+",
                "fccm_projects": "75+",
                "implementations": {"total": "150+", "ofsaa_specific": "75+"},
                "certifications": [
                    "ISO 27001",
                    "ISO 9001:2015",
                    "CAMS Certified"
                ]
            },
            "products_expertise": {
                "ofsaa_modules": {
                    "AML": {"full_name": "OFS Anti Money Laundering Premium Edition"},
                    "KYC": {"full_name": "OFS Know Your Customer"},
                    "ECM": {"full_name": "OFS Enterprise Case Management"},
                    "CS": {"full_name": "OFS Customer Screening"},
                    "TF": {"full_name": "OFS Transaction Filtering"},
                    "Analytics": {"full_name": "OFS FCCM Analytics"}
                }
            },
            "differentiators": [
                "Oracle Financial Services Platinum Partner",
                "75+ FCCM projects delivered",
                "Dedicated Oracle Centre of Excellence",
                "Ex-Oracle employees on team"
            ]
        }

    def extract_bank_details_with_llm(self, llm, text: str) -> Dict[str, Any]:
        """Extract bank details from RFP text using LLM"""
        extraction_prompt = PromptTemplate(
            """You are an expert at extracting information from RFP (Request for Proposal) documents.

Analyze the following RFP text and extract the bank/organization details.

RFP TEXT:
{rfp_text}

Extract and return the following information in JSON format:
{{
    "bank_name": "Full name of the bank/organization",
    "bank_short_name": "Short name or abbreviation if mentioned",
    "bank_type": "Type of bank (Commercial Bank, Investment Bank, Central Bank, Development Bank, Islamic Bank, etc.)",
    "bank_location": "Headquarters location (city, country)",
    "bank_description": "Brief description of the bank (e.g., 'one of the leading investment banks in the region')",
    "bank_vision": "Bank's vision or mission if mentioned",
    "project_scope": "What the bank is looking for (e.g., 'implementation of Anti Money Laundering System')",
    "project_objectives": "Specific objectives or goals mentioned",
    "required_modules": ["List of OFSAA/compliance modules mentioned"],
    "deployment_preference": "On-premise, Cloud, or Hybrid if mentioned",
    "timeline_mentioned": "Any timeline or deadline mentioned",
    "regulatory_context": "Any regulatory requirements or compliance standards mentioned"
}}

If any field is not found in the text, use "Not specified" as the value.
Return ONLY the JSON object, no additional text."""
        )

        try:
            # Use first 8000 characters to stay within token limits
            truncated_text = text[:8000]
            response = llm.complete(extraction_prompt.format(rfp_text=truncated_text))
            response_text = str(response).strip()

            # Clean up response - extract JSON if wrapped in markdown
            if "```json" in response_text:
                response_text = response_text.split("```json")[1].split("```")[0].strip()
            elif "```" in response_text:
                response_text = response_text.split("```")[1].split("```")[0].strip()

            import json
            return json.loads(response_text)
        except Exception as e:
            print(f"[ERROR] LLM extraction failed: {e}")
            return self._extract_bank_details_regex(text)

    def _extract_bank_details_regex(self, text: str) -> Dict[str, Any]:
        """Fallback: Extract bank details using regex patterns"""
        details = {
            "bank_name": "the Bank",
            "bank_short_name": "",
            "bank_type": "Financial Institution",
            "bank_location": "Not specified",
            "bank_description": "a leading financial institution",
            "bank_vision": "to be a leader in the financial services industry",
            "project_scope": "implementation of compliance solutions",
            "project_objectives": "meet regulatory requirements and enhance compliance capabilities",
            "required_modules": [],
            "deployment_preference": "Not specified",
            "timeline_mentioned": "Not specified",
            "regulatory_context": "Not specified"
        }

        # Extract bank name
        bank_patterns = [
            r"([A-Z][A-Za-z\s]+(?:Bank|BANK))",
            r"to\s+([A-Z][A-Za-z\s]+)\s+for",
            r"RFP\s+(?:from|for)\s+([A-Z][A-Za-z\s]+)"
        ]
        for pattern in bank_patterns:
            match = re.search(pattern, text)
            if match:
                details["bank_name"] = match.group(1).strip()
                break

        # Extract location
        location_patterns = [
            r"headquartered?\s+in\s+([A-Za-z\s,]+)",
            r"based\s+in\s+([A-Za-z\s,]+)",
            r"located\s+in\s+([A-Za-z\s,]+)"
        ]
        for pattern in location_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                details["bank_location"] = match.group(1).strip()[:50]
                break

        # Extract bank type
        type_keywords = {
            "investment bank": "Investment Bank",
            "commercial bank": "Commercial Bank",
            "central bank": "Central Bank",
            "development bank": "Development Bank",
            "islamic bank": "Islamic Bank",
            "retail bank": "Retail Bank"
        }
        text_lower = text.lower()
        for keyword, bank_type in type_keywords.items():
            if keyword in text_lower:
                details["bank_type"] = bank_type
                break

        # Extract required modules
        module_keywords = {
            "aml": "AML",
            "anti money laundering": "AML",
            "kyc": "KYC",
            "know your customer": "KYC",
            "ecm": "ECM",
            "enterprise case management": "ECM",
            "customer screening": "CS",
            "transaction filtering": "TF",
            "ctr": "CTR",
            "fraud": "Fraud Detection"
        }
        for keyword, module in module_keywords.items():
            if keyword in text_lower and module not in details["required_modules"]:
                details["required_modules"].append(module)

        return details

    def generate_executive_summary(
        self, llm, text: str, bank_details: Dict[str, Any], allocated_modules: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Generate a single unified executive summary using hybrid approach (template + LLM)"""
        jmr_profile = self.load_jmr_profile()
        company = jmr_profile.get("company", {})
        partnerships = jmr_profile.get("partnerships", {})
        credentials = jmr_profile.get("credentials", {})
        differentiators = jmr_profile.get("differentiators", [])
        products = jmr_profile.get("products_expertise", {})
        experience = jmr_profile.get("experience", {})

        # Build module details for proposed solution
        proposed_modules = []
        module_names_list = []
        for module in allocated_modules:
            module_name = module.get("module", "")
            if module_name in products.get("ofsaa_modules", {}):
                module_info = products["ofsaa_modules"][module_name]
                proposed_modules.append({
                    "name": module_name,
                    "full_name": module_info.get("full_name", module_name),
                    "description": module_info.get("description", ""),
                })
                module_names_list.append(f"{module_info.get('full_name', module_name)} ({module_name})")

        modules_text = ", ".join(module_names_list) if module_names_list else "Oracle OFSAA Compliance Suite"
        implementations = credentials.get("implementations", {})
        oracle_status = partnerships.get("oracle", {}).get("status", "Oracle Financial Services Platinum Partner")

        # Build client references text - limit to 5 most relevant
        client_refs = experience.get("client_references", [])
        relevant_refs = [ref for ref in client_refs if ref.get("status") == "Completed"][:5]
        client_refs_text = "; ".join([
            f"{ref.get('client', 'Client')} ({ref.get('scope', 'Compliance')})"
            for ref in relevant_refs
        ]) if relevant_refs else "Multiple African and Middle East banks"

        # Build differentiators text
        diff_text = "; ".join(differentiators[:5]) if differentiators else "Oracle Platinum Partner with extensive FCCM experience"

        # Build certifications text
        certs = credentials.get("certifications", [])
        certs_text = ", ".join(certs[:3]) if certs else "ISO 27001, ISO 9001:2015"

        # Generate unified executive summary using LLM
        summary_prompt = PromptTemplate(
            """You are a senior proposal writer for JMR Infotech, a leading Oracle implementation partner. 
Write a professional Executive Summary for a proposal document.

CLIENT CONTEXT:
- Client Bank: {bank_name}
- Bank Type: {bank_type}
- Bank Location: {bank_location}
- Bank Description: {bank_description}
- Project Scope: {project_scope}
- Project Objectives: {project_objectives}
- Required Modules: {required_modules}

JMR INFOTECH DETAILS:
- Company Name: {company_name} ({company_short})
- Headquarters: {company_hq}
- Established: {established}
- Country: {country}
- Oracle Partnership: {oracle_status}
- Experience: {experience_years} years in financial services technology
- OFSAA/FCCM Projects: {fccm_projects} successful implementations globally
- Certifications: {certifications}

KEY DIFFERENTIATORS:
{differentiators}

SELECT CLIENT REFERENCES (Similar Projects):
{client_references}

PROPOSED SOLUTION:
- Modules: {modules_text}

Write a cohesive Executive Summary (4-6 paragraphs) that includes:
1. Opening gratitude and acknowledgment of the opportunity
2. Understanding of the bank's needs and compliance vision
3. JMR's proposed Oracle OFSAA solution with the specific modules
4. Why JMR is the right partner (experience, Oracle partnership, certifications, track record)
5. Reference to similar successful implementations in Africa/Middle East
6. Key value proposition and commitment to the bank's success

STYLE GUIDELINES:
- Professional and formal tone
- Confident but not arrogant
- Specific to this bank and project
- Around 500-600 words total
- Do NOT use section headers or bullet points - write flowing paragraphs
- Do NOT include "Executive Summary" as a title in the text

Return ONLY the executive summary text, nothing else."""
        )

        try:
            response = llm.complete(summary_prompt.format(
                bank_name=bank_details.get("bank_name", "the Bank"),
                bank_type=bank_details.get("bank_type", "financial institution"),
                bank_location=bank_details.get("bank_location", "the region"),
                bank_description=bank_details.get("bank_description", "a leading financial institution"),
                project_scope=bank_details.get("project_scope", "implementation of compliance solutions"),
                project_objectives=bank_details.get("project_objectives", "meet regulatory requirements"),
                required_modules=", ".join(bank_details.get("required_modules", ["AML", "KYC"])),
                company_name=company.get("name", "JMR Infotech Middle East FZC"),
                company_short=company.get("short_name", "JMR"),
                company_hq=company.get("headquarters", "Sharjah, UAE"),
                established=company.get("established", "2007"),
                country=company.get("country", "UAE"),
                oracle_status=oracle_status,
                experience_years=credentials.get("experience_years", "18+"),
                fccm_projects=credentials.get("fccm_projects", "75+"),
                certifications=certs_text,
                differentiators=diff_text,
                client_references=client_refs_text,
                modules_text=modules_text
            ))
            executive_summary_text = str(response).strip()
        except Exception as e:
            print(f"[WARNING] LLM generation failed, using template: {e}")
            executive_summary_text = self._generate_fallback_executive_summary(
                bank_details, company, credentials, partnerships, modules_text, client_refs_text
            )

        return {
            "title": "Executive Summary",
            "bank_name": bank_details.get("bank_name", "the Bank"),
            "content": executive_summary_text,
            "metadata": {
                "generated_at": str(pd.Timestamp.now()),
                "modules_proposed": [m["name"] for m in proposed_modules],
                "jmr_profile_source": "JMR_Credentials_Partnership_Experience.docx",
                "client_references_count": len(relevant_refs)
            }
        }

    def _generate_fallback_executive_summary(
        self, bank_details: Dict, company: Dict, credentials: Dict, partnerships: Dict, modules_text: str, client_refs_text: str = ""
    ) -> str:
        """Generate fallback executive summary using template when LLM fails"""
        implementations = credentials.get("implementations", {})
        oracle_status = partnerships.get("oracle", {}).get("status", "Oracle Financial Services Platinum Partner")
        fccm_projects = credentials.get("fccm_projects", "75+")
        certs = credentials.get("certifications", ["ISO 27001", "ISO 9001:2015"])
        certs_text = ", ".join(certs[:2]) if isinstance(certs, list) else certs

        return f"""The entire {company.get('name', 'JMR Infotech Middle East FZC')} team ({company.get('short_name', 'JMR')}) would like to express our sincere gratitude to {bank_details.get('bank_name', 'the Bank')} – {bank_details.get('bank_description', 'a leading financial institution')}, for providing us the opportunity to submit this proposal for {bank_details.get('project_scope', 'implementation of compliance solutions')}. {bank_details.get('bank_name', 'The Bank')} is a {bank_details.get('bank_type', 'financial institution')} headquartered in {bank_details.get('bank_location', 'the region')}, and we recognize the bank's commitment to adopting state-of-the-art technology solutions to meet regulatory requirements and accelerate its growth vision.

Based on our analysis of the RFP, we understand that {bank_details.get('bank_name', 'the Bank')} is seeking to implement a comprehensive compliance solution to {bank_details.get('project_objectives', 'enhance compliance capabilities and meet regulatory requirements')}. The increasing regulatory scrutiny and the need for robust risk management frameworks make this initiative critical for the bank's continued success and regulatory standing.

{company.get('short_name', 'JMR')} is pleased to propose a comprehensive Oracle Financial Services Analytical Applications (OFSAA) solution tailored to meet {bank_details.get('bank_name', 'the Bank')}'s compliance requirements. Our proposed solution includes {modules_text}, which together provide an integrated, enterprise-wide compliance framework. Oracle OFSAA delivers best-of-breed coverage across all analytical and regulatory requirements, ensuring complete transparency in computational processes and providing greater insight to both internal and external stakeholders.

{company.get('name', 'JMR Infotech Middle East FZC')}, headquartered in {company.get('headquarters', 'Sharjah, UAE')}, brings {credentials.get('experience_years', '18+')} years of experience in implementing financial services technology solutions. With {fccm_projects} successful OFSAA FCCM implementations globally and certified with {certs_text}, we have established ourselves as a trusted partner in the African and Middle Eastern markets. Our recent successful engagements include {client_refs_text if client_refs_text else 'multiple African and Middle East banks'}, demonstrating our deep expertise in delivering compliance solutions for regional financial institutions.

As an {oracle_status}, we have direct access to Oracle's product teams and maintain a dedicated Oracle Centre of Excellence staffed by senior practitioners — including ex-Oracle employees — who bring product-level expertise directly to client engagements. This ensures that {bank_details.get('bank_name', 'the Bank')} receives the latest product updates, best practices, and technical support throughout the engagement.

We are confident that our proposed solution, combined with our proven track record in the region and deep domain expertise, will enable {bank_details.get('bank_name', 'the Bank')} to achieve its compliance objectives efficiently and effectively. We look forward to the opportunity to partner with {bank_details.get('bank_name', 'the Bank')} on this important initiative and contribute to the bank's continued success."""
