import logging
from collections.abc import Iterator

import requests

from app.services.links import find_links, is_public_link, remove_links
from app.services.llm import stream_answer
from app.services.search import list_sources, search_knowledge
from app.services.web_search import WebPage, read_links, search_web

logger = logging.getLogger(__name__)

SEARCH = "SEARCH:"  # the model starts its reply with this to ask for a web search
PRIVATE_LINK = "I can only read public web pages, so I did not open that link."
UNREADABLE_LINK = (
    "I could not read that page. It may need a login or block automated readers. "
    "You can paste the text here instead."
)


def open_links(links: list[str], question: str) -> list[WebPage]:
    try:
        return read_links(links, question)
    except requests.RequestException as error:
        logger.warning("Reading links failed: %s", error)
        return []


def answer_question(history: list[tuple[str, str]], question: str) -> Iterator[str]:
    """Yields the answer piece by piece, then its sources.

    First we try the user's links and our own knowledge. If the model says that
    is not enough, we search the web and ask again.
    """
    earlier = [content for role, content in history if role == "user"]
    previous = earlier[-1] if earlier else ""
    text_only = remove_links(question)

    links = find_links(question)
    if links and not all(is_public_link(link) for link in links):
        yield PRIVATE_LINK
        return
    if links:
        pages = open_links(links, text_only)
        if not pages:
            yield UNREADABLE_LINK
            return
    else:
        # A follow-up question may still be about the link sent just before it
        links = [link for link in find_links(previous) if is_public_link(link)]
        pages = open_links(links, text_only) if links else []

    sections = list(pages)
    if text_only:
        results = search_knowledge(text_only, remove_links(previous))
        sections += [section for section, score in results]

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