"""Test chuẩn bị tệp trước khi nạp (services/convert.py): tệp Office, CSV thành Markdown."""

import io

import pytest
from docx import Document as WordDocument
from openpyxl import Workbook

from app.services import convert, file_search
from tests.conftest import add_store

DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def make_docx() -> bytes:
    doc = WordDocument()
    doc.add_heading("Chính sách đổi trả", level=1)
    doc.add_paragraph("Áp dụng từ 01/12/2026.")
    doc.add_paragraph("Có hóa đơn", style="List Bullet")
    table = doc.add_table(rows=2, cols=2)
    table.rows[0].cells[0].text, table.rows[0].cells[1].text = "Trường hợp", "Phí"
    table.rows[1].cells[0].text, table.rows[1].cells[1].text = "Đã kích hoạt", "20%"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Điện thoại"
    ws.append(["Mã", "Tên", "Màn hình", "Giá"])
    ws.append(["DT01", "Novaphone X15 Pro", 6.7, 22_990_000])
    ws["D2"].number_format = "#,##0"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_docx_keeps_order_headings_and_table_rows():
    data, mime = convert.prepare(make_docx(), "chinh-sach.DOCX")
    text = data.decode()
    assert mime == "text/markdown"
    assert "## Chính sách đổi trả" in text
    assert "- Có hóa đơn" in text
    assert "- Trường hợp: Đã kích hoạt; Phí: 20%" in text
    assert text.index("Áp dụng") < text.index("Trường hợp: Đã kích hoạt")


def test_xlsx_rows_carry_column_names_and_vietnamese_numbers():
    text = convert.prepare(make_xlsx(), "bang-gia.xlsx")[0].decode()
    assert "## Điện thoại" in text
    assert "- Mã: DT01; Tên: Novaphone X15 Pro; Màn hình: 6,7; Giá: 22.990.000" in text


def test_csv_with_bom_and_semicolons():
    raw = "﻿Mã;Giá\nPK01;790000\n".encode()
    assert convert.prepare(raw, "phu-kien.csv")[0].decode() == "- Mã: PK01; Giá: 790000"


def test_direct_types_unchanged():
    assert convert.prepare(b"%PDF-1.4", "a.pdf") == (b"%PDF-1.4", "application/pdf")
    assert convert.prepare(b"{}", "a.json") == (b"{}", "text/plain")
    assert convert.prepare(b"# a", "a.md")[1] == "text/markdown"


def test_broken_or_empty_files_give_clear_error():
    with pytest.raises(convert.ConvertError, match="tệp hỏng"):
        convert.prepare(b"khong phai docx", "a.docx")
    with pytest.raises(convert.ConvertError, match="không có chữ"):
        convert.prepare(b"\n\n", "a.csv")


async def test_upload_rejects_unsupported_format_before_saving(client):
    await add_store("fileSearchStores/x")
    resp = await client.post("/api/documents", files={"file": ("a.pptx", b"x", "application/x")})
    assert resp.status_code == 400
    assert "Word (.docx)" in resp.json()["detail"]
    assert (await client.get("/api/documents")).json() == []


async def test_upload_sends_markdown_but_keeps_original_name(monkeypatch):
    """Lỗi cũ: tệp Word, Excel, CSV gửi đúng kiểu Office/CSV thì Google từ chối (400), tài liệu
    báo "Lỗi". Nay gửi Markdown, tên hiển thị vẫn là tên tệp gốc để Gemini trích đúng nguồn."""
    sent = {}

    class FakeOp:
        done = True
        error = None

        class response:  # noqa: N801
            document_name = "fileSearchStores/x/documents/d1"

    class FakeStores:
        async def upload_to_file_search_store(self, file, file_search_store_name, config):
            sent.update(config, body=file.read())
            return FakeOp

    class FakeClient:
        class aio:  # noqa: N801
            file_search_stores = FakeStores()

    monkeypatch.setattr(file_search, "_client", lambda: FakeClient)
    name = await file_search.upload(make_xlsx(), "bang-gia.xlsx", None, "fileSearchStores/x")
    assert name == "fileSearchStores/x/documents/d1"
    assert sent["display_name"] == "bang-gia.xlsx"
    assert sent["mime_type"] == "text/markdown"
    assert "Novaphone X15 Pro" in sent["body"].decode()
    assert DOCX not in str(sent)
