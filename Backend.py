from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from bs4 import BeautifulSoup
from pypdf import PdfReader

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak
)

import requests
import re
import os
import math
import uuid
from collections import Counter
from urllib.parse import quote, urljoin, urlparse, parse_qs, unquote
import base64
import xml.etree.ElementTree as ET


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

app = FastAPI(
    title="AI Research Assistant API",
    description="Backend API for an AI-powered research assistant",
    version="1.0.0"
)


# ============================================================
# CORS
# ============================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================
# DIRECTORIES
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

REPORT_DIR = os.path.join(
    BASE_DIR,
    "generated_reports"
)

os.makedirs(REPORT_DIR, exist_ok=True)


# ============================================================
# CONSTANTS
# ============================================================

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 "
    "(KHTML, like Gecko) "
    "Chrome/154.0.0.0 Safari/537.36"
)

REQUEST_TIMEOUT = 12

STOP_WORDS = {
    "a",
    "an",
    "the",
    "and",
    "or",
    "but",
    "if",
    "then",
    "than",
    "this",
    "that",
    "these",
    "those",
    "with",
    "from",
    "for",
    "into",
    "onto",
    "about",
    "after",
    "before",
    "between",
    "during",
    "through",
    "over",
    "under",
    "above",
    "below",
    "is",
    "are",
    "was",
    "were",
    "be",
    "been",
    "being",
    "to",
    "of",
    "in",
    "on",
    "at",
    "by",
    "as",
    "it",
    "its",
    "their",
    "there",
    "here",
    "which",
    "who",
    "what",
    "when",
    "where",
    "why",
    "how",
    "can",
    "could",
    "should",
    "would",
    "may",
    "might",
    "will",
    "shall",
    "do",
    "does",
    "did",
    "done",
    "have",
    "has",
    "had",
    "not",
    "no",
    "yes",
    "you",
    "your",
    "we",
    "our",
    "they",
    "them",
    "he",
    "she",
    "his",
    "her",
    "i",
    "me",
    "my"
}


# ============================================================
# PYDANTIC MODELS
# ============================================================

class ResearchRequest(BaseModel):
    query: str = Field(
        ...,
        min_length=2,
        max_length=500
    )

    max_sources: int = Field(
        default=6,
        ge=1,
        le=10
    )

    summary_sentences: int = Field(
        default=5,
        ge=2,
        le=12
    )


class Source(BaseModel):
    title: str
    url: str
    domain: str
    snippet: str = ""
    content: str = ""
    summary: str = ""


class ResearchResponse(BaseModel):
    query: str
    summary: str
    sources: list[Source]
    source_count: int
    word_count: int


# ============================================================
# BASIC HEALTH CHECK
# ============================================================

@app.get("/")
def root():
    return {
        "status": "online",
        "name": "AI Research Assistant API",
        "version": "1.0.0",
        "message": "Backend is running successfully."
    }


@app.get("/api/health")
def health():
    return {
        "status": "healthy",
        "service": "AI Research Assistant",
        "version": "1.0.0"
    }


# ============================================================
# TEXT CLEANING
# ============================================================

def clean_text(text: str) -> str:

    if not text:
        return ""

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    text = re.sub(
        r"[^\x00-\x7F]+",
        " ",
        text
    )

    return text.strip()


def normalize_text(text: str) -> str:

    text = clean_text(text)

    text = text.lower()

    return text


# ============================================================
# SENTENCE SPLITTING
# ============================================================

def split_sentences(text: str):

    text = clean_text(text)

    if not text:
        return []

    sentences = re.split(
        r"(?<=[.!?])\s+",
        text
    )

    return [
        sentence.strip()
        for sentence in sentences
        if len(sentence.strip()) > 20
    ]


# ============================================================
# EXTRACTIVE SUMMARIZER
# ============================================================

