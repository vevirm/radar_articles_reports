#!/usr/bin/env python3
"""Standalone discovery and importance-ranking pipeline for the EU Strategic Publications Scanner.

This script performs metadata discovery (OpenAlex + Crossref), ranks candidates by
substantive strategic importance (never by publication date), and prepares manual
Deep Scan batches. It does not claim to have read full texts.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html
import json
import os
import re
import shutil
import signal
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path("EU_Strategic_Publications_Scanner")
CANDIDATES_PATH = ROOT / "INBOX/DISCOVERED/CANDIDATES.json"
DISCOVERY_LOG = ROOT / "INBOX/DISCOVERY_LOG.csv"
MANIFEST_PATH = ROOT / "INBOX/SELECTED_FOR_DEEP_SCAN/DEEP_SCAN_MANIFEST.json"
RESULTS_PATH = ROOT / "INBOX/RESULTS/DEEP_SCAN_RESULTS.json"
RESULTS_TEMPLATE_PATH = ROOT / "INBOX/RESULTS/DEEP_SCAN_RESULTS_TEMPLATE.json"
RESULTS_INBOX_DIR = ROOT / "INBOX/RESULTS/INCOMING"
RESULTS_ARCHIVE_DIR = ROOT / "ARCHIVE/DEEP_SCAN_RESULTS"
ARCHIVE_DIR = ROOT / "ARCHIVE/DEEP_SCAN_BATCHES"
QUEUE_MD = ROOT / "INBOX/SELECTED_FOR_DEEP_SCAN/NEXT_BATCH.md"

CELLAR_TITLE_TERMS = [
    "strategic foresight", "global influence", "systemic leverage", "global positioning",
    "long-term outlook", "future scenarios", "research and innovation", "research capability",
    "science and technology", "industrial competitiveness", "economic security",
    "strategic dependencies", "technology sovereignty", "critical technologies",
    "supply chain resilience", "international research cooperation", "technology partnerships",
    "strategic autonomy",
]

SEARCH_TOPICS = [
    "strategic foresight future scenarios",
    "global positioning geopolitical influence",
    "European research and innovation capability",
    "science technology capacity research ecosystems",
    "industrial competitiveness productivity",
    "economic security strategic dependencies",
    "technology sovereignty critical supply chains",
    "critical and emerging technologies",
    "standards power international rule setting",
    "international research innovation partnerships",
    "science diplomacy technology partnerships",
    "research security and open strategic autonomy",
    "industrial strategy strategic autonomy",
    "global technological change European implications",
    "long term strategic outlook Europe",
    "strategic raw materials supply chain resilience",
    "digital sovereignty artificial intelligence semiconductors quantum",
    "European industrial base strategic technologies",
]
QUERY_TEMPLATES = [
    "European Union {topic}",
    "Europe {topic} global comparison",
    "EU {topic} strategic assessment",
    "European {topic} policy research report",
    "{topic} implications for European competitiveness",
]
# 18 substantive themes x 5 formulations = 90 distinct search routes.
SEARCH_QUERIES = list(dict.fromkeys(
    template.format(topic=topic)
    for topic in SEARCH_TOPICS
    for template in QUERY_TEMPLATES
))

# Separate title-led searches against the official Publications Office catalogue.
CELLAR_QUERY_GROUPS = [
    ["strategic foresight", "future scenarios", "horizon scanning", "long-term outlook"],
    ["global influence", "global positioning", "systemic leverage", "geopolitical order"],
    ["research and innovation", "research ecosystem", "research capability", "science and technology"],
    ["industrial competitiveness", "industrial base", "productivity", "industrial strategy"],
    ["economic security", "strategic dependencies", "technology sovereignty", "de-risking"],
    ["critical technologies", "critical supply chains", "supply chain resilience", "standards power"],
    ["international research cooperation", "science diplomacy", "technology partnerships", "innovation partnerships"],
    ["strategic autonomy", "long-term strategy", "technology assessment", "strategic outlook"],
]

# Discovery runtime is spent on distinct queries and paginated provider results.
# The request interval is a polite global throttle, not an idle runtime filler.
DEFAULT_MIN_RUNTIME_SECONDS = 20 * 60
DEFAULT_MAX_RUNTIME_SECONDS = 25 * 60
DEFAULT_PAGE_SIZE = 20
DEFAULT_MAX_PAGES_PER_QUERY = 8
DEFAULT_REQUEST_INTERVAL_SECONDS = 0.8
# Hard wall-clock cap for each outbound HTTP call. This prevents a slow or
# trickling response from keeping discovery alive beyond its overall deadline.
MAX_REQUEST_WALL_SECONDS = 18
MAX_RETAINED_CANDIDATES = 10000
DISCOVERY_DEADLINE: float | None = None

DIMENSIONS: dict[str, list[str]] = {
    "strategic_foresight": [
        r"strategic foresight", r"foresight", r"future scenarios?", r"scenario analysis",
        r"horizon scanning", r"long[- ]term outlook", r"anticipatory governance", r"future global order",
    ],
    "global_positioning_and_influence": [
        r"global position(?:ing)?", r"global influence", r"systemic leverage", r"strategic leverage",
        r"international role", r"geopolitical order", r"strategic autonomy", r"global power",
        r"strategic assets", r"international influence",
    ],
    "research_innovation_and_capability": [
        r"research and innovation", r"r\s*&\s*i", r"research ecosystem", r"research capability",
        r"science and technolog(?:y|ical)", r"innovation capacit(?:y|ies)", r"industrial competitiveness",
        r"technological capability", r"technology assessment", r"industrial base",
    ],
    "economic_security_and_dependencies": [
        r"economic security", r"strategic dependenc(?:y|ies)", r"critical technolog(?:y|ies)",
        r"technology sovereignty", r"technological sovereignty", r"critical supply chains?",
        r"supply chain resilience", r"de-risking", r"resilience", r"standards power",
    ],
    "international_partnerships": [
        r"international research cooperation", r"research partnership", r"technology partnership",
        r"innovation partnership", r"international cooperation", r"external partnerships",
        r"science diplomacy", r"research collaboration",
    ],
    "global_change_with_eu_implications": [
        r"european union", r"\beu\b", r"european", r"europe's", r"european-facing",
        r"implications for europe", r"european interests",
    ],
}

EVIDENCE_SIGNALS = [
    r"methodolog", r"empirical", r"evidence base", r"data set", r"dataset", r"case stud",
    r"scenario", r"assessment", r"evaluation", r"modelling", r"modeling", r"benchmark",
    r"roadmap", r"survey", r"indicator", r"quantitative", r"qualitative", r"comparative analysis",
]
IMPORTANCE_SIGNALS = [
    r"strategic", r"systemic", r"critical", r"long[- ]term", r"global", r"geopolit",
    r"resilience", r"leverage", r"competitiveness", r"dependency", r"sovereignty",
    r"structural change", r"transformation", r"future of",
]
LOW_VALUE_SIGNALS = [
    r"press release", r"speech by", r"event announcement", r"conference programme",
    r"job vacancy", r"tender notice", r"daily news", r"newsletter",
]

EU_PUBLISHER_SIGNALS = [
    "european commission", "joint research centre", "jrc", "european parliamentary research service",
    "eprs", "publications office of the european union", "european parliament", "council of the european union",
    "european environment agency", "european union agency", "european court of auditors",
]
INTERNATIONAL_PUBLISHER_SIGNALS = [
    "oecd", "international energy agency", "iea", "world bank", "united nations", "unido",
    "international monetary fund", "imf", "world economic forum", " nato ",
]


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class RequestDeadlineExceeded(TimeoutError):
    """Raised when one HTTP call exceeds its strict wall-clock allowance."""


class RequestPacer:
    """Keep a minimum interval between outbound requests across all providers."""
    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = max(0.0, float(interval_seconds))
        self.last_request_started = 0.0
        self.requests_made = 0

    def wait(self) -> None:
        now = time.monotonic()
        if self.last_request_started:
            delay = self.interval_seconds - (now - self.last_request_started)
            if delay > 0:
                time.sleep(delay)
        self.last_request_started = time.monotonic()
        self.requests_made += 1


class request_wall_clock_limit:
    """Interrupt a single HTTP call after a true wall-clock limit on Linux runners.

    requests' timeout is an inactivity timeout, not a total-duration timeout.
    GitHub's Ubuntu runner supports ITIMER_REAL, which gives this scanner a hard
    per-request ceiling so the outer 25-minute discovery deadline is respected.
    """
    def __init__(self, seconds: int) -> None:
        self.seconds = max(1, int(seconds))
        self.previous_handler = None
        self.previous_timer = None
        self.enabled = False

    def __enter__(self):
        if hasattr(signal, "setitimer") and threading.current_thread() is threading.main_thread():
            self.previous_handler = signal.getsignal(signal.SIGALRM)
            self.previous_timer = signal.getitimer(signal.ITIMER_REAL)
            limit = float(self.seconds)
            if DISCOVERY_DEADLINE is not None:
                remaining = DISCOVERY_DEADLINE - time.monotonic()
                if remaining <= 0:
                    raise RequestDeadlineExceeded("Overall discovery deadline reached")
                limit = min(limit, remaining)

            def _raise_timeout(_signum, _frame):
                raise RequestDeadlineExceeded(
                    f"HTTP request exceeded its {limit:.1f}-second wall-clock allowance"
                )

            signal.signal(signal.SIGALRM, _raise_timeout)
            signal.setitimer(signal.ITIMER_REAL, limit)
            self.enabled = True
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.enabled:
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.previous_handler)
            if self.previous_timer and self.previous_timer[0] > 0:
                signal.setitimer(signal.ITIMER_REAL, *self.previous_timer)
        return False


def session() -> requests.Session:
    s = requests.Session()
    # No hidden multi-attempt retries: each route is retried on the next daily/push run.
    # This keeps the run deadline predictable and avoids spending minutes on one endpoint.
    retry = Retry(total=0, connect=0, read=0, status=0, backoff_factor=0)
    s.mount("https://", HTTPAdapter(max_retries=retry))
    contact = os.getenv("CROSSREF_MAILTO") or os.getenv("OPENALEX_MAILTO") or "repository contact not configured"
    s.headers.update({"User-Agent": f"EU-Strategic-Publications-Scanner/2.0 (metadata discovery; contact: {contact})"})
    return s

def clean_text(value: Any) -> str:
    if not value:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value)))
    return re.sub(r"\s+", " ", text).strip()


def reconstruct_abstract(index: Any) -> str:
    if not isinstance(index, dict):
        return ""
    words: dict[int, str] = {}
    for word, positions in index.items():
        for pos in positions:
            words[int(pos)] = word
    return " ".join(words[k] for k in sorted(words))


def stable_id(title: str, doi: str = "", url: str = "") -> str:
    key = (doi or url or re.sub(r"\W+", " ", title.lower())).strip().lower()
    return "EU-PUB-" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:10].upper()


def score_candidate(title: str, abstract: str, publisher: str, pub_type: str) -> tuple[int, list[str], list[str], str]:
    """Score strategic substance and evidence. Publication date is deliberately absent."""
    title_l = title.lower()
    abstract_l = abstract.lower()
    combined = f"{title_l} {abstract_l}"
    dimension_scores: dict[str, int] = {}
    matched_dimensions: list[str] = []
    reasons: list[str] = []
    score = 0

    for dimension, patterns in DIMENSIONS.items():
        title_hits = sum(bool(re.search(p, title_l)) for p in patterns)
        abstract_hits = sum(bool(re.search(p, abstract_l)) for p in patterns)
        if title_hits or abstract_hits:
            matched_dimensions.append(dimension)
            points = min(12, title_hits * 6) + min(8, abstract_hits * 2)
            dimension_scores[dimension] = points
            score += points
            reasons.append(f"{dimension.replace('_', ' ')} ({points})")

    evidence_hits = sum(bool(re.search(p, abstract_l)) for p in EVIDENCE_SIGNALS)
    evidence_points = min(10, evidence_hits * 2)
    score += evidence_points
    if evidence_points:
        reasons.append(f"analytical/evidence signals (+{evidence_points})")

    importance_hits = sum(bool(re.search(p, combined)) for p in IMPORTANCE_SIGNALS)
    importance_points = min(8, importance_hits)
    score += importance_points
    if importance_points:
        reasons.append(f"strategic-importance signals (+{importance_points})")

    pub_l = f" {publisher.lower()} "
    publisher_points = 0
    if any(x in pub_l for x in EU_PUBLISHER_SIGNALS):
        publisher_points = 7
        reasons.append("EU institutional source (+7)")
    elif any(x in pub_l for x in INTERNATIONAL_PUBLISHER_SIGNALS):
        publisher_points = 5
        reasons.append("major international institution (+5)")
    score += publisher_points

    if len(abstract) >= 900:
        score += 6
        reasons.append("substantive abstract available (+6)")
    elif len(abstract) >= 350:
        score += 3
        reasons.append("useful abstract available (+3)")

    type_l = (pub_type or "").lower()
    if any(x in type_l for x in ["report", "working paper", "book", "article", "review", "monograph"]):
        score += 3
        reasons.append("research/publication type (+3)")

    low_value = any(re.search(p, combined) for p in LOW_VALUE_SIGNALS)
    if low_value:
        score -= 35
        reasons.append("likely announcement/news item (-35)")

    # Publisher identity alone cannot make an item relevant: at least one substantive
    # subject dimension must be present, and KEEP requires more than one dimension.
    score = max(0, min(100, score))
    if len(matched_dimensions) >= 2 and score >= 35 and not low_value:
        decision = "KEEP"
    elif len(matched_dimensions) >= 1 and score >= 18 and not low_value:
        decision = "REVIEW"
    else:
        decision = "DROP"
    rationale = (
        "Metadata-based priority estimate only; verify the official record and full text before final inclusion. "
        + ("Matched: " + ", ".join(matched_dimensions) + "." if matched_dimensions else "No convincing scope dimension detected.")
    )
    return score, matched_dimensions, reasons, decision + "||" + rationale


def fetch_openalex_page(
    s: requests.Session, query: str, cursor: str, page_size: int, pacer: RequestPacer,
) -> tuple[list[dict[str, Any]], str | None]:
    params = {
        "search": query,
        "per-page": page_size,
        "cursor": cursor,
        "select": "id,doi,title,publication_year,publication_date,type,authorships,primary_location,biblio,abstract_inverted_index,ids",
    }
    mailto = os.getenv("OPENALEX_MAILTO") or os.getenv("CROSSREF_MAILTO")
    if mailto:
        params["mailto"] = mailto
    pacer.wait()
    with request_wall_clock_limit(MAX_REQUEST_WALL_SECONDS):
        response = s.get("https://api.openalex.org/works", params=params, timeout=(5, 12))
    response.raise_for_status()
    payload = response.json()
    return payload.get("results", []), (payload.get("meta") or {}).get("next_cursor")


def fetch_crossref_page(
    s: requests.Session, query: str, cursor: str, page_size: int, pacer: RequestPacer,
) -> tuple[list[dict[str, Any]], str | None]:
    params = {
        "query.bibliographic": query,
        "rows": page_size,
        "cursor": cursor,
        "select": "DOI,title,author,publisher,URL,published,published-print,published-online,type,subtype,abstract,link,container-title,ISBN",
    }
    mailto = os.getenv("CROSSREF_MAILTO")
    if mailto:
        params["mailto"] = mailto
    pacer.wait()
    with request_wall_clock_limit(MAX_REQUEST_WALL_SECONDS):
        response = s.get("https://api.crossref.org/works", params=params, timeout=(5, 12))
    response.raise_for_status()
    message = response.json().get("message", {})
    return message.get("items", []), message.get("next-cursor")


def fetch_cellar(s: requests.Session, title_terms: list[str], pacer: RequestPacer) -> list[dict[str, Any]]:
    'Search one subject group in the Publications Office CELLAR catalogue.'
    terms = "|".join(re.escape(term).replace(r"\ ", r"\\s+") for term in title_terms)
    query = f'''PREFIX cdm: <http://publications.europa.eu/ontology/cdm#>
SELECT DISTINCT ?work ?title ?date WHERE {{
  ?work a cdm:work .
  ?expr cdm:expression_belongs_to_work ?work ;
        cdm:expression_uses_language <http://publications.europa.eu/resource/authority/language/ENG> ;
        cdm:expression_title ?title .
  OPTIONAL {{ ?work cdm:work_date_document ?date . }}
  FILTER (REGEX(LCASE(STR(?title)), "{terms}"))
}}
LIMIT 250'''
    pacer.wait()
    with request_wall_clock_limit(MAX_REQUEST_WALL_SECONDS):
        response = s.post(
            "https://publications.europa.eu/webapi/rdf/sparql",
            data={"query": query},
            headers={"Accept": "application/sparql-results+json"},
            timeout=(5, 12),
        )
    response.raise_for_status()
    payload = response.json()
    rows = payload.get("results", {}).get("bindings", [])
    out = []
    for row in rows:
        work = row.get("work", {}).get("value", "")
        title = row.get("title", {}).get("value", "")
        date = row.get("date", {}).get("value", "")
        if not title or not work:
            continue
        out.append({
            "title": clean_text(title), "publisher": "",
            "publication_date": clean_text(date),
            "publication_type": "EU institutional publication (CELLAR metadata)",
            "official_landing_url": work, "full_text_url": work,
            "identifier_type": "CELLAR work URI", "identifier": work,
            "language": "English", "abstract_or_summary": "",
            "discovery_lane": "eu_institutional_research",
            "access_status": "CELLAR_title_metadata_only_full_text_not_checked",
            "official_catalogue_record": True,
        })
    return out

def openalex_candidate(item: dict[str, Any]) -> dict[str, Any]:
    title = clean_text(item.get("title"))
    abstract = reconstruct_abstract(item.get("abstract_inverted_index"))
    location = item.get("primary_location") or {}
    landing = (location.get("landing_page_url") or "").strip()
    source = location.get("source") or {}
    publisher = clean_text(source.get("display_name") or "")
    doi = (item.get("doi") or "").replace("https://doi.org/", "")
    authors = item.get("authorships") or []
    year = item.get("publication_year")
    date = item.get("publication_date") or (str(year) if year else "")
    url = landing or ("https://doi.org/" + doi if doi else item.get("id", ""))
    typ = clean_text(item.get("type") or "")
    return {
        "title": title, "publisher": publisher, "publication_date": date,
        "publication_type": typ, "official_landing_url": url,
        "full_text_url": url, "identifier_type": "DOI" if doi else "OpenAlex",
        "identifier": doi or item.get("id", ""), "language": "",
        "abstract_or_summary": abstract, "discovery_lane": "global_analysis_eu_implications",
        "access_status": "metadata_only_full_text_not_checked",
    }


def crossref_candidate(item: dict[str, Any]) -> dict[str, Any]:
    title = clean_text((item.get("title") or [""])[0])
    abstract = clean_text(item.get("abstract"))
    publisher = clean_text(item.get("publisher"))
    doi = clean_text(item.get("DOI"))
    url = clean_text(item.get("URL")) or ("https://doi.org/" + doi if doi else "")
    date_parts = (item.get("published") or item.get("published-print") or item.get("published-online") or {}).get("date-parts", [[]])
    date = "-".join(str(x) for x in (date_parts[0] if date_parts else []))
    typ = clean_text(item.get("type") or item.get("subtype") or "")
    return {
        "title": title, "publisher": publisher, "publication_date": date,
        "publication_type": typ, "official_landing_url": url,
        "full_text_url": url, "identifier_type": "DOI" if doi else "URL",
        "identifier": doi or url, "language": "",
        "abstract_or_summary": abstract, "discovery_lane": "seed_related",
        "access_status": "metadata_only_full_text_not_checked",
    }


def classify_lane(publisher: str, text: str, current_lane: str) -> str:
    p = publisher.lower()
    t = text.lower()
    if any(x in p for x in EU_PUBLISHER_SIGNALS):
        return "eu_institutional_research"
    if any(x in t for x in ["european union", "european commission", "european research", "european strategic"]):
        return "global_analysis_eu_implications"
    return current_lane


def normalise_candidate(raw: dict[str, Any]) -> dict[str, Any] | None:
    title = clean_text(raw.get("title"))
    if not title:
        return None
    publisher = clean_text(raw.get("publisher"))
    abstract = clean_text(raw.get("abstract_or_summary"))
    url = clean_text(raw.get("official_landing_url"))
    identifier = clean_text(raw.get("identifier"))
    cid = stable_id(title, identifier if raw.get("identifier_type") == "DOI" else "", url)
    score, dimensions, reasons, decision_blob = score_candidate(title, abstract, publisher, raw.get("publication_type", ""))
    decision, rationale = decision_blob.split("||", 1)
    if raw.get("official_catalogue_record"):
        score = min(100, score + 8)
        reasons.append("official EU catalogue record (+8)")
        if len(dimensions) >= 1 and score >= 15 and decision == "DROP":
            decision = "REVIEW"
            rationale = "Official catalogue title suggests a possible scope connection; verify the issuing institution and full text."
    lane = classify_lane(publisher, title + " " + abstract, raw.get("discovery_lane", "seed_related"))
    return {
        "candidate_id": cid,
        "title": title,
        "publisher": publisher,
        "publication_date": clean_text(raw.get("publication_date")),
        "publication_type": clean_text(raw.get("publication_type")),
        "official_landing_url": url,
        "full_text_url": clean_text(raw.get("full_text_url")) or url,
        "identifier_type": clean_text(raw.get("identifier_type")),
        "identifier": identifier,
        "language": clean_text(raw.get("language")),
        "abstract_or_summary": abstract,
        "discovery_lane": lane,
        "related_seed_ids": [],
        "similarity_dimension": dimensions,
        "similarity_evidence": "; ".join(reasons),
        "eu_subject_status": "EU subject or EU-facing mechanism requires verification",
        "source_checked_at": now_iso(),
        "access_status": clean_text(raw.get("access_status")) or "metadata_only_full_text_not_checked",
        "relevance_decision": decision,
        "relevance_rationale": rationale,
        "priority_score": score,
        "priority_reasons": reasons,
        "deep_scan_status": "not_selected",
    }


def read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return default


def dedupe_key(c: dict[str, Any]) -> str:
    doi = c.get("identifier", "") if c.get("identifier_type") == "DOI" else ""
    return stable_id(c.get("title", ""), doi, c.get("official_landing_url", ""))


def load_seed_candidates() -> list[dict[str, Any]]:
    path = ROOT / "INBOX/SEEDS/SEED_URLS.csv"
    if not path.exists():
        return []
    out = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            title = clean_text(row.get("title_as_supplied"))
            if not title:
                continue
            out.append({
                "title": title, "publisher": clean_text(row.get("publisher_as_supplied")),
                "publication_date": "", "publication_type": "seed calibration anchor",
                "official_landing_url": clean_text(row.get("official_url")),
                "full_text_url": clean_text(row.get("official_url")),
                "identifier_type": "seed_id", "identifier": clean_text(row.get("seed_id")),
                "abstract_or_summary": "", "discovery_lane": "seed_related",
                "access_status": "official_record_not_yet_verified",
            })
    return out


def append_log(run_id: str, rows: list[dict[str, Any]]) -> None:
    DISCOVERY_LOG.parent.mkdir(parents=True, exist_ok=True)
    exists = DISCOVERY_LOG.exists()
    with DISCOVERY_LOG.open("a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        if not exists or DISCOVERY_LOG.stat().st_size == 0:
            writer.writerow(["run_id", "checked_at", "source_group", "query_or_route", "coverage_period", "status", "records_seen", "candidates_added", "notes"])
        for row in rows:
            writer.writerow([run_id, now_iso(), row["source"], row["query"], "not date-filtered; relevance-led search", row["status"], row["seen"], row["added"], row["notes"]])


def add_discovered_items(
    items: list[dict[str, Any]], converter, found: dict[str, dict[str, Any]],
) -> int:
    added = 0
    for item in items:
        c = normalise_candidate(converter(item))
        if not c:
            continue
        key = dedupe_key(c)
        if key not in found:
            found[key] = c
            added += 1
        else:
            current = found[key]
            # Keep the richest abstract and fill gaps from the second provider.
            if len(c.get("abstract_or_summary", "")) > len(current.get("abstract_or_summary", "")):
                current["abstract_or_summary"] = c["abstract_or_summary"]
                current["publisher"] = current.get("publisher") or c.get("publisher", "")
                current["publication_date"] = current.get("publication_date") or c.get("publication_date", "")
                current["publication_type"] = current.get("publication_type") or c.get("publication_type", "")
                current["official_landing_url"] = current.get("official_landing_url") or c.get("official_landing_url", "")
                current["full_text_url"] = current.get("full_text_url") or c.get("full_text_url", "")
                refreshed = normalise_candidate({
                    "title": current["title"], "publisher": current["publisher"],
                    "publication_date": current["publication_date"],
                    "publication_type": current["publication_type"],
                    "official_landing_url": current["official_landing_url"],
                    "full_text_url": current["full_text_url"],
                    "identifier_type": current["identifier_type"],
                    "identifier": current["identifier"],
                    "abstract_or_summary": current["abstract_or_summary"],
                    "discovery_lane": current["discovery_lane"],
                })
                if refreshed:
                    current.update(refreshed)
    return added


def adaptive_queries(found: dict[str, dict[str, Any]], already_used: set[str]) -> list[str]:
    """Build additional targeted searches from the highest-priority discoveries."""
    ranked = sorted(found.values(), key=lambda c: (-int(c.get("priority_score", 0)), c.get("candidate_id", "")))
    generated: list[str] = []
    for c in ranked[:60]:
        title = clean_text(c.get("title", ""))[:150]
        if len(title) < 18:
            continue
        publisher = clean_text(c.get("publisher", ""))
        for suffix in (
            "European strategic implications",
            "research innovation policy assessment",
            "long term scenarios and competitiveness",
        ):
            q = f"{title} {suffix}"
            if q not in already_used:
                generated.append(q)
                already_used.add(q)
        if publisher:
            q = f"{publisher} strategic foresight research innovation Europe"
            if q not in already_used:
                generated.append(q)
                already_used.add(q)
    return generated


def discover(
    min_runtime_seconds: int = DEFAULT_MIN_RUNTIME_SECONDS,
    max_runtime_seconds: int = DEFAULT_MAX_RUNTIME_SECONDS,
    page_size: int = DEFAULT_PAGE_SIZE,
    max_pages_per_query: int = DEFAULT_MAX_PAGES_PER_QUERY,
    request_interval_seconds: float = DEFAULT_REQUEST_INTERVAL_SECONDS,
) -> None:
    global DISCOVERY_DEADLINE
    started = time.monotonic()
    deadline = started + max_runtime_seconds
    DISCOVERY_DEADLINE = deadline
    run_id = "EU-DISC-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    s = session()
    pacer = RequestPacer(request_interval_seconds)
    found: dict[str, dict[str, Any]] = {}
    log_rows: list[dict[str, Any]] = []
    old_doc = read_json(CANDIDATES_PATH, {"candidates": []})
    old_candidates = {c.get("candidate_id"): c for c in old_doc.get("candidates", []) if c.get("candidate_id")}

    # Preserve seed anchors as candidates, but never grant automatic KEEP status.
    seeds = load_seed_candidates()
    seed_titles = []
    for raw in seeds:
        c = normalise_candidate(raw)
        if c:
            c["candidate_id"] = raw.get("identifier") or c["candidate_id"]
            c["seed_calibration_anchor"] = True
            c["priority_score"] = max(25, int(c.get("priority_score", 0)))
            c.setdefault("priority_reasons", []).append("seed calibration anchor (minimum priority 25)")
            c["relevance_decision"] = "REVIEW"
            c["relevance_rationale"] = "Seed calibration anchor; verify the official record and assess it by the same substantive rules as all other publications."
            found[c["candidate_id"]] = c
            if c.get("title"):
                seed_titles.append(c["title"])

    # Search the official EU catalogue by separate subject groups, not one narrow OR query.
    for index, terms in enumerate(CELLAR_QUERY_GROUPS, 1):
        if time.monotonic() >= deadline:
            break
        label = "CELLAR title search: " + ", ".join(terms[:3])
        try:
            items = fetch_cellar(s, terms, pacer)
            added = add_discovered_items(items, lambda x: x, found)
            log_rows.append({"source": "Publications Office CELLAR", "query": label, "status": "checked", "seen": len(items), "added": added, "notes": "Official catalogue title/date metadata only; full text and issuing institution require verification."})
        except Exception as exc:
            log_rows.append({"source": "Publications Office CELLAR", "query": label, "status": "unavailable", "seen": 0, "added": 0, "notes": f"{type(exc).__name__}: {str(exc)[:240]}"})

    query_queue = list(SEARCH_QUERIES)
    for title in seed_titles:
        title = clean_text(title)[:150]
        for suffix in ("related strategic foresight publications", "European research innovation implications"):
            query_queue.append(f"{title} {suffix}")
    used_queries = set(query_queue)
    query_index = 0
    provider_specs = [
        ("OpenAlex", fetch_openalex_page, openalex_candidate),
        ("Crossref", fetch_crossref_page, crossref_candidate),
    ]
    adaptive_rounds = 0
    refresh_rounds = 0
    total_records_seen = 0

    # Run a broad paginated search matrix. Each query is searched in both scholarly
    # metadata providers; each provider is followed through multiple cursor pages.
    # If the search matrix is exhausted before the configured minimum, repeat the
    # source queries as a fresh metadata refresh sweep. This keeps the requested
    # 20-minute floor meaningful without adding artificial sleep/idle time.
    while time.monotonic() < deadline:
        if query_index >= len(query_queue):
            elapsed = time.monotonic() - started
            if elapsed >= min_runtime_seconds:
                break
            extra = adaptive_queries(found, used_queries) if adaptive_rounds < 3 else []
            if extra:
                query_queue.extend(extra)
                adaptive_rounds += 1
            else:
                refresh_rounds += 1
                query_queue = list(SEARCH_QUERIES)
                query_index = 0
                adaptive_rounds = 3
                log_rows.append({
                    "source": "Discovery refresh",
                    "query": f"Repeat metadata sweep {refresh_rounds}",
                    "status": "checked",
                    "seen": 0,
                    "added": 0,
                    "notes": "The distinct query matrix was exhausted before the minimum runtime; refreshing provider results until the configured floor or hard deadline.",
                })

        query = query_queue[query_index]
        query_index += 1
        for source_name, fetcher, converter in provider_specs:
            if time.monotonic() >= deadline:
                break
            cursor = "*"
            source_seen = 0
            source_added = 0
            pages = 0
            status = "checked"
            notes = "Paginated metadata search; full-text verification not performed."
            for page_no in range(max_pages_per_query):
                if time.monotonic() >= deadline:
                    notes = f"Stopped at runtime limit after {pages} page(s)."
                    break
                try:
                    items, next_cursor = fetcher(s, query, cursor, page_size, pacer)
                    pages += 1
                    source_seen += len(items)
                    added = add_discovered_items(items, converter, found)
                    source_added += added
                    total_records_seen += len(items)
                    if len(items) < page_size or not next_cursor or next_cursor == cursor:
                        break
                    cursor = next_cursor
                except Exception as exc:
                    status = "unavailable"
                    notes = f"{type(exc).__name__}: {str(exc)[:240]}"
                    break
            log_rows.append({
                "source": source_name,
                "query": query,
                "status": status,
                "seen": source_seen,
                "added": source_added,
                "notes": f"{notes} Pages: {pages}.",
            })

    # Preserve older discoveries even if a provider does not return them on this run.
    # Refresh the records found today, but never discard manual progress or reviewer notes.
    merged: dict[str, dict[str, Any]] = dict(old_candidates)
    for c in found.values():
        cid = c["candidate_id"]
        old = old_candidates.get(cid, {})
        for field in ["deep_scan_status", "deep_scan_batch", "manual_relevance_decision", "reviewer_notes"]:
            if old.get(field) not in (None, ""):
                c[field] = old[field]
        merged[cid] = c

    candidates = sorted(merged.values(), key=lambda c: (-int(c.get("priority_score", 0)), c.get("candidate_id", "")))
    candidates = candidates[:MAX_RETAINED_CANDIDATES]
    for rank, c in enumerate(candidates, 1):
        c["priority_rank"] = rank
        c["priority_method"] = "substantive scope + analytical evidence + source quality; publication date excluded"
    CANDIDATES_PATH.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(CANDIDATES_PATH, {
        "scanner_id": "eu-strategic-publications-scanner",
        "scope_id": "eu-strategic-foresight-global-influence-ri-capability",
        "run_id": run_id,
        "ranked_by": "strategic importance estimate, not recency",
        "discovery_runtime_seconds": round(time.monotonic() - started, 1),
        "provider_requests": pacer.requests_made,
        "metadata_records_seen": total_records_seen,
        "search_routes_attempted": query_index,
        "candidates": candidates,
    })
    append_log(run_id, log_rows)
    elapsed = time.monotonic() - started
    checked = sum(x["status"] == "checked" for x in log_rows)
    print(
        f"Discovery complete: {len(candidates)} candidates retained; "
        f"{total_records_seen} metadata records seen; {checked} provider/source checks succeeded; "
        f"{pacer.requests_made} requests; {query_index} search routes; runtime {elapsed/60:.1f} minutes."
    )
    print("Priority scores do not use publication date. Full-text verification remains manual.")
    if elapsed < min_runtime_seconds:
        print(
            f"WARNING: Search routes were exhausted after {elapsed/60:.1f} minutes, "
            f"below the {min_runtime_seconds/60:.0f}-minute target; no artificial idle time was added."
        )

def atomic_write_json(path: Path, payload: Any) -> None:
    """Write JSON without leaving a partially written authoritative file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def make_results_template(manifest: dict[str, Any]) -> dict[str, Any]:
    """Create a strict, one-record-per-candidate manual review template."""
    results = []
    for job in manifest.get("jobs", []):
        results.append({
            "candidate_id": job.get("candidate_id", ""),
            "status": "not_started",
            "decision": "",
            "decision_reason": "",
            "source_verification": {
                "identity_verified": False,
                "title_verified": False,
                "publisher_verified": False,
                "publication_date_verified": False,
                "identifier_verified": False,
                "official_source_url": job.get("official_landing_url", ""),
                "full_text_access": "unavailable",
                "edition_or_version": "",
            },
            "analysis": {
                "executive_summary": "",
                "scope_fit": "",
                "similarity_to_seeds": "",
                "strategic_relevance": "",
                "methodology": "",
                "main_findings": [],
                "limitations": "",
                "implications_for_eu": "",
                "confidence": "low",
            },
            "review_notes": "",
        })
    return {
        "schema_version": 1,
        "scanner_id": manifest.get("scanner_id", "eu-strategic-publications-scanner"),
        "scope_id": manifest.get("scope_id", "eu-strategic-foresight-global-influence-ri-capability"),
        "run_id": manifest.get("run_id", ""),
        "submitted_at": "",
        "reviewer": "",
        "results": results,
    }


