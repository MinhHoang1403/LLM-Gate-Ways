"""Chuẩn bị tệp trước khi nạp: chọn kiểu tệp Google nhận, đổi tệp Office sang chữ.

Vì sao cần: đường nạp giữ được tên tệp (`upload_to_file_search_store`) chỉ nhận một số kiểu.
Gọi thật với google-genai 3.10 (17/12/2026): nhận application/pdf, text/plain, text/markdown,
text/html; từ chối text/csv, application/json, Word (.docx), Excel (.xlsx), .doc, .xls với lỗi
400 "MIME type must be in a valid type/subtype format". Đường hai bước `files.upload` +
`import_file` nhận Word, Excel nhưng mất tên tệp, nên thẻ nguồn trong câu trả lời hiện mã vô nghĩa.

Cách làm: Word, Excel, CSV đổi sang Markdown (giữ tên tệp gốc); JSON gửi như chữ thường.
Bảng (trong Word, Excel, CSV) ghi mỗi dòng kèm tên cột ("Giá: 22.990.000; Màu: Đen"), để khi
Google cắt tài liệu thành đoạn, đoạn nào cũng tự đủ nghĩa dù xa dòng tiêu đề.
Thư viện: python-docx (https://python-docx.readthedocs.io), openpyxl (https://openpyxl.readthedocs.io).
"""

import csv
import io
from collections.abc import Iterable, Sequence

from docx import Document as WordDocument
from docx.table import Table as WordTable
from docx.text.paragraph import Paragraph as WordParagraph
from openpyxl import load_workbook

# Đuôi tệp → kiểu gửi Google (tệp gửi nguyên vẹn)
DIRECT = {
    ".pdf": "application/pdf",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".markdown": "text/markdown",
    ".html": "text/html",
    ".htm": "text/html",
    ".json": "text/plain",
}
# Đuôi tệp phải chuyển sang Markdown trước khi gửi
CONVERTED = {".docx", ".xlsx", ".csv"}
SUPPORTED_HINT = "PDF, Word (.docx), Excel (.xlsx), CSV, Markdown, TXT, HTML, JSON"


class ConvertError(Exception):
    """Tệp hỏng hoặc không đọc được; thông báo hiện cho người dùng."""


def extension(filename: str) -> str:
    dot = filename.rfind(".")
    return filename[dot:].lower() if dot >= 0 else ""


def is_supported(filename: str) -> bool:
    ext = extension(filename)
    return ext in DIRECT or ext in CONVERTED


def prepare(content: bytes, filename: str) -> tuple[bytes, str]:
    """Trả (nội dung gửi Google, kiểu tệp). Tệp Office, CSV thành Markdown."""
    ext = extension(filename)
    if ext in DIRECT:
        return content, DIRECT[ext]
    try:
        if ext == ".docx":
            text = docx_to_markdown(content)
        elif ext == ".xlsx":
            text = xlsx_to_markdown(content)
        elif ext == ".csv":
            text = csv_to_markdown(content)
        else:
            raise ConvertError(f"Chưa hỗ trợ định dạng này. Dùng: {SUPPORTED_HINT}.")
    except ConvertError:
        raise
    except Exception as exc:  # thư viện báo đủ loại lỗi khi tệp hỏng
        raise ConvertError(f"Không đọc được tệp {filename}: tệp hỏng hoặc sai định dạng.") from exc
    if not text.strip():
        raise ConvertError(f"Tệp {filename} không có chữ để tìm kiếm.")
    return text.encode("utf-8"), "text/markdown"


def rows_as_lines(header: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    """Mỗi dòng bảng thành một dòng chữ kèm tên cột; bỏ ô trống."""
    lines = []
    for row in rows:
        pairs = [f"{h}: {v}" for h, v in zip(header, row, strict=False) if v]
        if pairs:
            lines.append("- " + "; ".join(pairs))
    return lines


def clean(value: object) -> str:
    return " ".join(str(value).split()) if value is not None else ""


# ----- Word -----


def docx_to_markdown(content: bytes) -> str:
    """Đoạn văn, tiêu đề, gạch đầu dòng, bảng theo đúng thứ tự trong tệp."""
    doc = WordDocument(io.BytesIO(content))
    lines: list[str] = []
    for block in doc.iter_inner_content():
        if isinstance(block, WordParagraph):
            line = paragraph_line(block)
            if line:
                lines.append(line)
        elif isinstance(block, WordTable):
            cells = [[clean(c.text) for c in row.cells] for row in block.rows]
            if cells:
                lines.extend(rows_as_lines(cells[0], cells[1:]) or ["- " + "; ".join(cells[0])])
        lines.append("")
    return "\n".join(lines)


def paragraph_line(paragraph: WordParagraph) -> str:
    text = clean(paragraph.text)
    if not text:
        return ""
    style = (paragraph.style.name if paragraph.style is not None else "").lower()
    if style == "title":
        return f"# {text}"
    if style.startswith("heading"):
        level = int(style.split()[-1]) if style.split()[-1].isdigit() else 1
        return "#" * min(level + 1, 6) + f" {text}"
    if "list" in style:
        return f"- {text}"
    return text


# ----- Excel -----


def xlsx_to_markdown(content: bytes) -> str:
    """Mỗi sheet một mục; dòng đầu là tên cột. Số có định dạng ngăn cách hàng nghìn viết kiểu
    Việt Nam (22.990.000) để khớp cách người dùng hỏi."""
    wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    lines: list[str] = []
    for ws in wb.worksheets:
        rows = [[cell_text(c) for c in row] for row in ws.iter_rows()]
        rows = [r for r in rows if any(r)]
        if not rows:
            continue
        lines += [f"## {ws.title}", ""]
        lines += rows_as_lines(rows[0], rows[1:])
        lines.append("")
    wb.close()
    return "\n".join(lines)


def cell_text(cell) -> str:
    value = getattr(cell, "value", None)
    if isinstance(value, bool) or value is None:
        return clean(value)
    if isinstance(value, int | float) and "#,##0" in (cell.number_format or ""):
        return f"{value:,.0f}".replace(",", ".")
    if isinstance(value, float):
        return f"{value:g}".replace(".", ",")
    return clean(value)


# ----- CSV -----


def csv_to_markdown(content: bytes) -> str:
    text = content.decode("utf-8-sig", errors="replace")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    rows = [[clean(v) for v in row] for row in csv.reader(io.StringIO(text), dialect)]
    rows = [r for r in rows if any(r)]
    if not rows:
        return ""
    return "\n".join(rows_as_lines(rows[0], rows[1:]))