def summarize_text(
    text: str,
    sentence_count: int = 5
):

    text = clean_text(text)

    if not text:
        return ""

    sentences = split_sentences(text)

    if len(sentences) <= sentence_count:
        return " ".join(sentences)

    words = re.findall(
        r"\b[a-zA-Z]{3,}\b",
        text.lower()
    )

    frequencies = Counter(
        word
        for word in words
        if word not in STOP_WORDS
    )

    if not frequencies:
        return " ".join(
            sentences[:sentence_count]
        )

    max_frequency = max(
        frequencies.values()
    )

    word_scores = {
        word: frequency / max_frequency
        for word, frequency
        in frequencies.items()
    }

    scored_sentences = []

    for index, sentence in enumerate(sentences):

        sentence_words = re.findall(
            r"\b[a-zA-Z]{3,}\b",
            sentence.lower()
        )

        score = sum(
            word_scores.get(
                word,
                0
            )
            for word in sentence_words
        )

        # Slightly prefer earlier sentences
        position_bonus = (
            max(
                0,
                1 - (index / len(sentences))
            )
            * 0.5
        )

        score += position_bonus

        scored_sentences.append(
            (
                score,
                index,
                sentence
            )
        )

    scored_sentences.sort(
        reverse=True
    )

    selected = sorted(
        scored_sentences[
            :sentence_count
        ],
        key=lambda x: x[1]
    )

    return " ".join(
        item[2]
        for item in selected
    )


# ============================================================
# DOMAIN EXTRACTION
# ============================================================

def get_domain(url: str):

    try:

        domain = urlparse(url).netloc

        domain = domain.replace(
            "www.",
            ""
        )

        return domain

    except Exception:

        return ""


# ============================================================
# WEB SEARCH
# ============================================================

