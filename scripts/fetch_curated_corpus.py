"""
fetch_curated_corpus.py
=======================
Resumable arXiv paper downloader for the curated Agentic AI research corpus.

This script downloads a hand-curated set of foundational arXiv papers covering
topics in agentic AI systems: reasoning, planning, memory, multi-agent coordination,
coding agents, long context, self-reflection, benchmarks, safety, and survey work.

Features
--------
- Resumable: skips papers whose PDF already exists on disk.
- Retry logic: up to 3 attempts per paper with exponential back-off.
- Rich progress table: live status display via the ``rich`` library.
- Manifest: writes ``data/corpus_manifest.json`` with full metadata.
- Configurable delay and output directory via CLI arguments.

Usage
-----
    python scripts/fetch_curated_corpus.py
    python scripts/fetch_curated_corpus.py --delay 5.0 --papers-dir data/papers

Dependencies
------------
    pip install arxiv rich
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path

import arxiv
from rich.console import Console
from rich.table import Table
from rich import box

# ---------------------------------------------------------------------------
# Logging setup
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Curated corpus manifest
# ---------------------------------------------------------------------------
CORPUS_MANIFEST: list[dict] = [
    # ── foundations ──────────────────────────────────────────────────────────
    {
        "id": "2210.03629",
        "title": "ReAct_Synergizing_Reasoning_and_Acting",
        "category": "foundations",
    },
    {
        "id": "2302.04761",
        "title": "Toolformer_Language_Models_Can_Teach_Themselves",
        "category": "foundations",
    },
    {
        "id": "2205.00445",
        "title": "MRKL_Systems",
        "category": "foundations",
    },
    {
        "id": "2210.06726",
        "title": "Measuring_and_Narrowing_Compositional_Gap",
        "category": "foundations",
    },
    {
        "id": "2303.09014",
        "title": "ART_Automatic_Multistep_Reasoning_and_Tool_Use",
        "category": "foundations",
    },
    {
        "id": "2303.17580",
        "title": "HuggingGPT",
        "category": "foundations",
    },
    # ── planning ─────────────────────────────────────────────────────────────
    {
        "id": "2305.10601",
        "title": "Tree_of_Thoughts",
        "category": "planning",
    },
    {
        "id": "2308.09687",
        "title": "Graph_of_Thoughts",
        "category": "planning",
    },
    {
        "id": "2305.04091",
        "title": "Plan_and_Solve_Prompting",
        "category": "planning",
    },
    {
        "id": "2305.18323",
        "title": "ReWOO_Decoupling_Reasoning_from_Observations",
        "category": "planning",
    },
    {
        "id": "2305.14992",
        "title": "RAP_Reasoning_via_Planning",
        "category": "planning",
    },
    # ── reflection ───────────────────────────────────────────────────────────
    {
        "id": "2303.17651",
        "title": "Self_Refine_Iterative_Refinement",
        "category": "reflection",
    },
    {
        "id": "2303.11366",
        "title": "Reflexion",
        "category": "reflection",
    },
    {
        "id": "2310.04406",
        "title": "Language_Agent_Tree_Search",
        "category": "reflection",
    },
    {
        "id": "2305.11738",
        "title": "CRITIC",
        "category": "reflection",
    },
    # ── memory ───────────────────────────────────────────────────────────────
    {
        "id": "2310.08560",
        "title": "MemGPT",
        "category": "memory",
    },
    {
        "id": "2304.03442",
        "title": "Generative_Agents",
        "category": "memory",
    },
    {
        "id": "2309.02427",
        "title": "Cognitive_Architectures_for_Language_Agents",
        "category": "memory",
    },
    {
        "id": "2305.14322",
        "title": "RET_LLM",
        "category": "memory",
    },
    {
        "id": "2305.10250",
        "title": "MemoryBank",
        "category": "memory",
    },
    # ── multi_agent ──────────────────────────────────────────────────────────
    {
        "id": "2308.08155",
        "title": "AutoGen",
        "category": "multi_agent",
    },
    {
        "id": "2308.00352",
        "title": "MetaGPT",
        "category": "multi_agent",
    },
    {
        "id": "2303.17760",
        "title": "CAMEL",
        "category": "multi_agent",
    },
    {
        "id": "2307.07924",
        "title": "ChatDev",
        "category": "multi_agent",
    },
    {
        "id": "2308.10848",
        "title": "AgentVerse",
        "category": "multi_agent",
    },
    {
        "id": "2310.02170",
        "title": "DyLAN",
        "category": "multi_agent",
    },
    # ── coding_agents ────────────────────────────────────────────────────────
    {
        "id": "2405.15793",
        "title": "SWE_agent",
        "category": "coding_agents",
    },
    {
        "id": "2407.16741",
        "title": "OpenHands",
        "category": "coding_agents",
    },
    {
        "id": "2402.01030",
        "title": "CodeAct",
        "category": "coding_agents",
    },
    {
        "id": "2407.01489",
        "title": "Agentless",
        "category": "coding_agents",
    },
    {
        "id": "2303.12570",
        "title": "RepoCoder",
        "category": "coding_agents",
    },
    # ── long_context ─────────────────────────────────────────────────────────
    {
        "id": "2402.11550",
        "title": "LongAgent",
        "category": "long_context",
    },
    # ── benchmarks ───────────────────────────────────────────────────────────
    {
        "id": "2401.01335",
        "title": "Self_Play_Fine_Tuning",
        "category": "benchmarks",
    },
    {
        "id": "2308.03688",
        "title": "AgentBench",
        "category": "benchmarks",
    },
    {
        "id": "2310.06770",
        "title": "SWE_bench",
        "category": "benchmarks",
    },
    {
        "id": "2311.12983",
        "title": "GAIA",
        "category": "benchmarks",
    },
    {
        "id": "2307.16789",
        "title": "ToolBench",
        "category": "benchmarks",
    },
    {
        "id": "2307.13854",
        "title": "WebArena",
        "category": "benchmarks",
    },
    {
        "id": "2404.07972",
        "title": "OSWorld",
        "category": "benchmarks",
    },
    # ── surveys ──────────────────────────────────────────────────────────────
    {
        "id": "2309.07864",
        "title": "Rise_and_Potential_of_LLM_Agents",
        "category": "surveys",
    },
    {
        "id": "2308.11432",
        "title": "Survey_LLM_Autonomous_Agents",
        "category": "surveys",
    },
]

# ---------------------------------------------------------------------------
# Status constants
# ---------------------------------------------------------------------------
STATUS_DOWNLOADED = "Downloaded"
STATUS_SKIPPED = "Skipped"
STATUS_FAILED = "Failed"

_STATUS_STYLE: dict[str, str] = {
    STATUS_DOWNLOADED: "bold green",
    STATUS_SKIPPED: "yellow",
    STATUS_FAILED: "bold red",
}

_MAX_RETRIES = 3
_RETRY_BASE_DELAY = 5  # seconds


# ---------------------------------------------------------------------------
# Core helpers
# ---------------------------------------------------------------------------

def _download_paper(
    paper_info: dict,
    papers_dir: Path,
    delay_seconds: float,
) -> str:
    """Download a single arXiv paper and return its status string.

    Parameters
    ----------
    paper_info:
        Entry from :data:`CORPUS_MANIFEST` with keys ``id`` and ``title``.
    papers_dir:
        Destination directory for PDF files.
    delay_seconds:
        Seconds to sleep *before* downloading (not applied when skipping).

    Returns
    -------
    str
        One of ``STATUS_DOWNLOADED``, ``STATUS_SKIPPED``, or ``STATUS_FAILED``.
    """
    arxiv_id: str = paper_info["id"]
    safe_title: str = paper_info["title"]
    pdf_path: Path = papers_dir / f"{safe_title}.pdf"

    # ── resume: skip already-present files ──────────────────────────────────
    if pdf_path.exists():
        log.info("Skipping (exists): %s", safe_title)
        return STATUS_SKIPPED

    # ── fetch metadata ───────────────────────────────────────────────────────
    client = arxiv.Client()
    search = arxiv.Search(id_list=[arxiv_id])

    attempt = 0
    while attempt < _MAX_RETRIES:
        attempt += 1
        try:
            results = list(client.results(search))
            if not results:
                log.error("No results returned for arXiv id %s", arxiv_id)
                return STATUS_FAILED

            result = results[0]

            # Polite delay before hitting the network
            log.info(
                "Downloading [attempt %d/%d]: %s  (arXiv:%s)",
                attempt,
                _MAX_RETRIES,
                safe_title,
                arxiv_id,
            )
            time.sleep(delay_seconds)

            result.download_pdf(
                dirpath=str(papers_dir),
                filename=f"{safe_title}.pdf",
            )
            log.info("Saved: %s", pdf_path)
            return STATUS_DOWNLOADED

        except Exception as exc:  # noqa: BLE001
            log.error(
                "Attempt %d/%d failed for %s: %s",
                attempt,
                _MAX_RETRIES,
                arxiv_id,
                exc,
            )
            if attempt < _MAX_RETRIES:
                back_off = _RETRY_BASE_DELAY * (2 ** (attempt - 1))
                log.info("Retrying in %ds ...", back_off)
                time.sleep(back_off)

    return STATUS_FAILED


def _save_manifest(
    results: list[dict],
    papers_dir: Path,
) -> None:
    """Write ``corpus_manifest.json`` alongside the papers directory.

    Parameters
    ----------
    results:
        List of dicts, each combining a :data:`CORPUS_MANIFEST` entry with a
        ``status`` key recording the download outcome.
    papers_dir:
        Location of the downloaded PDFs; the manifest is saved one level up.
    """
    manifest_path = papers_dir.parent / "corpus_manifest.json"
    manifest_path.write_text(
        json.dumps(results, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    log.info("Manifest saved to: %s", manifest_path)


def _build_rich_table(results: list[dict]) -> Table:
    """Construct a :class:`rich.table.Table` summarising the download run.

    Parameters
    ----------
    results:
        Completed result dicts (each has ``category``, ``title``, ``status``).

    Returns
    -------
    rich.table.Table
        A formatted table ready for console rendering.
    """
    table = Table(
        title="Agentic AI Corpus — Download Summary",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
        expand=False,
    )
    table.add_column("Category", style="dim", min_width=14)
    table.add_column("Title", min_width=42)
    table.add_column("Status", min_width=12, justify="center")

    for entry in results:
        status = entry.get("status", "—")
        style = _STATUS_STYLE.get(status, "")
        table.add_row(
            entry["category"],
            entry["title"].replace("_", " "),
            f"[{style}]{status}[/{style}]",
        )

    return table


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Returns
    -------
    argparse.Namespace
        Parsed arguments with ``delay`` (float) and ``papers_dir`` (str).
    """
    parser = argparse.ArgumentParser(
        description="Resumable arXiv downloader for the curated Agentic AI corpus.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=3.0,
        metavar="SECONDS",
        help="Seconds to wait between downloads (default: 3.0).",
    )
    parser.add_argument(
        "--papers-dir",
        type=str,
        default="data/papers",
        metavar="DIR",
        help="Destination directory for PDF files (default: data/papers).",
    )
    return parser.parse_args()


