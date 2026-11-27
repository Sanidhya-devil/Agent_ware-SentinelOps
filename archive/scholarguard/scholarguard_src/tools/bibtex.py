"""BibTeX export tool maintaining validated bibliographic records in workspace/output/."""

import re
from pathlib import Path
from scholarguard.schema import ExtractedPaper


class BibtexTool:
    """Exports validated paper records to standard .bib format."""

    def __init__(self, output_dir: str = "workspace/output"):
        self.output_dir = Path(output_dir).resolve()
        self.bibtex_dir = self.output_dir / "bibtex"
        self.bibtex_dir.mkdir(parents=True, exist_ok=True)
        self.bib_file = (self.bibtex_dir / "library.bib").resolve()
        self.bib_file.relative_to(self.output_dir)  # Defense in depth check

    @staticmethod
    def generate_cite_key(paper: ExtractedPaper, paper_id: str) -> str:
        """Create a clean cite key like 'Vaswani2017Attention'."""
        author = "Anon"
        if paper.authors:
            first_author = paper.authors[0].split()[-1]
            author = re.sub(r"[^\w]", "", first_author)
        year = str(paper.year or 2026)
        title_word = "Paper"
        words = [w for w in re.sub(r"[^\w\s]", "", paper.title).split() if len(w) > 3]
        if words:
            title_word = words[0].capitalize()
        return f"{author}{year}{title_word}_{paper_id}"

    def append_paper(self, paper_id: str, paper: ExtractedPaper) -> None:
        """Append a validated paper entry to library.bib."""
        cite_key = self.generate_cite_key(paper, paper_id)
        authors_bib = " and ".join(paper.authors) if paper.authors else "Unknown"
        
        entry = (
            f"@article{{{cite_key},\n"
            f"  title = {{{paper.title}}},\n"
            f"  author = {{{authors_bib}}},\n"
            f"  year = {{{paper.year or ''}}},\n"
            f"  doi = {{{paper.doi or ''}}},\n"
            f"  eprint = {{{paper.arxiv_id or ''}}},\n"
            f"  note = {{Verified by ScholarGuard - SHA256: {paper.source_sha256[:12]}}}\n"
            f"}}\n\n"
        )
        
        with open(self.bib_file, "a", encoding="utf-8") as f:
            f.write(entry)
