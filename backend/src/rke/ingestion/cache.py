"""
rke/ingestion/cache.py
================──────
SHA-256 hash-based change detection and caching for parsed PDFs and extractions.
"""

import hashlib
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class IngestionCache:
    """Manages hash verification and metadata caching for ingestion and extractions."""

    def __init__(self, cache_dir: Path) -> None:
        self.cache_dir = cache_dir
        self.manifest_path = cache_dir / "manifest.json"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.cache: Dict[str, Dict[str, Any]] = self._load_manifest()

    def _load_manifest(self) -> Dict[str, Dict[str, Any]]:
        if self.manifest_path.exists():
            try:
                with open(self.manifest_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Failed to load cache manifest: {e}. Starting fresh.")
                return {}
        return {}

    def save_manifest(self) -> None:
        try:
            with open(self.manifest_path, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logger.error(f"Failed to save cache manifest: {e}")

    @staticmethod
    def get_file_hash(file_path: Path) -> str:
        """Compute SHA-256 hash of a file."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            while chunk := f.read(8192):
                sha256.update(chunk)
        return sha256.hexdigest()

    def is_cached(self, file_path: Path) -> bool:
        """Check if file is in cache and matches current hash."""
        if not file_path.exists():
            return False
        file_hash = self.get_file_hash(file_path)
        cached_entry = self.cache.get(str(file_path))
        if cached_entry and cached_entry.get("hash") == file_hash:
            return True
        return False

    def get_hash(self, file_path: Path) -> str:
        return self.get_file_hash(file_path)

    def get_cached_extraction_path(self, file_path: Path) -> Optional[Path]:
        """Return the path to the cached extraction JSON, if it exists."""
        entry = self.cache.get(str(file_path))
        if entry and "extraction_path" in entry:
            path = Path(entry["extraction_path"])
            if path.exists():
                return path
        return None

    def update_cache(self, file_path: Path, file_hash: str, extraction_path: Path) -> None:
        """Add or update cache entry."""
        self.cache[str(file_path)] = {
            "hash": file_hash,
            "extraction_path": str(extraction_path),
            "updated_at": str(Path(extraction_path).stat().st_mtime) if extraction_path.exists() else None
        }
        self.save_manifest()
