from pathlib import Path
import docx
import openpyxl
from openpyxl.styles import Font
from langchain_core.tools import tool
import matplotlib.pyplot as plt
from pptx import Presentation
from pptx.util import Inches, Pt
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

OUTPUT_DIR = Path("outputs")
OUTPUT_DIR.mkdir(exist_ok=True)


@tool
def read_document(file_path: str) -> str:
    """Read text or tables from an existing .docx, .pdf, .xlsx, or .txt file so you can inspect or update it."""
    p = Path(file_path)
    if not p.exists():
        return f"File not found: {file_path}"

    ext = p.suffix.lower()
    if ext == ".docx":
        doc = docx.Document(p)
        return "\n".join(para.text for para in doc.paragraphs if para.text.strip())

    if ext == ".pdf":
        import fitz  # pymupdf

        with fitz.open(p) as pdf:
            return "\n".join(page.get_text() for page in pdf)

    if ext == ".xlsx":
        wb = openpyxl.load_workbook(p, data_only=True)
        out_lines = []
        for sheet in wb.sheetnames:
            out_lines.append(f"--- Sheet: {sheet} ---")
            for row in wb[sheet].iter_rows(values_only=True):
                if any(cell is not None for cell in row):
                    out_lines.append(
                        "\t".join("" if cell is None else str(cell) for cell in row)
                    )
        return "\n".join(out_lines)

    return p.read_text(encoding="utf-8", errors="replace")


@tool(return_direct=True)
def create_docx(filename: str, title: str, sections: list[dict]) -> str:
    """Create or update a Word document (.docx), ideal for CVs or reports.

    sections format: [{"heading": "Experience", "bullets": ["Item 1", "Item 2"],
    "text": "Optional paragraph"}]
    """
    if not filename.endswith(".docx"):
        filename += ".docx"
    out = OUTPUT_DIR / Path(filename).name

    doc = docx.Document()
    doc.add_heading(title, level=0)

    for sec in sections:
        if sec.get("heading"):
            doc.add_heading(sec["heading"], level=1)
        if sec.get("text"):
            doc.add_paragraph(sec["text"])
        for b in sec.get("bullets", []):
            doc.add_paragraph(b, style="List Bullet")

    doc.save(out)
    return f"✅ Saved Word document to `{out.resolve()}`"


@tool(return_direct=True)
def create_excel(filename: str, sheets: list[dict]) -> str:
    """Create an Excel workbook (.xlsx) with one or more sheets.

    sheets format: [{"name": "Expenses", "headers": ["Item", "Cost"], "rows":
    [["Coffee", 5], ["Total", "=SUM(B2:B2)"]]}]
    """
    if not filename.endswith(".xlsx"):
        filename += ".xlsx"
    out = OUTPUT_DIR / Path(filename).name

    wb = openpyxl.Workbook()
    wb.remove(wb.active)  # Remove default blank sheet

    for idx, s in enumerate(sheets):
        ws = wb.create_sheet(title=str(s.get("name", f"Sheet{idx + 1}"))[:31])
        headers = s.get("headers", [])
        if headers:
            ws.append(headers)
            for cell in ws[1]:
                cell.font = Font(bold=True)

        for row in s.get("rows", []):
            ws.append(row)

        # Auto-adjust column widths so text isn't cut off
        for col in ws.columns:
            max_len = max(
                (len(str(cell.value)) for cell in col if cell.value is not None),
                default=10,
            )
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

    wb.save(out)
    return f"✅ Saved Excel file to `{out.resolve()}`"


@tool(return_direct=True)
def create_pdf(filename: str, title: str, sections: list[dict]) -> str:
    """Create a clean PDF document (.pdf) from structured sections.

    sections format: [{"heading": "Summary", "text": "Paragraph...", "bullets":
    ["Point 1"]}]
    """
    if not filename.endswith(".pdf"):
        filename += ".pdf"
    out = OUTPUT_DIR / Path(filename).name

    styles = getSampleStyleSheet()
    story = [Paragraph(title, styles["Title"]), Spacer(1, 12)]

    for sec in sections:
        if sec.get("heading"):
            story.append(Paragraph(sec["heading"], styles["Heading2"]))
        if sec.get("text"):
            story.append(Paragraph(sec["text"], styles["BodyText"]))
            story.append(Spacer(1, 8))
        for b in sec.get("bullets", []):
            story.append(Paragraph(f"• {b}", styles["BodyText"]))
        story.append(Spacer(1, 10))

    SimpleDocTemplate(str(out), pagesize=LETTER).build(story)
    return f"✅ Saved PDF to `{out.resolve()}`"


@tool(return_direct=True)
def create_pptx(filename: str, deck_title: str, slides: list[dict]) -> str:
    """Create a PowerPoint presentation (.pptx).

    slides format: [{"title": "Slide Title", "bullets": ["Point 1", "Point 2"]}]
    """
    if not filename.endswith(".pptx"):
        filename += ".pptx"
    out = OUTPUT_DIR / Path(filename).name

    prs = Presentation()
    # Title slide
    title_slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_slide.shapes.title.text = deck_title

    # Content slides
    for s in slides:
        slide = prs.slides.add_slide(prs.slide_layouts[1])
        slide.shapes.title.text = s.get("title", "")
        tf = slide.placeholders[1].text_frame
        tf.clear()
        for i, b in enumerate(s.get("bullets", [])):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.text = b
            p.font.size = Pt(18)

    prs.save(out)
    return f"✅ Saved PowerPoint presentation to `{out.resolve()}`"


@tool(return_direct=True)
def create_chart_or_diagram(
        filename: str,
        chart_type: str,
        title: str,
        labels: list[str],
        values: list[float],
) -> str:
    """Draw a simple chart/image ('bar', 'line', or 'pie') and save as PNG."""
    if not filename.endswith(".png"):
        filename += ".png"
    out = OUTPUT_DIR / Path(filename).name

    fig, ax = plt.subplots(figsize=(7, 4))
    if chart_type == "pie":
        ax.pie(values, labels=labels, autopct="%1.1f%%")
    elif chart_type == "line":
        ax.plot(labels, values, marker="o")
    else:
        ax.bar(labels, values)

    ax.set_title(title)
    plt.tight_layout()
    plt.savefig(out, dpi=150)
    plt.close(fig)
    return f"✅ Saved image to `{out.resolve()}`"


OFFICE_TOOLS = [
    read_document,
    create_docx,
    create_excel,
    create_pdf,
    create_pptx,
    create_chart_or_diagram,
]