def _nonempty_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be a non-empty string.")
    return value.strip()


def _is_http_url(value: str) -> bool:
    from urllib.parse import urlparse
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def validate_results_payload(payload: Any, manifest: dict[str, Any], candidates_doc: dict[str, Any], ledger: dict[str, Any]) -> list[dict[str, Any]]:
    """Validate the complete submission before changing any repository data."""
    if not isinstance(payload, dict):
        raise ValueError("The submitted JSON root must be an object.")
    if payload.get("schema_version") != 1:
        raise ValueError("Unsupported or missing schema_version; expected 1.")
    if payload.get("scanner_id") != manifest.get("scanner_id"):
        raise ValueError("scanner_id does not match the active Deep Scan manifest.")
    if payload.get("scope_id") != manifest.get("scope_id"):
        raise ValueError("scope_id does not match the active Deep Scan manifest.")
    run_id = _nonempty_text(payload.get("run_id"), "run_id")
    if run_id != manifest.get("run_id"):
        raise ValueError(f"run_id mismatch: submission is {run_id}, active batch is {manifest.get('run_id')}.")

    jobs = manifest.get("jobs", [])
    expected_ids = [str(job.get("candidate_id", "")) for job in jobs]
    if not expected_ids or any(not item for item in expected_ids):
        raise ValueError("The active manifest has no valid candidate IDs.")
    if len(expected_ids) != len(set(expected_ids)):
        raise ValueError("The active manifest contains duplicate candidate IDs.")

    submitted = payload.get("results")
    if not isinstance(submitted, list):
        raise ValueError("results must be a JSON array.")
    by_id: dict[str, dict[str, Any]] = {}
    for item in submitted:
        if not isinstance(item, dict):
            raise ValueError("Every results entry must be an object.")
        candidate_id = _nonempty_text(item.get("candidate_id"), "results[].candidate_id")
        if candidate_id in by_id:
            raise ValueError(f"Duplicate result for candidate {candidate_id}.")
        by_id[candidate_id] = item

    missing = sorted(set(expected_ids) - set(by_id))
    unexpected = sorted(set(by_id) - set(expected_ids))
    if missing or unexpected:
        details = []
        if missing:
            details.append("missing candidate IDs: " + ", ".join(missing[:10]))
        if unexpected:
            details.append("IDs not in active batch: " + ", ".join(unexpected[:10]))
        raise ValueError("Submission must contain exactly one result for every active batch item (" + "; ".join(details) + ").")

    candidate_ids = {str(c.get("candidate_id", "")) for c in candidates_doc.get("candidates", [])}
    absent_candidates = sorted(set(expected_ids) - candidate_ids)
    if absent_candidates:
        raise ValueError("Candidate records missing from CANDIDATES.json: " + ", ".join(absent_candidates[:10]))

    existing_results = ledger.get("results", [])
    if not isinstance(existing_results, list):
        raise ValueError("The existing results ledger is malformed: results must be an array.")
    already_done = {str(x.get("candidate_id")) for x in existing_results if isinstance(x, dict) and x.get("candidate_id")}
    duplicates = sorted(set(expected_ids) & already_done)
    if duplicates:
        raise ValueError("These candidates already have imported results; refusing to overwrite the audit trail: " + ", ".join(duplicates[:10]))

    valid_access = {"full_text", "abstract_only", "metadata_only", "unavailable"}
    valid_decisions = {"KEEP", "REVIEW", "DROP"}
    valid_confidence = {"high", "medium", "low"}
    for candidate_id in expected_ids:
        item = by_id[candidate_id]
        if item.get("status") != "completed":
            raise ValueError(f"{candidate_id}: status must be 'completed'. For inaccessible sources, complete the assessment as REVIEW and explain the limitation.")
        decision = item.get("decision")
        if decision not in valid_decisions:
            raise ValueError(f"{candidate_id}: decision must be KEEP, REVIEW or DROP.")
        reason = _nonempty_text(item.get("decision_reason"), f"{candidate_id}.decision_reason")
        if decision in {"REVIEW", "DROP"} and not reason:
            raise ValueError(f"{candidate_id}: REVIEW and DROP require a specific decision_reason.")

        source = item.get("source_verification")
        if not isinstance(source, dict):
            raise ValueError(f"{candidate_id}: source_verification must be an object.")
        for field in ("identity_verified", "title_verified", "publisher_verified", "publication_date_verified", "identifier_verified"):
            if not isinstance(source.get(field), bool):
                raise ValueError(f"{candidate_id}: source_verification.{field} must be true or false.")
        access = source.get("full_text_access")
        if access not in valid_access:
            raise ValueError(f"{candidate_id}: full_text_access must be one of {', '.join(sorted(valid_access))}.")
        official_url = source.get("official_source_url")
        if not isinstance(official_url, str) or not official_url.strip():
            job = next(j for j in jobs if j.get("candidate_id") == candidate_id)
            official_url = job.get("official_landing_url") or job.get("full_text_url") or ""
            source["official_source_url"] = official_url
        if not _is_http_url(str(official_url)):
            raise ValueError(f"{candidate_id}: official_source_url must be a valid HTTP(S) URL (use the candidate's official record if the full text is unavailable).")

        analysis = item.get("analysis")
        if not isinstance(analysis, dict):
            raise ValueError(f"{candidate_id}: analysis must be an object.")
        for field in ("executive_summary", "scope_fit", "similarity_to_seeds", "strategic_relevance", "methodology", "limitations", "implications_for_eu"):
            _nonempty_text(analysis.get(field), f"{candidate_id}.analysis.{field}")
        if analysis.get("confidence") not in valid_confidence:
            raise ValueError(f"{candidate_id}: analysis.confidence must be high, medium or low.")
        findings = analysis.get("main_findings")
        if not isinstance(findings, list):
            raise ValueError(f"{candidate_id}: analysis.main_findings must be an array.")
        if access == "full_text" and not findings:
            raise ValueError(f"{candidate_id}: at least one evidence-based main finding is required when full text was accessed.")
        for index, finding in enumerate(findings, 1):
            if not isinstance(finding, dict):
                raise ValueError(f"{candidate_id}: main_findings item {index} must be an object.")
            for field in ("finding", "evidence", "page_or_section"):
                _nonempty_text(finding.get(field), f"{candidate_id}.analysis.main_findings[{index}].{field}")

        if decision == "KEEP":
            required_identity = all(source.get(field) is True for field in ("identity_verified", "title_verified", "publisher_verified", "publication_date_verified"))
            if not required_identity or access != "full_text" or not findings:
                raise ValueError(f"{candidate_id}: KEEP requires verified identity/title/publisher/date, full-text access and at least one page/section-supported finding.")

        # Normalise the source record after validation; this is also what is stored in the ledger.
        item["decision_reason"] = reason
        item["source_verification"] = source

    return [by_id[candidate_id] for candidate_id in expected_ids]