def search_web(query: str, max_results: int = 6):
    """
    Multi-source research search.

    Order:
    1. DuckDuckGo HTML
    2. Google News RSS
    3. Wikipedia search API
    4. Bing HTML

    Search-engine tracking URLs are unwrapped before being returned.
    Obvious anti-bot/redirect pages are rejected.
    """

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Connection": "keep-alive"
    }

    def unwrap_url(href: str) -> str:
        """Convert search-engine tracking URLs to their real destination."""
        if not href:
            return ""

        href = href.strip()

        if href.startswith("//"):
            href = "https:" + href

        try:
            parsed = urlparse(href)
            params = parse_qs(parsed.query)

            # DuckDuckGo
            for key in ("uddg", "u"):
                if key in params and params[key]:
                    candidate = unquote(params[key][0])
                    if candidate.startswith(("http://", "https://")):
                        # Bing's u=a1<base64> form is handled below.
                        if not (parsed.netloc.endswith("bing.com") and candidate.startswith("a1")):
                            return candidate

            # Bing search tracking: u=a1 + base64(URL)
            if parsed.netloc.endswith("bing.com") and "u" in params and params["u"]:
                value = params["u"][0]
                if value.startswith("a1"):
                    encoded = value[2:]
                    try:
                        padded = encoded + "=" * (-len(encoded) % 4)
                        decoded = base64.urlsafe_b64decode(padded).decode("utf-8", errors="ignore")
                        if decoded.startswith(("http://", "https://")):
                            return decoded
                    except Exception:
                        pass

            return href
        except Exception:
            return href

    def looks_like_bad_page(title: str, snippet: str, url: str) -> bool:
        combined = f"{title} {snippet}".lower()

        bad_phrases = (
            "please click here if the page does not redirect automatically",
            "bing.com/ck/a",
            "access denied",
            "captcha",
            "robot check",
            "just a moment",
            "enable javascript",
        )

        if any(p in combined for p in bad_phrases):
            return True

        if url.startswith(("http://", "https://")):
            host = urlparse(url).netloc.lower()
            if host in {"bing.com", "www.bing.com"}:
                return True

        return False

    def relevant(title: str, snippet: str, query_text: str) -> bool:
        """Reject obviously unrelated results."""
        q_words = {
            w.lower()
            for w in re.findall(r"[a-zA-Z]{3,}", query_text)
            if w.lower() not in STOP_WORDS
        }
        if not q_words:
            return True

        result_words = set(
            re.findall(r"[a-zA-Z]{3,}", f"{title} {snippet}".lower())
        )

        overlap = len(q_words & result_words)
        # Keep broad results when at least one meaningful query term matches.
        return overlap >= 1

    def add_result(results, seen, title, url, snippet=""):
        url = unwrap_url(url)

        if not url.startswith(("http://", "https://")):
            return

        if looks_like_bad_page(title, snippet, url):
            return

        if not relevant(title, snippet, query):
            return

        # Remove fragments and common tracking parameters.
        parsed = urlparse(url)
        clean = parsed._replace(fragment="")
        url = clean.geturl()

        if url in seen:
            return

        seen.add(url)
        results.append({
            "title": title.strip() or "Untitled Source",
            "url": url,
            "snippet": snippet.strip()
        })

    results = []
    seen = set()

    # ------------------------------------------------------------
    # 1) DuckDuckGo HTML
    # ------------------------------------------------------------
    try:
        response = requests.get(
            "https://html.duckduckgo.com/html/",
            params={"q": query, "kl": "us-en"},
            headers={
                **headers,
                "Referer": "https://html.duckduckgo.com/"
            },
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True
        )

        print("DDG GET status:", response.status_code)

        soup = BeautifulSoup(response.text, "html.parser")

        for block in soup.select("div.result, div.results_links"):
            link = block.select_one("a.result__a")
            if not link:
                continue

            title = link.get_text(" ", strip=True)
            url = link.get("href", "")
            snippet_el = block.select_one(
                "a.result__snippet, .result__snippet"
            )
            snippet = (
                snippet_el.get_text(" ", strip=True)
                if snippet_el else ""
            )

            add_result(results, seen, title, url, snippet)

            if len(results) >= max_results:
                print("DDG results:", len(results))
                return results[:max_results]

    except Exception as error:
        print("DDG search error:", error)

    # ------------------------------------------------------------
    # 2) Google News RSS
    # ------------------------------------------------------------
    try:
        rss_url = "https://news.google.com/rss/search"
        response = requests.get(
            rss_url,
            params={
                "q": query,
                "hl": "en-US",
                "gl": "US",
                "ceid": "US:en"
            },
            headers=headers,
            timeout=REQUEST_TIMEOUT
        )

        print("Google News RSS status:", response.status_code)

        root = ET.fromstring(response.content)

        for item in root.findall(".//item"):
            title_el = item.find("title")
            link_el = item.find("link")
            desc_el = item.find("description")

            title = title_el.text.strip() if title_el is not None and title_el.text else ""
            url = link_el.text.strip() if link_el is not None and link_el.text else ""
            snippet = BeautifulSoup(
                desc_el.text if desc_el is not None and desc_el.text else "",
                "html.parser"
            ).get_text(" ", strip=True)

            add_result(results, seen, title, url, snippet)

            if len(results) >= max_results:
                print("Google News results:", len(results))
                return results[:max_results]

    except Exception as error:
        print("Google News RSS error:", error)

    # ------------------------------------------------------------
    # 3) Wikipedia search API
    # ------------------------------------------------------------
    try:
        response = requests.get(
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "format": "json",
                "utf8": 1,
                "srlimit": max_results
            },
            headers=headers,
            timeout=REQUEST_TIMEOUT
        )

        print("Wikipedia status:", response.status_code)

        data = response.json()

        for item in data.get("query", {}).get("search", []):
            title = item.get("title", "").strip()
            snippet = BeautifulSoup(
                item.get("snippet", ""),
                "html.parser"
            ).get_text(" ", strip=True)

            page_url = (
                "https://en.wikipedia.org/wiki/"
                + quote(title.replace(" ", "_"))
            )

            add_result(
                results,
                seen,
                title,
                page_url,
                snippet
            )

            if len(results) >= max_results:
                print("Wikipedia results:", len(results))
                return results[:max_results]

    except Exception as error:
        print("Wikipedia search error:", error)

    # ------------------------------------------------------------
    # 4) Bing HTML fallback
    # ------------------------------------------------------------
    try:
        response = requests.get(
            "https://www.bing.com/search",
            params={"q": query, "count": max_results},
            headers=headers,
            timeout=REQUEST_TIMEOUT,
            allow_redirects=True
        )

        print("Bing status:", response.status_code)

        soup = BeautifulSoup(response.text, "html.parser")

        for block in soup.select("li.b_algo"):
            link = block.select_one("h2 a")
            if not link:
                continue

            title = link.get_text(" ", strip=True)
            url = link.get("href", "")

            snippet_el = block.select_one(".b_caption p")
            snippet = (
                snippet_el.get_text(" ", strip=True)
                if snippet_el else ""
            )

            add_result(
                results,
                seen,
                title,
                url,
                snippet
            )

            if len(results) >= max_results:
                print("Bing results:", len(results))
                return results[:max_results]

    except Exception as error:
        print("Bing search error:", error)

    print("Research search results found:", len(results))
    return results[:max_results]


