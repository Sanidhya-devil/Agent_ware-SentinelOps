"""Semantic Scholar Graph API client with optional API key and title search."""

import os
import urllib.parse
from typing import Optional
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from scholarguard.verify.matcher import calculate_title_similarity


S2_BASE_URL = "https://api.semanticscholar.org/graph/v1/paper"


class SemanticScholarClient:
    """Interface to Semantic Scholar Graph API for scholarly paper validation."""

    def __init__(self, api_key_env: str = "S2_API_KEY", timeout: float = 8.0):
        self.timeout = timeout
        api_key = os.getenv(api_key_env)
        self.headers = {"x-api-key": api_key} if api_key else {}

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.ConnectTimeout, httpx.ReadTimeout)),
        reraise=True,
    )
    def lookup_identifier(self, identifier: str) -> Optional[dict]:
        """Fetch paper metadata by identifier (e.g. 'DOI:10.xxx', 'ARXIV:2106.xxx', or S2 ID)."""
        encoded_id = urllib.parse.quote(identifier, safe=":")
        url = f"{S2_BASE_URL}/{encoded_id}"
        params = {"fields": "title,authors,year,externalIds"}
        with httpx.Client(timeout=self.timeout, headers=self.headers) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 200:
                data = resp.json()
                ext_ids = data.get("externalIds") or {}
                return {
                    "doi": ext_ids.get("DOI"),
                    "arxiv_id": ext_ids.get("ArXiv"),
                    "title": data.get("title", ""),
                    "authors": [a.get("name", "") for a in data.get("authors", [])],
                    "year": data.get("year"),
                }
            elif resp.status_code == 404:
                return None
            elif resp.status_code == 429:
                raise httpx.HTTPStatusError("Rate limited by Semantic Scholar", request=resp.request, response=resp)
        return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.ConnectTimeout, httpx.ReadTimeout)),
        reraise=True,
    )
    def search_title(self, title: str) -> Optional[dict]:
        """Query paper by title."""
        url = f"{S2_BASE_URL}/search"
        params = {"query": title, "limit": 3, "fields": "title,authors,year,externalIds"}
        with httpx.Client(timeout=self.timeout, headers=self.headers) as client:
            resp = client.get(url, params=params)
            if resp.status_code == 200:
                items = resp.json().get("data", [])
                if not items:
                    return None
                best_item = None
                best_sim = 0.0
                for item in items:
                    t = item.get("title", "")
                    sim = calculate_title_similarity(t, title)
                    if sim > best_sim:
                        best_sim = sim
                        best_item = item
                if best_item and best_sim >= 0.75:
                    ext_ids = best_item.get("externalIds") or {}
                    return {
                        "doi": ext_ids.get("DOI"),
                        "arxiv_id": ext_ids.get("ArXiv"),
                        "title": best_item.get("title", ""),
                        "similarity": best_sim,
                        "year": best_item.get("year"),
                    }
            elif resp.status_code == 429:
                raise httpx.HTTPStatusError("Rate limited by Semantic Scholar", request=resp.request, response=resp)
        return None
