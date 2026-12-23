"""Document text extraction for .docx, .pdf, .txt, .md files.

Uploads are validated by extension AND magic bytes before parsing, so a
renamed/forge file fails fast with a 400 instead of corrupting the KB.
"""

from __future__ import annotations

from io import BytesIO
from typing import Tuple

from docx import Document as DocxDocument


def parse_docx(file_bytes: bytes) -> str:
    """Extract plain text from a .docx file (paragraphs + table cells)."""
    doc = DocxDocument(BytesIO(file_bytes))
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                paragraphs.append(" | ".join(cells))
    return "\n".join(paragraphs)


def parse_pdf(file_bytes: bytes) -> str:
    """Extract plain text from a .pdf file using pypdf."""
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(file_bytes))
    texts: list[str] = []
    for page in reader.pages:
        text = page.extract_text()
        if text:
            texts.append(text.strip())
    return "\n".join(texts)


def parse_txt(file_bytes: bytes) -> str:
    """Decode text file with UTF-8 then GBK fallback."""
    try:
        return file_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return file_bytes.decode("gbk", errors="replace")


class ParserRegistry:
    def __init__(self):
        self._formats = {}

    def register(self, extension, magic_validator, parser_fn):
        self._formats[extension.lower().lstrip('.')] = (magic_validator, parser_fn)

    def get(self, filename):
        return self._formats.get(filename.lower().rsplit('.', 1)[-1]) if '.' in filename else None


parsers = ParserRegistry()
parsers.register('.pdf', lambda data: data.startswith(b'%PDF-'), parse_pdf)
parsers.register('.docx', lambda data: data.startswith(b'PK\x03\x04'), parse_docx)
for extension in ('.txt', '.md'):
    parsers.register(extension, lambda data: b'\x00' not in data[:4096], parse_txt)


def validate_magic_bytes(filename: str, file_bytes: bytes) -> None:
    entry = parsers.get(filename)
    if entry and not entry[0](file_bytes):
        if entry[1] is parse_txt:
            raise ValueError('文件包含二进制内容，无法作为文本解析')
        raise ValueError(f"文件内容与 .{filename.lower().rsplit('.', 1)[-1]} 格式不符(文件可能已损坏或被改名)")


def parse_file(filename: str, file_bytes: bytes) -> Tuple[str, str]:
    entry = parsers.get(filename)
    if not entry:
        raise ValueError(f'不支持的文件类型: {filename}，仅支持 .docx, .pdf, .txt, .md')
    validate_magic_bytes(filename, file_bytes)
    return filename, entry[1](file_bytes)