# ============================================================
# WEB PAGE EXTRACTION
# ============================================================

def extract_webpage_text(url: str):

    headers = {
        "User-Agent": USER_AGENT
    }

    try:

        response = requests.get(
            url,
            headers=headers,
            timeout=REQUEST_TIMEOUT
        )

        response.raise_for_status()

        content_type = response.headers.get(
            "content-type",
            ""
        ).lower()

        if (
            "text/html"
            not in content_type
        ):
            return ""

        soup = BeautifulSoup(
            response.text,
            "html.parser"
        )

        # Remove unnecessary elements
        for element in soup(
            [
                "script",
                "style",
                "noscript",
                "nav",
                "footer",
                "header",
                "aside",
                "form",
                "svg"
            ]
        ):

            element.decompose()

        # Prefer article content
        article = soup.find(
            "article"
        )

        if article:

            text = article.get_text(
                " ",
                strip=True
            )

        else:

            text = soup.get_text(
                " ",
                strip=True
            )

        text = clean_text(
            text
        )

        # Reject common search-engine/anti-bot redirect pages.
        lower_text = text.lower()
        bad_page_markers = (
            "please click here if the page does not redirect automatically",
            "captcha",
            "robot check",
            "access denied",
            "enable javascript and cookies",
            "just a moment",
        )

        if any(marker in lower_text for marker in bad_page_markers):
            print("Rejected redirect/anti-bot page:", url)
            return ""

        # Avoid extremely large pages
        if len(text) > 30000:

            text = text[:30000]

        return text

    except Exception as error:

        print(
            f"Page extraction failed: {url}",
            error
        )

        return ""


# ============================================================
# SOURCE QUALITY
# ============================================================

def calculate_source_quality(
    title: str,
    snippet: str,
    content: str
):

    score = 0

    if title:
        score += 1

    if snippet:
        score += 1

    if len(content) > 500:
        score += 2

    if len(content) > 2000:
        score += 1

    return score


# ============================================================
# RESEARCH ENGINE
# ============================================================

def perform_research(
    query: str,
    max_sources: int = 6,
    summary_sentences: int = 5
):

    search_results = search_web(
        query,
        max_sources
    )

    sources = []

    for result in search_results:

        url = result["url"]

        content = extract_webpage_text(
            url
        )

        if not content:

            content = result.get(
                "snippet",
                ""
            )

        summary = summarize_text(
            content,
            summary_sentences
        )

        # Never expose a search-engine redirect message as an AI summary.
        if "please click here if the page does not redirect automatically" in summary.lower():
            summary = result.get("snippet", "").strip()

        quality = calculate_source_quality(
            result.get("title", ""),
            result.get("snippet", ""),
            content
        )

        sources.append(
            {
                "title": result.get(
                    "title",
                    "Untitled Source"
                ),
                "url": url,
                "domain": get_domain(
                    url
                ),
                "snippet": result.get(
                    "snippet",
                    ""
                ),
                "content": content,
                "summary": summary,
                "_quality": quality
            }
        )

    # Best sources first
    sources.sort(
        key=lambda source:
            source["_quality"],
        reverse=True
    )

    # Create combined research
    combined_text = ""

    for source in sources:

        combined_text += (
            source.get(
                "summary",
                ""
            )
            + " "
        )

    final_summary = summarize_text(
        combined_text,
        summary_sentences
    )

    if not final_summary:
        final_summary = (
            f"Research results were collected for '{query}'. "
            f"The system identified {len(sources)} relevant sources."
        )

    # Remove internal quality field
    for source in sources:

        source.pop(
            "_quality",
            None
        )

    return {
        "query": query,
        "summary": final_summary,
        "sources": sources,
        "source_count": len(sources),
        "word_count": len(
            final_summary.split()
        )
    }


