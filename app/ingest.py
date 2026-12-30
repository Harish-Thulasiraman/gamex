"""Loads the files in knowledge/ into the database.

Run it again after changing any file:  python -m app.ingest
"""

import re
from datetime import date
from pathlib import Path

from sqlalchemy import delete

from app.database import SessionLocal
from app.models import KnowledgeChunk
from app.services.embeddings import document_text, embed

KNOWLEDGE_DIR = Path(__file__).parent.parent / "knowledge"
REQUIRED = {"game", "platforms", "topic", "source", "checked"}
BATCH_SIZE = 20


def read_file(path: Path) -> list[KnowledgeChunk]:
    """Turns one file into chunks: one for each # heading."""
    parts = path.read_text(encoding="utf-8-sig").split("---\n", 2)
    if len(parts) != 3 or parts[0].strip():
        raise ValueError(f"{path.name}: the details between --- lines are missing")

    info = {}
    for line in parts[1].strip().splitlines():
        key, _, value = line.partition(":")
        info[key.strip()] = value.strip()
    missing = [key for key in sorted(REQUIRED) if not info.get(key)]
    if missing:
        raise ValueError(f"{path.name}: missing {', '.join(missing)}")

    chunks = []
    for section in re.split(r"^# ", parts[2], flags=re.MULTILINE)[1:]:
        heading, _, content = section.partition("\n")
        if not content.strip():
            raise ValueError(f"{path.name}: nothing under '{heading.strip()}'")
        chunks.append(
            KnowledgeChunk(
                game=info["game"],
                platforms=info["platforms"],
                topic=info["topic"],
                source=info["source"],
                checked=date.fromisoformat(info["checked"]),
                heading=heading.strip(),
                content=content.strip(),
            )
        )
    if not chunks:
        raise ValueError(f"{path.name}: no # headings found")
    return chunks


def main() -> None:
    files = sorted(KNOWLEDGE_DIR.glob("*.md"))
    chunks = [chunk for path in files for chunk in read_file(path)]
    if not chunks:
        raise SystemExit("No .md files in knowledge/, so nothing was changed.")

    for start in range(0, len(chunks), BATCH_SIZE):
        batch = chunks[start : start + BATCH_SIZE]
        texts = [document_text(f"{c.game}: {c.heading}", c.content) for c in batch]
        for chunk, vector in zip(batch, embed(texts), strict=True):
            chunk.embedding = vector

    # One transaction: if anything fails, the old rows stay as they were
    with SessionLocal() as db:
        db.execute(delete(KnowledgeChunk))
        db.add_all(chunks)
        db.commit()
    print(f"Saved {len(chunks)} chunks from {len(files)} files.")


if __name__ == "__main__":
    main()