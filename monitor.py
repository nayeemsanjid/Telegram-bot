"""Best-effort STAR Cineplex page reader.

The live site may render its catalogue with JavaScript. This reader uses the
HTML/JSON-LD available to requests plus optional CSS selectors. If the site
does not expose movie cards in its initial HTML, configure the selectors or
add a browser/API integration after inspecting the live site.
"""
import hashlib
import json
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from config import (
    WEBSITE_URL, NOW_SHOWING_URL, REQUEST_TIMEOUT, USER_AGENT,
    MOVIE_CARD_SELECTOR, TITLE_SELECTOR,
)


def _text(node):
    return node.get_text(" ", strip=True) if node else ""


def _json_ld_movies(soup):
    found = []

    def walk(value):
        if isinstance(value, list):
            for entry in value:
                walk(entry)
        elif isinstance(value, dict):
            kind = value.get("@type", [])
            kinds = kind if isinstance(kind, list) else [kind]
            if any(str(k).lower() in {"movie", "screeningevent"} for k in kinds):
                found.append(value)
            for key, child in value.items():
                if key in {"@graph", "itemListElement", "mainEntity", "about", "subjectOf"}:
                    walk(child)

    for script in soup.select('script[type="application/ld+json"]'):
        try:
            walk(json.loads(script.string or script.get_text()))
        except (json.JSONDecodeError, TypeError):
            continue
    return found


def _normalize(item, base_url):
    title = str(item.get("name") or item.get("title") or "").strip()
    if not title:
        return None
    link = item.get("url") or item.get("@id") or ""
    if isinstance(link, dict):
        link = link.get("url", "")
    link = urljoin(base_url, str(link)) if link else base_url

    release = item.get("datePublished") or item.get("releaseDate") or ""
    availability = ""
    offers = item.get("offers")
    if isinstance(offers, dict):
        availability = str(offers.get("availability") or offers.get("availabilityStarts") or "")
    elif isinstance(offers, list):
        availability = ", ".join(str(x.get("availability", "")) for x in offers if isinstance(x, dict))

    showtimes = []
    events = item.get("event", [])
    if isinstance(events, dict):
        events = [events]
    for event in events if isinstance(events, list) else []:
        if isinstance(event, dict) and event.get("startDate"):
            showtimes.append(str(event["startDate"]))
    if item.get("startDate"):
        showtimes.append(str(item["startDate"]))

    return {
        "title": title,
        "url": link,
        "release": str(release),
        "booking": availability,
        "showtimes": sorted(set(showtimes)),
    }


def _get_movies_from_page(page_url):
    response = requests.get(
        page_url,
        headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"},
        timeout=REQUEST_TIMEOUT,
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")

    movies = []
    for raw in _json_ld_movies(soup):
        normalized = _normalize(raw, page_url)
        if normalized:
            movies.append(normalized)

    # These selectors are optional and must match the live site's actual HTML.
    if MOVIE_CARD_SELECTOR:
        for card in soup.select(MOVIE_CARD_SELECTOR):
            title_node = card.select_one(TITLE_SELECTOR) if TITLE_SELECTOR else card
            title = _text(title_node)
            if not title:
                continue
            anchor = card.select_one("a[href]") or card.find_parent("a", href=True)
            link = urljoin(page_url, anchor["href"]) if anchor else page_url
            movies.append({
                "title": title,
                "url": link,
                "release": "",
                "booking": "",
                "showtimes": [],
            })

    unique = {}
    for movie in movies:
        key = (movie["url"], movie["title"].casefold())
        unique[key] = movie

    result = list(unique.values())
    for movie in result:
        raw_key = f'{movie["url"]}|{movie["title"].casefold()}'
        movie["id"] = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    return result


def get_movies():
    """Read the main site page for change monitoring."""
    return _get_movies_from_page(WEBSITE_URL)


def get_now_showing_movies():
    """Read the official Now Showing catalogue page."""
    return _get_movies_from_page(NOW_SHOWING_URL)