# ============================================================
# RESEARCH API
# ============================================================

@app.post(
    "/api/research",
    response_model=ResearchResponse
)
def research(
    request: ResearchRequest
):

    query = request.query.strip()

    if not query:

        raise HTTPException(
            status_code=400,
            detail="Research query cannot be empty."
        )

    try:

        result = perform_research(
            query=query,
            max_sources=request.max_sources,
            summary_sentences=request.summary_sentences
        )

        return result

    except Exception as error:

        print(
            "Research error:",
            error
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to complete research."
        )


# ============================================================
# SINGLE URL RESEARCH
# ============================================================

class URLRequest(BaseModel):

    url: str


@app.post(
    "/api/analyze-url"
)
def analyze_url(
    request: URLRequest
):

    url = request.url.strip()

    if not url.startswith(
        ("http://", "https://")
    ):

        raise HTTPException(
            status_code=400,
            detail="Invalid URL."
        )

    content = extract_webpage_text(
        url
    )

    if not content:

        raise HTTPException(
            status_code=422,
            detail="Could not extract readable content from this URL."
        )

    summary = summarize_text(
        content,
        7
    )

    return {
        "url": url,
        "domain": get_domain(url),
        "content": content,
        "summary": summary,
        "word_count": len(
            content.split()
        )
    }


# ============================================================
# PDF UPLOAD
# ============================================================

@app.post(
    "/api/upload-pdf"
)
async def upload_pdf(
    file: UploadFile = File(...)
):

    if not file.filename:

        raise HTTPException(
            status_code=400,
            detail="No file selected."
        )

    if not file.filename.lower().endswith(
        ".pdf"
    ):

        raise HTTPException(
            status_code=400,
            detail="Only PDF files are supported."
        )

    try:

        file_bytes = await file.read()

        temp_path = os.path.join(
            REPORT_DIR,
            f"upload_{uuid.uuid4().hex}.pdf"
        )

        with open(
            temp_path,
            "wb"
        ) as pdf_file:

            pdf_file.write(
                file_bytes
            )

        reader = PdfReader(
            temp_path
        )

        pages = []

        for page in reader.pages:

            page_text = page.extract_text()

            if page_text:

                pages.append(
                    page_text
                )

        text = "\n".join(
            pages
        )

        text = clean_text(
            text
        )

        try:
            os.remove(
                temp_path
            )
        except Exception:
            pass

        if not text:

            raise HTTPException(
                status_code=422,
                detail="No readable text found in the PDF."
            )

        summary = summarize_text(
            text,
            8
        )

        return {
            "filename": file.filename,
            "pages": len(reader.pages),
            "text": text,
            "summary": summary,
            "word_count": len(
                text.split()
            )
        }

    except HTTPException:

        raise

    except Exception as error:

        print(
            "PDF error:",
            error
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to process PDF."
        )


# ============================================================
# REPORT GENERATOR
# ============================================================

def create_pdf_report(
    research_data
):

    report_id = (
        uuid.uuid4().hex
        + ".pdf"
    )

    report_path = os.path.join(
        REPORT_DIR,
        report_id
    )

    document = SimpleDocTemplate(
        report_path,
        pagesize=A4,
        rightMargin=45,
        leftMargin=45,
        topMargin=45,
        bottomMargin=45
    )

    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        alignment=TA_CENTER,
        fontSize=20,
        leading=25,
        spaceAfter=20
    )

    heading_style = ParagraphStyle(
        "Heading",
        parent=styles["Heading2"],
        fontSize=14,
        leading=18,
        spaceBefore=12,
        spaceAfter=8
    )

    body_style = ParagraphStyle(
        "Body",
        parent=styles["BodyText"],
        fontSize=10,
        leading=15,
        spaceAfter=10
    )

    story = []

    # Title
    story.append(
        Paragraph(
            "AI Research Assistant",
            title_style
        )
    )

    story.append(
        Paragraph(
            "Automated Research Report",
            body_style
        )
    )

    # Query
    story.append(
        Paragraph(
            "Research Query",
            heading_style
        )
    )

    story.append(
        Paragraph(
            research_data[
                "query"
            ],
            body_style
        )
    )

    # Summary
    story.append(
        Paragraph(
            "Executive Summary",
            heading_style
        )
    )

    story.append(
        Paragraph(
            research_data[
                "summary"
            ],
            body_style
        )
    )

    # Statistics
    story.append(
        Paragraph(
            "Research Statistics",
            heading_style
        )
    )

    statistics = (
        f"Sources analyzed: "
        f"{research_data['source_count']}<br/>"
        f"Summary words: "
        f"{research_data['word_count']}"
    )

    story.append(
        Paragraph(
            statistics,
            body_style
        )
    )

    # Sources
    story.append(
        Paragraph(
            "Sources",
            heading_style
        )
    )

    for index, source in enumerate(
        research_data["sources"],
        start=1
    ):

        story.append(
            Paragraph(
                f"{index}. "
                f"{source['title']}",
                heading_style
            )
        )

        story.append(
            Paragraph(
                f"Domain: "
                f"{source['domain']}",
                body_style
            )
        )

        story.append(
            Paragraph(
                f"URL: "
                f"{source['url']}",
                body_style
            )
        )

        story.append(
            Paragraph(
                source.get(
                    "summary",
                    ""
                ),
                body_style
            )
        )

    document.build(
        story
    )

    return report_path


