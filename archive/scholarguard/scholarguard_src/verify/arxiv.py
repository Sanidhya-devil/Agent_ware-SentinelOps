"""arXiv Atom API client for preprint metadata verification."""

import xml.etree.ElementTree as ET
from typing import Optional
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from scholarguard.verify.matcher import calculate_title_similarity


ARXIV_API_URL = "https://export.arxiv.org/api/query"
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom"}


class ArxivClient:
    """Client for querying the official arXiv API."""

    def __init__(self, timeout: float = 8.0):
        self.timeout = timeout

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=4),
        retry=retry_if_exception_type((httpx.ConnectTimeout, httpx.ReadTimeout)),
        reraise=True,
    )
    def lookup_arxiv_id(self, arxiv_id: str) -> Optional[dict]:
        """Lookup preprint metadata by arXiv ID."""
        clean_id = arxiv_id.lower().replace("arxiv:", "").strip()
        params = {"id_list": clean_id, "max_results": 1}
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.get(ARXIV_API_URL, params=params)
            if resp.status_code == 200:
                root = ET.fromstring(resp.text)
                entry = root.find("atom:entry", ATOM_NS)
                if entry is None:
                    return None
                
                title_elem = entry.find("atom:title", ATOM_NS)
                title = title_elem.text.strip().replace("\n", " ") if title_elem is not None and title_elem.text else ""
                
                # Check for "Error" response in entry title
                if title.lower() == "error":
                    return None

                authors = [
                    a.find("atom:name", ATOM_NS).text.strip()
                    for a in entry.findall("atom:author", ATOM_NS)
                    if a.find("atom:name", ATOM_NS) is not None and a.find("atom:name", ATOM_NS).text
                ]
                
                published_elem = entry.find("atom:published", ATOM_NS)
                year = int(published_elem.text[:4]) if published_elem is not None and published_elem.text else None
                
                doi_elem = entry.find("atom:link[@title='doi']", ATOM_NS)
                doi = doi_elem.attrib.get("href") if doi_elem is not None else None

                return {
                    "arxiv_id": clean_id,
                    "title": title,
                    "authors": authors,
                    "year": year,
                    "doi": doi,
                }
            elif resp.status_code == 429:
                raise httpx.HTTPStatusError("Rate limited by arXiv", request=resp.request, response=resp)
        return None
