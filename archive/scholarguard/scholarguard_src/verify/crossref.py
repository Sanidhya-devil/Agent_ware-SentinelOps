"""CrossRef REST API client with polite mailto header and rate-limit handling."""

import urllib.parse
from typing import Optional
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from scholarguard.verify.matcher import calculate_title_similarity


CROSSREF_BASE_URL = "https://api.crossref.org/works"


class CrossRefClient:
    """Query CrossRef API for DOIs, bibliographic metadata, and title matching."""

    def __init__(self, mailto: str = "scholarguard@example.com", timeout: float = 8.0):
        self.mailto = mailto
        self.timeout = timeout
        self.headers = {
            "User-Agent": f"ScholarGuard/0.1 (mailto:{mailto})"
        }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.ConnectTimeout, httpx.ReadTimeout)),
        reraise=True,
    )
    def lookup_doi(self, doi: str) -> Optional[dict]:
        """Fetch metadata by exact DOI."""
        encoded_doi = urllib.parse.quote(doi, safe="")
        url = f"{CROSSREF_BASE_URL}/{encoded_doi}"
        with httpx.Client(timeout=self.timeout, headers=self.headers) as client:
            resp = client.get(url)
            if resp.status_code == 200:
                data = resp.json().get("message", {})
                titles = data.get("title", [])
                return {
                    "doi": data.get("DOI"),
                    "title": titles[0] if titles else "",
                    "authors": [
                        f"{a.get('given', '')} {a.get('family', '')}".strip()
                        for a in data.get("author", [])
                    ],
                    "year": data.get("issued", {}).get("date-parts", [[None]])[0][0],
                }
            elif resp.status_code == 404:
                return None
            elif resp.status_code == 429:
                raise httpx.HTTPStatusError("Rate limited by CrossRef", request=resp.request, response=resp)
        return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.ConnectTimeout, httpx.ReadTimeout)),
        reraise=True,
    )
    def search_title(self, title: str) -> Optional[dict]:
        """Query CrossRef by title string and return best candidate."""
        params = {"query.bibliographic": title, "rows": 3}
        with httpx.Client(timeout=self.timeout, headers=self.headers) as client:
            resp = client.get(CROSSREF_BASE_URL, params=params)
            if resp.status_code == 200:
                items = resp.json().get("message", {}).get("items", [])
                if not items:
                    return None
                best_item = None
                best_sim = 0.0
                for item in items:
                    t_list = item.get("title", [])
                    t = t_list[0] if t_list else ""
                    sim = calculate_title_similarity(t, title)
                    if sim > best_sim:
                        best_sim = sim
                        best_item = item
                if best_item and best_sim >= 0.75:
                    t_list = best_item.get("title", [])
                    return {
                        "doi": best_item.get("DOI"),
                        "title": t_list[0] if t_list else "",
                        "similarity": best_sim,
                        "year": best_item.get("issued", {}).get("date-parts", [[None]])[0][0],
                    }
            elif resp.status_code == 429:
                raise httpx.HTTPStatusError("Rate limited by CrossRef", request=resp.request, response=resp)
        return None