# ---------------------------------------------------------------------------
# Entry-point
# ---------------------------------------------------------------------------

def main() -> None:
    """Run the curated corpus download pipeline."""
    args = _parse_args()

    papers_dir = Path(args.papers_dir)
    papers_dir.mkdir(parents=True, exist_ok=True)

    console = Console()
    console.rule("[bold cyan]Agentic AI Corpus Downloader[/bold cyan]")
    console.print(
        f"  Papers directory : [green]{papers_dir.resolve()}[/green]\n"
        f"  Total papers     : [yellow]{len(CORPUS_MANIFEST)}[/yellow]\n"
        f"  Inter-download delay : [yellow]{args.delay}s[/yellow]\n",
    )

    results: list[dict] = []
    counts: dict[str, int] = {
        STATUS_DOWNLOADED: 0,
        STATUS_SKIPPED: 0,
        STATUS_FAILED: 0,
    }

    for idx, paper in enumerate(CORPUS_MANIFEST, start=1):
        console.print(
            f"[dim][{idx:>2}/{len(CORPUS_MANIFEST)}][/dim] "
            f"[bold]{paper['title'].replace('_', ' ')}[/bold] "
            f"([cyan]{paper['id']}[/cyan])"
        )

        status = _download_paper(paper, papers_dir, args.delay)
        counts[status] += 1

        entry = {**paper, "status": status}
        results.append(entry)

    # ── save manifest ────────────────────────────────────────────────────────
    _save_manifest(results, papers_dir)

    # ── rich table ───────────────────────────────────────────────────────────
    console.print()
    console.print(_build_rich_table(results))

    # ── summary ──────────────────────────────────────────────────────────────
    console.print()
    console.rule("[bold]Summary[/bold]")
    console.print(
        f"  [bold green]Downloaded : {counts[STATUS_DOWNLOADED]}[/bold green]\n"
        f"  [yellow]Skipped    : {counts[STATUS_SKIPPED]}[/yellow]\n"
        f"  [bold red]Failed     : {counts[STATUS_FAILED]}[/bold red]\n"
        f"  Total      : {len(CORPUS_MANIFEST)}"
    )

    if counts[STATUS_FAILED]:
        log.warning(
            "%d paper(s) failed to download. Re-run the script to retry them.",
            counts[STATUS_FAILED],
        )


if __name__ == "__main__":
    main()
