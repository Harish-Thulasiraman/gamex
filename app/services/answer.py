import logging
from collections.abc import Iterator

import requests

from app.services.llm import stream_answer
from app.services.search import list_sources, search_knowledge
from app.services.web_search import search_web

logger = logging.getLogger(__name__)

SEARCH = "SEARCH:"  # the model starts its reply with this to ask for a web search


def answer_question(history: list[tuple[str, str]], question: str) -> Iterator[str]:
    """Yields the answer piece by piece, then its sources.

    First we try our own knowledge. If the model says that is not enough,
    we search the web and ask again.
    """
    earlier = [content for role, content in history if role == "user"]
    previous = earlier[-1] if earlier else ""
    sections = [section for section, score in search_knowledge(question, previous)]

    answer = ""
    held_back = ""  # not shown until we know it is not a search request
    for text in stream_answer(history, question, sections, can_search=True):
        if answer:
            answer += text
            yield text
            continue
        held_back += text
        if SEARCH.startswith(held_back.lstrip()[: len(SEARCH)]):
            yield ""
        else:
            answer = held_back
            yield answer

    if not answer:
        query = held_back.strip().removeprefix(SEARCH).strip()[:300] or question
        try:
            sections = sections + search_web(query)
        except requests.RequestException as error:
            logger.warning("Web search failed: %s", error)
        for text in stream_answer(history, question, sections, can_search=False):
            answer += text
            yield text

    yield list_sources(answer, sections)