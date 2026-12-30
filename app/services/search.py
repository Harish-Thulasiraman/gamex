import re
import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models import KnowledgeChunk
from app.services.embeddings import embed_questions

MAX_CHUNKS = 4
MIN_SCORE = 0.65  # below this, a section is treated as unrelated
SOURCES_TITLE = "\n\nSources:\n"


def search_knowledge(
    question: str, previous: str = ""
) -> list[tuple[KnowledgeChunk, float]]:
    """Returns the closest sections with their scores, best first.

    A follow-up like "and the recommended ones?" means little on its own, so we
    also search with the previous question in front of it.
    """
    questions = [question]
    if previous:
        questions.append(f"{previous} {question}")

    best: dict[int, tuple[KnowledgeChunk, float]] = {}
    vectors = embed_questions(questions)
    with SessionLocal() as db:
        for vector in vectors:
            distance = KnowledgeChunk.embedding.cosine_distance(vector)
            rows = db.execute(
                select(KnowledgeChunk, distance).order_by(distance).limit(MAX_CHUNKS)
            )
            for chunk, d in rows:
                score = 1 - d
                if score >= MIN_SCORE and score > best.get(chunk.id, (None, 0))[1]:
                    best[chunk.id] = (chunk, score)
    ranked = sorted(best.values(), key=lambda item: item[1], reverse=True)
    return ranked[:MAX_CHUNKS]


def list_sources(answer: str, sections: list[KnowledgeChunk]) -> str:
    """Builds the source list from the [1] style numbers used in the answer."""
    groups = re.findall(r"\[([\d, ]+)\]", answer)
    used = {int(number) for number in re.findall(r"\d+", " ".join(groups))}
    lines = [
        f"[{number}] {s.game}: {s.heading} (checked {s.checked})\n{s.source}"
        for number, s in enumerate(sections, start=1)
        if number in used
    ]
    return SOURCES_TITLE + "\n".join(lines) if lines else ""


def remove_sources(answer: str) -> str:
    """Old source numbers would confuse the model in the next question."""
    return re.sub(r" ?\[[\d, ]+\]", "", answer.split(SOURCES_TITLE)[0])


if __name__ == "__main__":
    results = search_knowledge(" ".join(sys.argv[1:]))
    for chunk, score in results:
        print(f"{score:.2f}  {chunk.game}: {chunk.heading}")
    if not results:
        print("Nothing relevant found.")