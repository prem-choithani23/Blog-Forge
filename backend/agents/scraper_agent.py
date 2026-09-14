from app import create_app
from datetime import datetime, timezone
import os
import re
from pathlib import Path
from typing import NotRequired, TypedDict
from urllib.parse import urldefrag, urljoin, urlsplit

from dotenv import load_dotenv

from extensions import db
from models.url import Url
from models.keyword import Keywords
from models.scraped_blog import ScrapedBlog

from bs4 import BeautifulSoup
from langgraph.graph import END, START, StateGraph
from playwright.sync_api import Page, sync_playwright

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

DEFAULT_TIMEOUT_MS = int(os.getenv("SCRAPER_TIMEOUT_MS", "30000"))
MAX_ARTICLES_PER_SOURCE = int(os.getenv("SCRAPER_MAX_ARTICLES_PER_SOURCE", "25"))
MAX_CONTENT_LENGTH = int(os.getenv("SCRAPER_MAX_CONTENT_LENGTH", "50000"))


class Source(TypedDict):
    id: int
    url: str


class Article(TypedDict):
    title: str | None
    content: str
    source_url: str
    url_id: int
    match_count: int


class State(TypedDict):
    sources: list[Source]
    keywords: list[str]
    scraped_blogs: list[Article]
    errors: list[str]
    persisted_count: NotRequired[int]

SKIP_PATTERNS = {
    "categories", "tags", "tag", "author", "authors",
    "all-articles", "topic", "topics", "page", "search",
    "feed", "rss", "wp-content", "wp-json"
}

