import re
from app.core.config import settings
def chunk_text(text: str) -> list[dict]:
    text = re.sub(r"\r\n?", "\n", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        return []
    size, overlap = settings.chunk_size, settings.chunk_overlap
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk settings must satisfy size > overlap >= 0.")
    chunks, start, index = [], 0, 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            boundary = max(text.rfind("\n", start, end), text.rfind(" ", start, end))
            if boundary > start + int(size * 0.65):
                end = boundary
        content = text[start:end].strip()
        if content:
            chunks.append({"chunk_index": index, "content": content, "metadata": {"start_char": start, "end_char": end}, "token_count": None})
            index += 1
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks
