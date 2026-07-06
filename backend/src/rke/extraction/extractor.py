"""
extractor.py
============
LLM-powered structured extraction service for research papers.

This module provides :class:`ExtractionService`, which uses the Anthropic
Claude API to transform raw parsed paper text into a validated
:class:`~rke.extraction.schema.PaperExtraction` Pydantic model.

Design decisions
----------------
- **Caching**: Extractions are persisted as JSON under ``data/extractions/``.
  Subsequent calls with the same ``hash_id`` return the cached result unless
  ``force=True`` is passed.
- **Tenacity retries**: The private ``_call_llm`` method is decorated with an
  exponential back-off retry policy (up to 3 attempts, 5 s → 60 s wait) to
  handle transient Anthropic API errors gracefully.
- **Graceful degradation**: If ``ANTHROPIC_API_KEY`` is absent from the
  environment, the service initialises without crashing and logs a warning.
  Any call to :meth:`extract` will raise a :class:`RuntimeError` with a clear
  message rather than failing silently.
- **No mock path in production code**: A :meth:`generate_test_extraction`
  helper exists *only* for use in test suites and is clearly documented as
  such.

Dependencies
------------
    pip install anthropic tenacity python-dotenv
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Optional

from tenacity import retry, stop_after_attempt, wait_exponential

# Optional dotenv support — harmless if not installed
try:
    from dotenv import load_dotenv  # type: ignore[import-untyped]
    load_dotenv()
except ImportError:
    pass

from anthropic import Anthropic

from rke.config import Settings
from rke.extraction.schema import PaperExtraction
from rke.ingestion.parser import ParsedPaper

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_MODEL = "claude-sonnet-4-5"
_MAX_TOKENS = 8192
_TEMPERATURE = 0.0
_MAX_WORDS = 6000

_SYSTEM_PROMPT = """\
You are an expert research assistant specialising in agentic AI systems and \
machine learning. Your task is to extract structured information from an \
academic paper and return it as a single, valid JSON object — nothing else.

The JSON object MUST conform to the following schema:

{
  "paper_id":          "<string — filled automatically, leave empty>",
  "title":             "<string>",
  "authors":           ["<string>", ...],
  "year":              <integer>,
  "venue":             "<string or null>",
  "abstract_summary":  "<1–3 sentence plain-English summary of the abstract>",
  "problem_statement": "<What problem does the paper address?>",
  "key_contributions": ["<contribution 1>", "<contribution 2>", ...],
  "methodology":       "<How does the proposed approach work? Be concise.>",
  "results_summary":   "<What are the main empirical or theoretical results?>",
  "limitations":       ["<limitation 1>", ...],
  "future_work":       ["<future direction 1>", ...],
  "categories":        ["<one or more of: foundations, planning, memory, \
multi_agent, coding_agents, long_context, reflection, benchmarks, safety, surveys>"],
  "related_papers":    ["<arXiv id or citation key>", ...],
  "keywords":          ["<keyword>", ...]
}

