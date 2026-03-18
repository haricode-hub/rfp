"""Export routes - Export questions, modules, and scope summaries"""

import traceback
from io import BytesIO
from typing import Any, Dict, List

import docx
import pandas as pd
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl.styles import Alignment, Font, PatternFill
from pydantic import BaseModel
from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

router = APIRouter()


class ExportQuestionsRequest(BaseModel):
    """Request model for exporting questions"""

    questions: List[Dict[str, Any]]


class ModuleExportRequest(BaseModel):
    """Request model for exporting modules"""

    modules: List[Dict[str, Any]]
    filename: str = "allocated_modules.xlsx"


class ScopeExportRequest(BaseModel):
    """Request model for exporting scope summary"""

    title: str
    content: str
    format: str = "docx"  # "docx" or "pdf"


@router.post("/questions")
async def export_questions(data: ExportQuestionsRequest):
    """Export generated questions to Excel format"""
    try:
        questions = data.questions
        if not questions:
            raise HTTPException(status_code=400, detail="No questions provided")

        # Create DataFrame
        df = pd.DataFrame(questions)

        # Prepare final dataframe with requested columns
        final_df = pd.DataFrame()

        # 1. Sl. No
        final_df["Sl. No"] = range(1, len(df) + 1)

        # 2. RFP Page No (Empty for now as we don't track it)
        final_df["RFP Page No"] = ""

        # 3. RFP Description
        if "reference" in df.columns:
            final_df["RFP Description"] = df["reference"]
        elif "section" in df.columns:
            final_df["RFP Description"] = df["section"]
        else:
            final_df["RFP Description"] = "General"

        # 4. Question
        if "question" in df.columns:
            final_df["Question"] = df["question"]
        else:
            final_df["Question"] = ""

        # 5. Customer Response (Empty)
        final_df["Customer Response"] = ""

        # Create Excel file in memory
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            final_df.to_excel(writer, index=False, sheet_name="Pre-Bid Questions")

            # Formatting (Auto-width)
            worksheet = writer.sheets["Pre-Bid Questions"]
            for column_cells in worksheet.columns:
                length = max(len(str(cell.value)) for cell in column_cells)
                worksheet.column_dimensions[column_cells[0].column_letter].width = min(
                    length + 2, 80
                )

        output.seek(0)

        headers = {"Content-Disposition": 'attachment; filename="prebid_questions.xlsx"'}

        return StreamingResponse(
            output,
            headers=headers,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error exporting questions: {str(e)}")


@router.post("/modules")
async def export_modules(data: ModuleExportRequest):
    """Export allocated modules to Excel format"""
    try:
        modules = data.modules
        if not modules:
            raise HTTPException(status_code=400, detail="No modules provided")

        # Create DataFrame with only module name and justification
        export_data = []
        for idx, module in enumerate(modules, 1):
            export_data.append(
                {
                    "Sl. No": idx,
                    "Module Name": module.get("module_name", ""),
                    "Justification": module.get("justification", ""),
                }
            )

        df = pd.DataFrame(export_data)

        # Create Excel file in memory with formatting
        output = BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Module Allocation")

            # Get the worksheet
            worksheet = writer.sheets["Module Allocation"]

            # Auto-adjust column widths
            for column_cells in worksheet.columns:
                length = max(len(str(cell.value or "")) for cell in column_cells)
                worksheet.column_dimensions[column_cells[0].column_letter].width = min(
                    length + 2, 100
                )

            # Style header row
            header_fill = PatternFill(
                start_color="4472C4", end_color="4472C4", fill_type="solid"
            )
            header_font = Font(bold=True, color="FFFFFF")

            for cell in worksheet[1]:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = Alignment(horizontal="center", vertical="center")

            # Apply text wrapping to justification column
            for row in worksheet.iter_rows(min_row=2):
                row[2].alignment = Alignment(
                    wrap_text=True, vertical="top"
                )  # Justification column

        output.seek(0)

        headers = {"Content-Disposition": f'attachment; filename="{data.filename}"'}

        return StreamingResponse(
            output,
            headers=headers,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error exporting modules: {str(e)}")


@router.post("/scope")
async def export_scope(data: ScopeExportRequest):
    """Export generated scope summary to DOCX or PDF format"""
    try:
        if data.format.lower() == "docx":
            # Generate DOCX
            doc = docx.Document()

            # Add Title
            title_p = doc.add_heading(data.title, 0)
            title_p.alignment = 1  # Center

            # Add Content
            lines = data.content.split("\n")
            for line in lines:
                if "___" in line:
                    doc.add_page_break()
                    continue

                if line.startswith("•"):
                    doc.add_paragraph(line, style="List Bullet")
                elif line.isupper() and len(line) > 5:
                    doc.add_heading(line, level=1)
                else:
                    doc.add_paragraph(line)

            output = BytesIO()
            doc.save(output)
            output.seek(0)

            filename = "Project_Scope_Summary.docx"
            media_type = (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )

        elif data.format.lower() == "pdf":
            # Generate PDF using ReportLab
            output = BytesIO()
            c = canvas.Canvas(output, pagesize=letter)
            width, height = letter

            # Title
            c.setFont("Helvetica-Bold", 16)
            c.drawCentredString(width / 2, height - 50, data.title)

            # Content
            c.setFont("Helvetica", 11)
            text_object = c.beginText(50, height - 80)
            text_object.setLeading(14)

            lines = data.content.split("\n")
            for line in lines:
                # Wrap text if too long
                wrapped_lines = simpleSplit(line, "Helvetica", 11, width - 100)
                for wl in wrapped_lines:
                    if text_object.getY() < 50:
                        c.drawText(text_object)
                        c.showPage()
                        text_object = c.beginText(50, height - 50)
                        text_object.setFont("Helvetica", 11)
                        text_object.setLeading(14)
                    text_object.textLine(wl)

            c.drawText(text_object)
            c.save()
            output.seek(0)

            filename = "Project_Scope_Summary.pdf"
            media_type = "application/pdf"
        else:
            raise HTTPException(
                status_code=400, detail="Invalid format. Supported formats: docx, pdf"
            )

        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}

        return StreamingResponse(output, headers=headers, media_type=media_type)

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error exporting scope: {str(e)}")


# ==========================================
# EXECUTIVE SUMMARY EXPORTS
# ==========================================

class ExecutiveSummaryExportRequest(BaseModel):
    """Request model for exporting executive summary"""

    bank_name: str
    content: str  # Single unified executive summary text
    metadata: Dict[str, Any] = {}
    format: str = "docx"  # "docx" or "pdf"


@router.post("/executive-summary")
async def export_executive_summary(data: ExecutiveSummaryExportRequest):
    """Export generated executive summary to DOCX or PDF format"""
    try:
        if data.format.lower() == "docx":
            doc = docx.Document()

            # Title
            title = doc.add_heading("Executive Summary", 0)
            title.alignment = 1  # Center

            # Add subtitle with bank name
            subtitle = doc.add_paragraph()
            subtitle.alignment = 1
            run = subtitle.add_run(f"Proposal for {data.bank_name}")
            run.font.size = docx.shared.Pt(14)
            run.font.italic = True

            # Add generation date
            if data.metadata.get("generated_at"):
                date_para = doc.add_paragraph()
                date_para.alignment = 1
                date_run = date_para.add_run(f"Generated: {data.metadata.get('generated_at', '')}")
                date_run.font.size = docx.shared.Pt(10)

            doc.add_paragraph()  # Spacing

            # Add executive summary content as paragraphs
            paragraphs = data.content.split("\n\n")
            for para_text in paragraphs:
                para_text = para_text.strip()
                if para_text:
                    para = doc.add_paragraph()
                    para.paragraph_format.space_after = docx.shared.Pt(12)
                    para.paragraph_format.line_spacing = 1.15
                    # Add text with proper formatting
                    para.add_run(para_text)

            output = BytesIO()
            doc.save(output)
            output.seek(0)

            filename = f"Executive_Summary_{data.bank_name.replace(' ', '_')}.docx"
            media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

        elif data.format.lower() == "pdf":
            output = BytesIO()
            c = canvas.Canvas(output, pagesize=letter)
            width, height = letter

            # Title
            c.setFont("Helvetica-Bold", 20)
            c.drawCentredString(width / 2, height - 80, "Executive Summary")

            c.setFont("Helvetica-Oblique", 12)
            c.drawCentredString(width / 2, height - 105, f"Proposal for {data.bank_name}")

            if data.metadata.get("generated_at"):
                c.setFont("Helvetica", 9)
                c.drawCentredString(width / 2, height - 125, f"Generated: {data.metadata.get('generated_at', '')}")

            # Content
            y_position = height - 170
            c.setFont("Helvetica", 11)

            paragraphs = data.content.split("\n\n")
            for para_text in paragraphs:
                para_text = para_text.strip()
                if not para_text:
                    continue

                # Wrap text
                wrapped_lines = simpleSplit(para_text, "Helvetica", 11, width - 100)
                for line in wrapped_lines:
                    if y_position < 50:
                        c.showPage()
                        y_position = height - 50
                        c.setFont("Helvetica", 11)

                    c.drawString(50, y_position, line)
                    y_position -= 16

                y_position -= 10  # Extra space between paragraphs

            c.save()
            output.seek(0)

            filename = f"Executive_Summary_{data.bank_name.replace(' ', '_')}.pdf"
            media_type = "application/pdf"
        else:
            raise HTTPException(status_code=400, detail="Invalid format. Supported: docx, pdf")

        headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
        return StreamingResponse(output, headers=headers, media_type=media_type)

    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error exporting executive summary: {str(e)}")


def _add_formatted_text(para, text: str):
    """Helper to add text with markdown-like bold formatting to a paragraph"""
    import re
    # Split by **bold** pattern
    parts = re.split(r'(\*\*[^*]+\*\*)', text)
    for part in parts:
        if part.startswith("**") and part.endswith("**"):
            run = para.add_run(part.strip("*"))
            run.bold = True
        else:
            para.add_run(part)