def normalise_text(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()

def normalise_url(url: str) -> str:
    return url if url.endswith("/") else f"{url}/"


def fetch_sources(state: State) -> dict:
    urls = Url.query.filter_by(is_active=True).all()
    keywords = Keywords.query.all()
    print(f"Scraper loaded {len(urls)} active sources and {len(keywords)} keywords.", flush=True)

    return {
        "sources": [{"id": source.id, "url": source.url} for source in urls],
        "keywords": [k.name for k in keywords if k.name]
    }

def render_page(page: Page, url: str) -> str:
    """Use Playwright for JavaScript rendering, then hand the final DOM to BS4."""
    page.goto(url, wait_until="domcontentloaded", timeout=DEFAULT_TIMEOUT_MS)
    # A short settle time captures most client-side article lists without the
    # brittleness of waiting forever for analytics/advertising network traffic.
    page.wait_for_timeout(500)
    return page.content()


def has_matching_prefix(candidate_url: str, source_url: str) -> bool:
    return candidate_url.startswith(normalise_url(source_url))


def discover_article_urls(html: str, source_url: str) -> list[str]:
    """Use BS4's structural parsing to find article links in a rendered page."""
    soup = BeautifulSoup(html, "html.parser")
    anchors = soup.select("article a[href]") or soup.select("main a[href]")
    found: list[str] = []
    seen: set[str] = set()

    for anchor in anchors:
        absolute_url, _ = urldefrag(urljoin(source_url, anchor["href"]))
        path_segments = urlsplit(absolute_url).path.split("/")

        # Check if any skip pattern matches any path segment exactly
        if any(word in path_segments for word in SKIP_PATTERNS):
            continue

        parsed = urlsplit(absolute_url)
        if parsed.scheme not in {"http", "https"} or not has_matching_prefix(absolute_url, source_url) or normalise_url(absolute_url) == normalise_url(source_url):
            continue
        if absolute_url not in seen:
            seen.add(absolute_url)
            found.append(absolute_url)
    return found


def extract_article(html: str, article_url: str, url_id: int, keywords: list[str]) -> Article:
    """Use BS4 to remove boilerplate and extract meaningful article text."""
    soup = BeautifulSoup(html, "html.parser")
    for element in soup.select("script, style, noscript, nav, footer, header, aside, form"):
        element.decompose()

    article = soup.find("article") or soup.find("main") or soup.body
    title_element = (article.find("h1") if article else None) or soup.find("h1") or soup.title
    title = normalise_text(title_element.get_text(" ", strip=True)) if title_element else None
    content = normalise_text(article.get_text(" ", strip=True)) if article else ""
    content = content[:MAX_CONTENT_LENGTH]

    searchable_text = content.casefold()
    # The article body normally contains its heading. Add the title only when
    # it is not already present so heading matches are not counted twice.
    if title and title.casefold() not in searchable_text:
        searchable_text = f"{title.casefold()} {searchable_text}"

    # Count complete keyword words/phrases, case-insensitively. This prevents
    # a keyword such as "AI" from matching inside unrelated words like "said".
    normalised_keywords = {
        normalise_text(keyword).casefold()
        for keyword in keywords
        if isinstance(keyword, str) and keyword.strip()
    }
    match_count = sum(
        len(re.findall(rf"(?<!\w){re.escape(keyword)}(?!\w)", searchable_text))
        for keyword in normalised_keywords
    )

    return {
        "title": title,
        "content": content,
        "source_url": article_url,
        "url_id": url_id,
        "match_count": match_count,
    }


def scrape_blogs(state: State) -> dict:
    articles: list[Article] = []
    errors: list[str] = []

    print(f"Scraper started for {len(state['sources'])} sources.", flush=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.set_default_timeout(DEFAULT_TIMEOUT_MS)
        try:
            for source in state["sources"]:
                try:
                    print(f"Scraping source: {source['url']}", flush=True)
                    listing_html = render_page(page, source["url"])
                    candidates = discover_article_urls(listing_html, source["url"])
                    print(
                        f"Found {len(candidates)} article candidates for {source['url']}.",
                        flush=True,
                    )
                    for article_url in candidates[:MAX_ARTICLES_PER_SOURCE]:
                        try:
                            article_html = render_page(page, article_url)
                            article = extract_article(article_html, article_url, source["id"], state["keywords"])
                            if article["content"]:
                                articles.append(article)
                                print(
                                    f"Extracted article: {article_url} "
                                    f"({article['match_count']} keyword matches)",
                                    flush=True,
                                )
                        except Exception as exc:  # Continue with the remaining articles/sources.
                            errors.append(f"Could not scrape {article_url}: {exc}")
                            print(f"Could not scrape article {article_url}: {exc}", flush=True)
                except Exception as exc:
                    errors.append(f"Could not read source {source['url']}: {exc}")
                    print(f"Could not read source {source['url']}: {exc}", flush=True)
        finally:
            browser.close()

    print(f"Scraper finished with {len(articles)} articles and {len(errors)} errors.", flush=True)
    return {"scraped_blogs": articles, "errors": errors}


def persist_blogs(state: State) -> dict:
    """Upsert scraped articles by canonical article URL."""
    now = datetime.now(timezone.utc)
    created_count = 0
    for article in state["scraped_blogs"]:
        blog = ScrapedBlog.query.filter_by(source_url=article["source_url"]).first()
        if blog is None:
            blog = ScrapedBlog(source_url=article["source_url"])
            db.session.add(blog)
            created_count += 1
        blog.title = article["title"]
        blog.content = article["content"]
        blog.url_id = article["url_id"]
        # The database column is named match_score; it stores the exact
        # keyword-occurrence count calculated for this article.
        blog.match_score = article["match_count"]
        blog.is_processed = False
        blog.scraped_at = now
    db.session.commit()
    print(
        f"Persisted {len(state['scraped_blogs'])} articles "
        f"({created_count} created, {len(state['scraped_blogs']) - created_count} updated).",
        flush=True,
    )
    return {"persisted_count": len(state["scraped_blogs"])}


graph_builder = StateGraph(State)
graph_builder.add_node("fetch_sources", fetch_sources)
graph_builder.add_node("scrape_blogs", scrape_blogs)
graph_builder.add_node("persist_blogs", persist_blogs)
graph_builder.add_edge(START, "fetch_sources")
graph_builder.add_edge("fetch_sources", "scrape_blogs")
graph_builder.add_edge("scrape_blogs", "persist_blogs")
graph_builder.add_edge("persist_blogs", END)
graph = graph_builder.compile()


def run_scraper() -> dict:
    """Run from the project root with: python -m agents.scraper_agent."""
    app = create_app()
    initial_state: State = {"sources": [], "keywords": [], "scraped_blogs": [], "errors": []}
    with app.app_context():
        print("Starting scraper run.", flush=True)
        result = graph.invoke(initial_state)
        print(
            f"Scraper run complete: {result.get('persisted_count', 0)} articles persisted, "
            f"{len(result['errors'])} errors.",
            flush=True,
        )
        return result


if __name__ == "__main__":
    result = run_scraper()
    print(f"Stored {result.get('persisted_count', 0)} articles; {len(result['errors'])} errors.")
    for error in result["errors"]:
        print(error)