Rules:
- Output ONLY the JSON object, with no preamble, commentary, or markdown fences.
- Use double-quoted strings; do not use trailing commas.
- If a field cannot be determined from the paper text, use null (scalars) or \
[] (arrays).
"""


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------

class ExtractionService:
    """LLM-powered structured extraction service for research papers.

    Parameters
    ----------
    settings:
        Application settings object.  If not provided, a default
        :class:`~rke.config.Settings` instance is created.
    extractions_dir:
        Directory where cached extraction JSON files are stored.
        Defaults to ``data/extractions`` relative to the current working
        directory.

    Attributes
    ----------
    client : anthropic.Anthropic or None
        Anthropic API client.  ``None`` when the API key is unavailable.
    system_prompt : str
        The system-level instruction sent to Claude on every call.
    extractions_dir : pathlib.Path
        Resolved path to the extraction cache directory.
    """

    def __init__(
        self,
        settings: Optional[Settings] = None,
        extractions_dir: Optional[Path] = None,
    ) -> None:
        """Initialise the service, wiring up the Anthropic client if possible.

        Parameters
        ----------
        settings:
            Application settings.  Created from environment variables when
            ``None``.
        extractions_dir:
            Override the default cache directory (``data/extractions``).
        """
        self._settings = settings or Settings()
        self.extractions_dir: Path = extractions_dir or Path("data/extractions")
        self.extractions_dir.mkdir(parents=True, exist_ok=True)

        # Dynamically load the system prompt from prompts/extraction_prompt.txt, falling back to _SYSTEM_PROMPT
        prompt_path = Path(__file__).parent / "prompts" / "extraction_prompt.txt"
        if prompt_path.exists():
            self.system_prompt = prompt_path.read_text(encoding="utf-8")
        else:
            self.system_prompt = _SYSTEM_PROMPT

        api_key: Optional[str] = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            log.warning(
                "ANTHROPIC_API_KEY is not set. "
                "ExtractionService will initialise but extract() calls will fail "
                "until the key is provided."
            )
            self.client: Optional[Anthropic] = None
        else:
            self.client = Anthropic(api_key=api_key)
            log.info("ExtractionService initialised with model '%s'.", _MODEL)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def extract(
        self,
        parsed_paper: ParsedPaper,
        *,
        force: bool = False,
    ) -> PaperExtraction:
        """Extract structured information from *parsed_paper*.

        The result is cached to ``{extractions_dir}/{hash_id}.json``.  On
        subsequent calls with the same paper, the cached version is returned
        unless ``force=True`` is passed.

        Parameters
        ----------
        parsed_paper:
            A :class:`~rke.ingestion.parser.ParsedPaper` instance produced by
            the ingestion pipeline.
        force:
            When ``True``, bypass the cache and re-run the LLM extraction even
            if a cached result exists.

        Returns
        -------
        PaperExtraction
            Validated Pydantic model containing the extracted fields.

        Raises
        ------
        RuntimeError
            If no Anthropic API key was found at initialisation time.
        json.JSONDecodeError
            If the LLM returns a response that cannot be parsed as JSON after
            cleaning.
        pydantic.ValidationError
            If the parsed JSON does not satisfy the :class:`PaperExtraction`
            schema.
        """
        cache_path = self.extractions_dir / f"{parsed_paper.hash_id}.json"

        # ── cache hit ────────────────────────────────────────────────────────
        if cache_path.exists() and not force:
            log.info(
                "Cache hit for paper '%s' (%s). Loading from disk.",
                parsed_paper.hash_id,
                cache_path,
            )
            raw = json.loads(cache_path.read_text(encoding="utf-8"))
            return PaperExtraction.model_validate(raw)

        # ── guard: no API client ─────────────────────────────────────────────
        if self.client is None:
            raise RuntimeError(
                "Cannot perform extraction: ANTHROPIC_API_KEY is not set. "
                "Set the environment variable and restart the service."
            )

        # ── build user content ───────────────────────────────────────────────
        user_content = self._build_user_content(parsed_paper)

        # ── LLM call ─────────────────────────────────────────────────────────
        log.info(
            "Calling Claude (%s) to extract paper '%s' …",
            _MODEL,
            parsed_paper.hash_id,
        )
        raw_response = self._call_llm(user_content)

        # ── parse & validate ─────────────────────────────────────────────────
        cleaned = self._clean_json_string(raw_response)
        extraction_dict: dict = json.loads(cleaned)
        extraction_dict["paper_id"] = parsed_paper.hash_id

        result = PaperExtraction.model_validate(extraction_dict)

        # ── persist to cache ─────────────────────────────────────────────────
        cache_path.write_text(
            result.model_dump_json(indent=2),
            encoding="utf-8",
        )
        log.info("Extraction cached at: %s", cache_path)

        return result

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=5, max=60),
        reraise=True,
    )
    def _call_llm(self, user_content: str) -> str:
        """Send *user_content* to Claude and return the raw text response.

        This method is decorated with a tenacity retry policy:
        - Up to **3 attempts**.
        - Exponential back-off between **5 s** (minimum) and **60 s** (maximum).
        - The original exception is re-raised after all retries are exhausted.

        Parameters
        ----------
        user_content:
            The complete user-turn message, including the paper title and
            (truncated) full text.

        Returns
        -------
        str
            Raw text content returned by the Claude API.

        Raises
        ------
        anthropic.APIError
            Propagated from the Anthropic SDK after all retry attempts fail.
        """
        message = self.client.messages.create(  # type: ignore[union-attr]
            model=_MODEL,
            max_tokens=_MAX_TOKENS,
            temperature=_TEMPERATURE,
            system=self.system_prompt,
            messages=[{"role": "user", "content": user_content}],
        )
        # Extract text from the first content block
        return message.content[0].text

    def _build_user_content(self, parsed_paper: ParsedPaper) -> str:
        """Construct the user-turn message for Claude.

        The full text is truncated to :data:`_MAX_WORDS` words to stay within
        the model's practical context budget while keeping the prompt focused.

        Parameters
        ----------
        parsed_paper:
            Source paper with ``title`` and ``full_text`` attributes.

        Returns
        -------
        str
            Formatted user message ready for the Anthropic messages API.
        """
        words = parsed_paper.full_text.split()
        if len(words) > _MAX_WORDS:
            truncated_text = " ".join(words[:_MAX_WORDS])
            log.debug(
                "Paper '%s' truncated from %d to %d words.",
                parsed_paper.hash_id,
                len(words),
                _MAX_WORDS,
            )
        else:
            truncated_text = parsed_paper.full_text

        return (
            f"Title: {parsed_paper.title}\n\n"
            f"Full Text:\n{truncated_text}"
        )

    @staticmethod
    def _clean_json_string(raw: str) -> str:
        """Strip markdown code fences and extract the outermost JSON object.

        The method:
        1. Removes any ````json`` / ```` ``` ```` fences via regex.
        2. Locates the first ``{`` and last ``}`` in the resulting string.
        3. Returns only the substring between those positions (inclusive).

        Parameters
        ----------
        raw:
            Raw string from the LLM, which may contain surrounding prose or
            markdown code fences.

        Returns
        -------
        str
            A string containing only the JSON object, suitable for
            :func:`json.loads`.

        Raises
        ------
        ValueError
            If no ``{`` / ``}`` pair can be found in *raw*.
        """
        # Remove markdown fences (```json ... ``` or ``` ... ```)
        cleaned = re.sub(r"```(?:json)?\s*", "", raw)
        cleaned = cleaned.replace("```", "")

        start = cleaned.find("{")
        end = cleaned.rfind("}")

        if start == -1 or end == -1 or end < start:
            raise ValueError(
                "Could not locate a JSON object in the LLM response. "
                f"Raw response (first 500 chars): {raw[:500]!r}"
            )

        return cleaned[start : end + 1]

    # ------------------------------------------------------------------
    # Test helpers  (NOT for production use)
    # ------------------------------------------------------------------

    @staticmethod
    def generate_test_extraction(parsed_paper: ParsedPaper) -> PaperExtraction:
        """Generate a deterministic stub extraction for *parsed_paper*.

        .. warning::
            **For test suites ONLY.**  This method bypasses the LLM and
            produces a minimal, hard-coded :class:`PaperExtraction` instance.
            Never call this in production code paths.

        Parameters
        ----------
        parsed_paper:
            The source paper whose ``hash_id`` and ``title`` are embedded in
            the stub extraction.

        Returns
        -------
        PaperExtraction
            A validated stub with placeholder values for every required field.
        """
        return PaperExtraction.model_validate(
            {
                "paper_id": parsed_paper.hash_id,
                "title": parsed_paper.title,
                "authors": ["Test Author"],
                "year": 2024,
                "venue": None,
                "abstract_summary": "Test abstract summary.",
                "problem_statement": "Test problem statement.",
                "key_contributions": ["Test contribution"],
                "methodology": "Test methodology.",
                "results_summary": "Test results.",
                "limitations": [],
                "future_work": [],
                "categories": ["foundations"],
                "related_papers": [],
                "keywords": ["test"],
            }
        )