# ============================================================
# EXPORT RESEARCH REPORT
# ============================================================

@app.post(
    "/api/export-report"
)
def export_report(
    research_data: dict
):

    required_fields = [
        "query",
        "summary",
        "sources"
    ]

    for field in required_fields:

        if field not in research_data:

            raise HTTPException(
                status_code=400,
                detail=f"Missing field: {field}"
            )

    if "source_count" not in research_data:

        research_data[
            "source_count"
        ] = len(
            research_data[
                "sources"
            ]
        )

    if "word_count" not in research_data:

        research_data[
            "word_count"
        ] = len(
            research_data[
                "summary"
            ].split()
        )

    try:

        report_path = create_pdf_report(
            research_data
        )

        return FileResponse(
            report_path,
            media_type="application/pdf",
            filename="AI_Research_Report.pdf"
        )

    except Exception as error:

        print(
            "Report generation error:",
            error
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to generate PDF report."
        )


# ============================================================
# KEYWORD EXTRACTION
# ============================================================

class KeywordRequest(BaseModel):

    text: str = Field(
        ...,
        min_length=10
    )

    count: int = Field(
        default=15,
        ge=5,
        le=50
    )


@app.post(
    "/api/keywords"
)
def extract_keywords(
    request: KeywordRequest
):

    words = re.findall(
        r"\b[a-zA-Z]{3,}\b",
        request.text.lower()
    )

    filtered_words = [
        word
        for word in words
        if word not in STOP_WORDS
    ]

    frequencies = Counter(
        filtered_words
    )

    keywords = [
        {
            "keyword": word,
            "frequency": frequency
        }
        for word, frequency
        in frequencies.most_common(
            request.count
        )
    ]

    return {
        "keywords": keywords,
        "total_words": len(words)
    }


# ============================================================
# TEXT STATISTICS
# ============================================================

class TextRequest(BaseModel):

    text: str


@app.post(
    "/api/text-statistics"
)
def text_statistics(
    request: TextRequest
):

    text = clean_text(
        request.text
    )

    words = re.findall(
        r"\b[a-zA-Z]+\b",
        text
    )

    sentences = split_sentences(
        text
    )

    paragraphs = [
        paragraph.strip()
        for paragraph
        in request.text.split("\n")
        if paragraph.strip()
    ]

    return {
        "characters": len(text),
        "words": len(words),
        "sentences": len(sentences),
        "paragraphs": len(paragraphs),
        "average_words_per_sentence": (
            round(
                len(words)
                / len(sentences),
                2
            )
            if sentences
            else 0
        )
    }


# ============================================================
# STARTUP MESSAGE
# ============================================================

@app.on_event("startup")
async def startup_event():

    print()
    print("=" * 60)
    print("        AI RESEARCH ASSISTANT BACKEND")
    print("=" * 60)
    print("API: http://127.0.0.1:8000")
    print("Docs: http://127.0.0.1:8000/docs")
    print("=" * 60)
    print()