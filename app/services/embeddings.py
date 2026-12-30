from google import genai
from google.genai import types

from app.config import GEMINI_API_KEY

EMBEDDING_MODEL = "gemini-embedding-2"
EMBEDDING_SIZE = 768  # must match Vector(768) in models.py

client = genai.Client(
    api_key=GEMINI_API_KEY,
    http_options=types.HttpOptions(
        timeout=15_000,  # milliseconds
        retry_options=types.HttpRetryOptions(attempts=4),
    ),
)


def embed(texts: list[str]) -> list[list[float]]:
    """Returns one embedding for each text, in the same order."""
    result = client.models.embed_content(
        model=EMBEDDING_MODEL,
        contents=[types.Content(parts=[types.Part(text=text)]) for text in texts],
        config=types.EmbedContentConfig(output_dimensionality=EMBEDDING_SIZE),
    )
    vectors = [item.values for item in result.embeddings]
    if len(vectors) != len(texts):
        raise RuntimeError(f"Sent {len(texts)} texts, got {len(vectors)} embeddings")
    return vectors


def document_text(title: str, content: str) -> str:
    """The format Google recommends for text that will be searched."""
    return f"title: {title} | text: {content}"


def embed_questions(questions: list[str]) -> list[list[float]]:
    return embed([f"task: question answering | query: {q}" for q in questions])