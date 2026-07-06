"""
rke/ingestion/loader.py
================───────
Orchestrates scanning the data/papers/ directory, computing hashes,
validating PDFs, and calling the parser.
"""

import logging
from pathlib import Path
from typing import List, Generator

from rke.config import Settings
from rke.ingestion.cache import IngestionCache
from rke.ingestion.parser import PDFParser, ParsedPaper

logger = logging.getLogger(__name__)


class PaperLoader:
    """Service to discover and load research papers from disk."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.papers_dir = Path(settings.paths.papers_dir)
        self.cache = IngestionCache(Path(settings.paths.cache_dir))
        self.parser = PDFParser()

    def discover_papers(self) -> List[Path]:
        """Scan directory and return all PDF files."""
        if not self.papers_dir.exists():
            logger.warning(f"Papers directory does not exist: {self.papers_dir}. Creating it.")
            self.papers_dir.mkdir(parents=True, exist_ok=True)
            return []
        
        pdf_files = list(self.papers_dir.glob("*.pdf"))
        logger.info(f"Discovered {len(pdf_files)} papers in {self.papers_dir}")
        return pdf_files

    def load_papers(self, force_reparse: bool = False) -> Generator[tuple[Path, ParsedPaper, bool], None, None]:
        """
        Load discovered papers yielding (file_path, ParsedPaper, is_from_cache).
        """
        pdf_files = self.discover_papers()
        for pdf_path in pdf_files:
            try:
                file_hash = self.cache.get_hash(pdf_path)
                cached = self.cache.is_cached(pdf_path) and not force_reparse
                
                # Check if parsed structure is cached
                parsed_cache_file = Path(self.settings.paths.cache_dir) / f"{file_hash}_parsed.json"
                
                if cached and parsed_cache_file.exists():
                    logger.debug(f"Loading {pdf_path.name} from cache.")
                    with open(parsed_cache_file, "r", encoding="utf-8") as f:
                        parsed_paper = ParsedPaper.model_validate_json(f.read())
                    yield pdf_path, parsed_paper, True
                else:
                    logger.info(f"Reparsing/Parsing {pdf_path.name}...")
                    parsed_paper = self.parser.parse(pdf_path, file_hash)
                    # Cache the parsed paper structure
                    with open(parsed_cache_file, "w", encoding="utf-8") as f:
                        f.write(parsed_paper.model_dump_json(indent=2))
                    yield pdf_path, parsed_paper, False
            except Exception as e:
                logger.error(f"Failed to load paper {pdf_path.name}: {e}", exc_info=True)
