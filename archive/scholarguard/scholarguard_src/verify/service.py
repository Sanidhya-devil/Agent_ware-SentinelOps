"""Unified citation verification service coordinating CrossRef, Semantic Scholar, and arXiv."""

import logging
from typing import Optional
import httpx
from scholarguard.config import Settings
from scholarguard.schema import ExtractedReference, VerificationResult, VerifyStatus
from scholarguard.verify.crossref import CrossRefClient
from scholarguard.verify.semantic_scholar import SemanticScholarClient
from scholarguard.verify.arxiv import ArxivClient
from scholarguard.verify.matcher import calculate_title_similarity

logger = logging.getLogger(__name__)


class CitationVerifier:
    """Verifies references against scholarly APIs with fuzzy matching and error handling."""

    def __init__(self, settings: Settings):
        self.crossref = CrossRefClient(mailto=settings.apis.crossref_mailto)
        self.s2 = SemanticScholarClient(api_key_env=settings.apis.semantic_scholar_key_env)
        self.arxiv = ArxivClient()

    def verify_reference(self, ref: ExtractedReference) -> VerificationResult:
        """Verify a single reference across scholarly databases."""
        # 1. Verification via DOI
        if ref.doi:
            try:
                cr_data = self.crossref.lookup_doi(ref.doi)
                if cr_data:
                    sim = calculate_title_similarity(cr_data.get("title"), ref.title or ref.raw_citation)
                    if sim >= 0.70:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.verified,
                            source="crossref",
                            matched_doi=cr_data.get("doi"),
                            title_similarity=sim,
                            detail=f"Matched via CrossRef DOI (sim={sim})",
                        )
                    else:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.mismatch,
                            source="crossref",
                            matched_doi=cr_data.get("doi"),
                            title_similarity=sim,
                            detail=f"DOI title mismatch: '{cr_data.get('title')[:60]}' vs '{ref.title or ''}'",
                        )
            except Exception as e:
                logger.warning(f"CrossRef error for DOI {ref.doi}: {e}")

            # Fallback to Semantic Scholar for DOI
            try:
                s2_data = self.s2.lookup_identifier(f"DOI:{ref.doi}")
                if s2_data:
                    sim = calculate_title_similarity(s2_data.get("title"), ref.title or ref.raw_citation)
                    if sim >= 0.70:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.verified,
                            source="semantic_scholar",
                            matched_doi=ref.doi,
                            title_similarity=sim,
                            detail=f"Matched via S2 DOI (sim={sim})",
                        )
                    else:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.mismatch,
                            source="semantic_scholar",
                            matched_doi=ref.doi,
                            title_similarity=sim,
                            detail="S2 title mismatch with DOI",
                        )
            except Exception as e:
                logger.warning(f"S2 error for DOI {ref.doi}: {e}")

        # 2. Verification via arXiv ID
        if ref.arxiv_id:
            try:
                ax_data = self.arxiv.lookup_arxiv_id(ref.arxiv_id)
                if ax_data:
                    sim = calculate_title_similarity(ax_data.get("title"), ref.title or ref.raw_citation)
                    if sim >= 0.70:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.verified,
                            source="arxiv",
                            matched_doi=ax_data.get("doi"),
                            title_similarity=sim,
                            detail=f"Matched via arXiv ID {ref.arxiv_id}",
                        )
                    else:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.mismatch,
                            source="arxiv",
                            title_similarity=sim,
                            detail=f"arXiv ID title mismatch (sim={sim})",
                        )
            except Exception as e:
                logger.warning(f"arXiv error for {ref.arxiv_id}: {e}")

        # 3. Verification via Title Search
        search_title_str = ref.title or (ref.raw_citation[:100] if len(ref.raw_citation) > 20 else None)
        if search_title_str:
            try:
                s2_title_match = self.s2.search_title(search_title_str)
                if s2_title_match:
                    sim = s2_title_match.get("similarity", 0.0)
                    if sim >= 0.85:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.verified,
                            source="semantic_scholar",
                            matched_doi=s2_title_match.get("doi"),
                            title_similarity=sim,
                            detail="Verified via S2 title search",
                        )
                    elif sim >= 0.65:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.suspicious,
                            source="semantic_scholar",
                            title_similarity=sim,
                            detail="Low confidence title match on S2",
                        )
            except Exception as e:
                logger.warning(f"S2 title search error: {e}")

            try:
                cr_title_match = self.crossref.search_title(search_title_str)
                if cr_title_match:
                    sim = cr_title_match.get("similarity", 0.0)
                    if sim >= 0.85:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.verified,
                            source="crossref",
                            matched_doi=cr_title_match.get("doi"),
                            title_similarity=sim,
                            detail="Verified via CrossRef title search",
                        )
                    elif sim >= 0.65:
                        return VerificationResult(
                            ref_id=ref.ref_id,
                            status=VerifyStatus.suspicious,
                            source="crossref",
                            title_similarity=sim,
                            detail="Low confidence title match on CrossRef",
                        )
            except Exception as e:
                logger.warning(f"CrossRef title search error: {e}")

        # 4. If an identifier was provided but lookup threw network errors
        # Note: Invariant 12: api_error is never verified
        return VerificationResult(
            ref_id=ref.ref_id,
            status=VerifyStatus.not_found,
            source="none",
            detail="No matching record in CrossRef, Semantic Scholar, or arXiv",
        )

    def verify_all(self, references: list[ExtractedReference]) -> list[VerificationResult]:
        """Verify a batch of references sequentially."""
        return [self.verify_reference(ref) for ref in references]