def completed_ids() -> set[str]:
    doc = read_json(RESULTS_PATH, {"results": []})
    ids = set()
    for item in doc.get("results", []):
        if item.get("candidate_id") and str(item.get("status", "completed")).lower() not in {"pending", "incomplete", "not_started"}:
            ids.add(item["candidate_id"])
    return ids


def import_deep_scan_results() -> None:
    """Import one completed batch submission, update candidates and archive the upload."""
    pending_files = sorted(RESULTS_INBOX_DIR.glob("*.json")) if RESULTS_INBOX_DIR.exists() else []
    if not pending_files:
        # A successful import removes the incoming JSON. GitHub may trigger this
        # workflow again for that deletion, and a manual dispatch may be empty.
        # Treat both as a successful no-op rather than a red workflow run.
        print(f"No incoming results JSON in {RESULTS_INBOX_DIR.as_posix()}; nothing to import.")
        return
    if len(pending_files) != 1:
        raise SystemExit(f"Found {len(pending_files)} incoming JSON files. Import one active batch at a time; leave only one file in {RESULTS_INBOX_DIR.as_posix()}/.")

    incoming_path = pending_files[0]
    try:
        payload = json.loads(incoming_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SystemExit(f"Cannot read incoming results JSON {incoming_path.name}: {exc}") from exc

    manifest = read_json(MANIFEST_PATH, None)
    if not isinstance(manifest, dict) or not manifest.get("jobs"):
        raise SystemExit("No active Deep Scan manifest found. Prepare a batch before importing results.")
    candidates_doc = read_json(CANDIDATES_PATH, None)
    if not isinstance(candidates_doc, dict) or not isinstance(candidates_doc.get("candidates"), list):
        raise SystemExit("CANDIDATES.json is missing or malformed.")
    if RESULTS_PATH.exists():
        try:
            ledger = json.loads(RESULTS_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise SystemExit(f"The existing results ledger cannot be read; refusing to overwrite it: {exc}") from exc
    else:
        ledger = {
            "schema_version": 1,
            "scanner_id": manifest.get("scanner_id"),
            "scope_id": manifest.get("scope_id"),
            "results": [],
            "batches": [],
        }
    if not isinstance(ledger, dict):
        raise SystemExit("The existing results ledger is malformed; refusing to overwrite it.")
    # Migrate the original minimal {"results": [...]} ledger format in place,
    # while refusing any explicit scanner/scope mismatch.
    if ledger.get("scanner_id") not in (None, manifest.get("scanner_id")) or ledger.get("scope_id") not in (None, manifest.get("scope_id")):
        raise SystemExit("The existing results ledger belongs to a different scanner/scope; refusing to overwrite it.")
    if not isinstance(ledger.get("results", []), list) or not isinstance(ledger.get("batches", []), list):
        raise SystemExit("The existing results ledger has malformed results/batches arrays; refusing to overwrite it.")
    ledger.setdefault("scanner_id", manifest.get("scanner_id"))
    ledger.setdefault("scope_id", manifest.get("scope_id"))

    try:
        validated_results = validate_results_payload(payload, manifest, candidates_doc, ledger)
    except ValueError as exc:
        raise SystemExit(f"Deep Scan results validation failed: {exc}") from exc

    imported_at = now_iso()
    run_id = str(manifest["run_id"])
    reviewer = str(payload.get("reviewer", "")).strip()
    submitted_at = str(payload.get("submitted_at", "")).strip()
    candidate_by_id = {str(c.get("candidate_id")): c for c in candidates_doc["candidates"]}
    imported_records = []
    for item in validated_results:
        record = dict(item)
        record.update({
            "run_id": run_id,
            "reviewer": reviewer,
            "submitted_at": submitted_at,
            "imported_at": imported_at,
        })
        imported_records.append(record)
        candidate = candidate_by_id[str(item["candidate_id"])]
        candidate["deep_scan_status"] = "completed"
        candidate["deep_scan_batch"] = run_id
        candidate["deep_scan_decision"] = item["decision"]
        candidate["deep_scan_decision_reason"] = item["decision_reason"]
        candidate["deep_scan_completed_at"] = imported_at
        candidate["deep_scan_access_status"] = item["source_verification"]["full_text_access"]
        candidate["deep_scan_source_url"] = item["source_verification"]["official_source_url"]
        candidate["deep_scan_summary"] = item["analysis"]["executive_summary"]
        candidate["deep_scan_confidence"] = item["analysis"]["confidence"]

    ledger.setdefault("schema_version", 1)
    ledger.setdefault("results", [])
    ledger.setdefault("batches", [])
    ledger["results"].extend(imported_records)
    ledger["batches"].append({
        "run_id": run_id,
        "imported_at": imported_at,
        "submitted_at": submitted_at,
        "reviewer": reviewer,
        "source_file": incoming_path.name,
        "result_count": len(imported_records),
    })

    for job in manifest.get("jobs", []):
        result = next(item for item in validated_results if item["candidate_id"] == job["candidate_id"])
        job["deep_scan_status"] = "completed"
        job["deep_scan_decision"] = result["decision"]
    manifest["results_imported_at"] = imported_at
    manifest["results_import_file"] = incoming_path.name

    RESULTS_ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    safe_run_id = re.sub(r"[^A-Za-z0-9._-]+", "_", run_id)
    archived_upload = RESULTS_ARCHIVE_DIR / f"DEEP_SCAN_RESULTS_{safe_run_id}.json"
    if archived_upload.exists():
        raise SystemExit(f"An archived results submission already exists for {run_id}; refusing to overwrite it.")

    # Validate everything first, then write authoritative records and move the original submission.
    atomic_write_json(CANDIDATES_PATH, candidates_doc)
    atomic_write_json(RESULTS_PATH, ledger)
    atomic_write_json(MANIFEST_PATH, manifest)
    shutil.move(str(incoming_path), str(archived_upload))

    decisions = {decision: sum(1 for item in validated_results if item["decision"] == decision) for decision in ("KEEP", "REVIEW", "DROP")}
    print(f"Imported {len(imported_records)} completed Deep Scan results for {run_id}.")
    print(f"Decisions: KEEP {decisions['KEEP']}, REVIEW {decisions['REVIEW']}, DROP {decisions['DROP']}.")
    print(f"Updated {CANDIDATES_PATH.as_posix()} and {RESULTS_PATH.as_posix()}.")
    print(f"Archived the submitted JSON at {archived_upload.as_posix()}.")
    print("The active batch is complete; prepare the next batch when ready.")

def archive_previous_batch() -> set[str]:
    """Archive the previous manifest only after every item has a result record."""
    already_selected: set[str] = set()
    previous = read_json(MANIFEST_PATH, {})
    jobs = previous.get("jobs", []) if isinstance(previous, dict) else []
    if jobs:
        done = completed_ids()
        pending = [j.get("candidate_id") for j in jobs if j.get("candidate_id") not in done]
        if pending:
            raise SystemExit(
                f"The current batch still has {len(pending)} unfinished item(s). Complete/update "
                "INBOX/RESULTS/DEEP_SCAN_RESULTS.json before preparing the next batch."
            )
        ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
        batch_id = previous.get("run_id", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        archived = ARCHIVE_DIR / f"DEEP_SCAN_MANIFEST_{batch_id}.json"
        shutil.move(str(MANIFEST_PATH), str(archived))
        already_selected.update(j.get("candidate_id") for j in jobs if j.get("candidate_id"))
    if ARCHIVE_DIR.exists():
        for path in ARCHIVE_DIR.glob("DEEP_SCAN_MANIFEST_*.json"):
            doc = read_json(path, {})
            already_selected.update(j.get("candidate_id") for j in doc.get("jobs", []) if j.get("candidate_id"))
    already_selected.update(completed_ids())
    return already_selected


def prepare_deep_scan(batch_size: int) -> None:
    if not 1 <= batch_size <= 30:
        raise SystemExit("batch-size must be between 1 and 30.")
    doc = read_json(CANDIDATES_PATH, {})
    candidates = doc.get("candidates", [])
    if not candidates:
        raise SystemExit("No candidate pool found. Run the daily discovery first.")
    excluded = archive_previous_batch()
    eligible = [c for c in candidates if c.get("candidate_id") not in excluded
                and c.get("relevance_decision") in {"KEEP", "REVIEW"}
                and int(c.get("priority_score", 0)) >= 15]
    eligible.sort(key=lambda c: (-int(c.get("priority_score", 0)), c.get("candidate_id", "")))
    chosen = eligible[:batch_size]
    if not chosen:
        raise SystemExit("No unscanned KEEP/REVIEW candidates remain above the priority threshold of 15.")

    run_id = "EU-DEEP-" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    jobs = []
    lines = ["# Next manual Deep Scan batch", "", f"Run: `{run_id}`", "", "Ranked by substantive strategic importance, not publication date.", ""]
    for rank, c in enumerate(chosen, 1):
        c["deep_scan_status"] = "selected_for_manual_deep_scan"
        c["deep_scan_batch"] = run_id
        jobs.append({
            "candidate_id": c["candidate_id"],
            "batch_rank": rank,
            "priority_score": c.get("priority_score", 0),
            "priority_reasons": c.get("priority_reasons", []),
            "title": c.get("title", ""),
            "publisher": c.get("publisher", ""),
            "publication_date": c.get("publication_date", ""),
            "publication_type": c.get("publication_type", ""),
            "official_landing_url": c.get("official_landing_url", ""),
            "full_text_url": c.get("full_text_url", ""),
            "identifier_type": c.get("identifier_type", ""),
            "identifier": c.get("identifier", ""),
            "abstract_or_summary": c.get("abstract_or_summary", ""),
            "similarity_dimensions": c.get("similarity_dimension", []),
            "selection_note": "Priority-ranked metadata lead; verify identity and read the full text manually.",
            "deep_scan_status": "pending_manual_scan",
        })
        lines += [f"## {rank}. {c.get('title','Untitled')}", "",
                  f"- Candidate: `{c['candidate_id']}` | Priority score: **{c.get('priority_score', 0)}/100** | Decision: {c.get('relevance_decision')}",
                  f"- Publisher: {c.get('publisher') or 'Not available'} | Date: {c.get('publication_date') or 'Not available'}",
                  f"- Official record: {c.get('official_landing_url') or 'Not available'}",
                  f"- Full text: {c.get('full_text_url') or 'Not available'}",
                  f"- Why prioritised: {'; '.join(c.get('priority_reasons', [])) or 'Scope match requires review'}", ""]

    # Persist updated candidate status/ranks.
    atomic_write_json(CANDIDATES_PATH, doc)
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    manifest = {
        "scanner_id": "eu-strategic-publications-scanner",
        "scope_id": "eu-strategic-foresight-global-influence-ri-capability",
        "run_id": run_id,
        "selection_method": "Top priority scores among unscanned KEEP/REVIEW candidates; publication date is not a scoring input.",
        "batch_size_requested": batch_size,
        "jobs": jobs,
        "_guidance": "Metadata-ranked queue only. Verify each official record and read the original full text during manual Deep Scan.",
    }
    atomic_write_json(MANIFEST_PATH, manifest)
    atomic_write_json(RESULTS_TEMPLATE_PATH, make_results_template(manifest))
    QUEUE_MD.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    print(f"Prepared {len(jobs)} high-priority candidates for manual Deep Scan ({run_id}).")
    print("The next batch will exclude these IDs after results are recorded in INBOX/RESULTS/DEEP_SCAN_RESULTS.json.")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    d = sub.add_parser("discover", help="Run paginated metadata discovery and importance ranking")
    d.add_argument("--min-runtime-seconds", type=int, default=DEFAULT_MIN_RUNTIME_SECONDS)
    d.add_argument("--max-runtime-seconds", type=int, default=DEFAULT_MAX_RUNTIME_SECONDS)
    d.add_argument("--page-size", type=int, default=DEFAULT_PAGE_SIZE)
    d.add_argument("--max-pages-per-query", type=int, default=DEFAULT_MAX_PAGES_PER_QUERY)
    d.add_argument("--request-interval-seconds", type=float, default=DEFAULT_REQUEST_INTERVAL_SECONDS)
    p = sub.add_parser("prepare-deep-scan", help="Prepare the next manual Deep Scan batch")
    p.add_argument("--batch-size", type=int, default=30)
    sub.add_parser("import-deep-scan-results", help="Validate and import one completed manual Deep Scan batch")
    args = parser.parse_args()
    if args.command == "discover":
        if args.min_runtime_seconds < 0 or args.max_runtime_seconds <= 0 or args.min_runtime_seconds > args.max_runtime_seconds:
            parser.error("runtime must satisfy 0 <= min-runtime-seconds <= max-runtime-seconds")
        if not 1 <= args.page_size <= 100:
            parser.error("page-size must be between 1 and 100")
        if not 1 <= args.max_pages_per_query <= 20:
            parser.error("max-pages-per-query must be between 1 and 20")
        discover(args.min_runtime_seconds, args.max_runtime_seconds, args.page_size,
                 args.max_pages_per_query, args.request_interval_seconds)
    elif args.command == "prepare-deep-scan":
        prepare_deep_scan(args.batch_size)
    else:
        import_deep_scan_results()


if __name__ == "__main__":
    main()
