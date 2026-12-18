import csv
import io
from pathlib import Path

import fitz
from docx import Document as DocxDocument

SUPPORTED_EXTENSIONS = {".pdf", ".csv", ".docx", ".txt", ".md"}


def extract_text_from_bytes(raw: bytes, suffix: str) -> tuple[str, int | None]:
    suffix = suffix.lower()

    if suffix == ".pdf":
        with fitz.open(stream=raw, filetype="pdf") as pdf:
            text = "\n\n".join(page.get_text("text") for page in pdf)
            return text.strip(), len(pdf)

    if suffix == ".docx":
        doc = DocxDocument(io.BytesIO(raw))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(parts).strip(), None

    if suffix == ".csv":
        text_stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
        rows = list(csv.reader(text_stream))
        return "\n".join(
            " | ".join(cell.strip() for cell in row) for row in rows
        ), None

    if suffix in {".txt", ".md"}:
        return raw.decode("utf-8-sig").strip(), None

    raise ValueError(f"Unsupported file type: {suffix}")


def extract_text(path: Path) -> tuple[str, int | None]:
    return extract_text_from_bytes(path.read_bytes(), path.suffix)
