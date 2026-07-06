"""
rke/ingestion/parser.py
================───────
PDF parsing engine. Extracts text from academic papers.
Supports layout-aware text extraction and section header detection.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional
import pydantic

logger = logging.getLogger(__name__)


class ParsedSection(pydantic.BaseModel):
    title: str
    content: str
    page_start: int
    page_end: int


class ParsedPaper(pydantic.BaseModel):
    hash_id: str
    file_path: str
    title: Optional[str] = None
    abstract: Optional[str] = None
    full_text: str
    sections: List[ParsedSection] = []


class PDFParser:
    """PDF Parsing service utilizing PyMuPDF (fitz) or pdfplumber."""

    def __init__(self) -> None:
        pass

    def parse(self, pdf_path: Path, hash_id: str) -> ParsedPaper:
        """
        Parse the PDF at pdf_path into a ParsedPaper structure.
        """
        logger.info(f"Parsing PDF: {pdf_path.name}")
        
        # Try PyMuPDF first as it is extremely fast and reliable
        try:
            import fitz  # PyMuPDF
            return self._parse_with_fitz(pdf_path, hash_id)
        except ImportError:
            logger.warning("PyMuPDF not installed, falling back to pdfplumber")
            return self._parse_with_pdfplumber(pdf_path, hash_id)

    def _parse_with_fitz(self, pdf_path: Path, hash_id: str) -> ParsedPaper:
        import fitz
        
        doc = fitz.open(pdf_path)
        full_text_list = []
        sections: Dict[str, List[str]] = {}
        current_section = "Abstract"
        sections[current_section] = []
        
        # Common academic headers for heuristic parsing
        headers = [
            "abstract", "introduction", "related work", "background", 
            "method", "methodology", "proposed method", "model", 
            "experiments", "experimental setup", "results", "discussion", 
            "limitation", "conclusion", "references"
        ]

        page_start = 1
        parsed_sections: List[ParsedSection] = []

        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            full_text_list.append(text)

            # Heuristic section splitting
            lines = text.split("\n")
            for line in lines:
                clean_line = line.strip().lower()
                # Check if line matches a header exactly or contains it
                matched_header = None
                for h in headers:
                    if clean_line == h or (clean_line.startswith(h) and len(clean_line) < len(h) + 5):
                        matched_header = line.strip()
                        break
                
                if matched_header:
                    # Save previous section
                    content = "\n".join(sections[current_section]).strip()
                    if content:
                        parsed_sections.append(
                            ParsedSection(
                                title=current_section,
                                content=content,
                                page_start=page_start,
                                page_end=page_num + 1
                            )
                        )
                    current_section = matched_header
                    sections[current_section] = []
                    page_start = page_num + 1
                else:
                    sections[current_section].append(line)

        # Append last section
        content = "\n".join(sections[current_section]).strip()
        if content:
            parsed_sections.append(
                ParsedSection(
                    title=current_section,
                    content=content,
                    page_start=page_start,
                    page_end=len(doc)
                )
            )

        full_text = "\n".join(full_text_list)
        
        # Extract metadata title (best effort from first page)
        title = doc.metadata.get("title") if doc.metadata else None
        if not title or title.strip() == "":
            # Try to grab first line of text
            first_page_text = full_text_list[0] if full_text_list else ""
            lines = [l.strip() for l in first_page_text.split("\n") if l.strip()]
            title = lines[0] if lines else pdf_path.stem

        return ParsedPaper(
            hash_id=hash_id,
            file_path=str(pdf_path),
            title=title,
            full_text=full_text,
            sections=parsed_sections
        )

    def _parse_with_pdfplumber(self, pdf_path: Path, hash_id: str) -> ParsedPaper:
        import pdfplumber
        
        full_text_list = []
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                full_text_list.append(text)
        
        full_text = "\n".join(full_text_list)
        title = pdf_path.stem  # fallback title
        
        # Simple single section fallback
        sections = [
            ParsedSection(
                title="Full Text",
                content=full_text,
                page_start=1,
                page_end=len(full_text_list)
            )
        ]
        
        return ParsedPaper(
            hash_id=hash_id,
            file_path=str(pdf_path),
            title=title,
            full_text=full_text,
            sections=sections
        )
