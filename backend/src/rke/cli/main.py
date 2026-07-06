"""
rke/cli/main.py
===============
Command-line interface using Typer and Rich.
Supports building, querying, inspecting, and viewing graph stats.
"""

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

# Force UTF-8 output on Windows to avoid CP1252 UnicodeEncodeError with Rich spinners
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
    except AttributeError:
        pass

import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, MofNCompleteColumn
from rich.table import Table

from rke.config import get_settings, configure_logging
from rke.ingestion.loader import PaperLoader
from rke.extraction.extractor import ExtractionService
from rke.normalization.normalization import Normalizer
from rke.graph.builder import GraphBuilder
from rke.graph.knowledge_graph import KnowledgeGraph
from rke.semantic.embedder import LocalEmbedder
from rke.semantic.builder import SemanticLayerBuilder
from rke.semantic.index import EntityVectorIndex
from rke.ontology.ontology import get_ontology_definition

app = typer.Typer(help="Research Knowledge Engine CLI")
console = Console()


@app.command()
def build(
    papers_dir: Optional[str] = typer.Option(None, help="Directory containing raw research PDFs"),
    force: bool = typer.Option(False, "--force", "-f", help="Force reparsing of all PDFs and re-running LLM extraction"),
    mock: bool = typer.Option(False, "--mock", "-m", help="Use local mock extractor instead of calling Claude API"),
    batch_size: int = typer.Option(10, help="Batch size for LLM extractions"),
    batch_delay: float = typer.Option(5.0, help="Seconds to wait between batches of LLM extractions to avoid rate limits")
):
    """
    Build the Knowledge Graph and Semantic index from a PDF corpus.
    """
    start_time = time.time()
    settings = get_settings()
    
    # Apply overrides
    if papers_dir:
        settings.paths.papers_dir = Path(papers_dir)
        
    configure_logging(settings)
    console.print(Panel.fit("[bold green]Starting Knowledge Graph Build Pipeline[/bold green]"))

    # Ensure path directories exist
    settings.paths.ensure_all()

    # Step 1: Ingestion
    loader = PaperLoader(settings)
    discovered_pdfs = loader.discover_papers()
    if not discovered_pdfs:
        console.print("[red]No PDFs found in papers directory. Please add some PDF papers first.[/red]")
        raise typer.Exit(code=1)

    parsed_papers = []

    # Progress visualization — use ASCII-safe spinner to avoid Windows CP1252 errors
    with Progress(
        SpinnerColumn(spinner_name="dots2"),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        console=console,
        refresh_per_second=4,
    ) as progress:
        
        # 1. Ingestion / Parsing
        task1 = progress.add_task("[yellow]Parsing PDFs...[/yellow]", total=len(discovered_pdfs))
        for pdf_path, parsed, cached in loader.load_papers(force_reparse=force):
            parsed_papers.append(parsed)
            progress.update(task1, advance=1, description=f"[yellow]Parsed {pdf_path.name} (cached={cached})[/yellow]")

        # 2. Knowledge Extraction (Parallelized)
        import os
        if mock:
            os.environ["RKE_MOCK_EXTRACTION"] = "true"
        
        extractor = ExtractionService(settings)
        extractions_list = [None] * len(parsed_papers)
        
        from concurrent.futures import ThreadPoolExecutor, as_completed
        
        task2 = progress.add_task("[cyan]Extracting Knowledge via Claude...[/cyan]", total=len(parsed_papers))
        max_workers = 12 if not mock else 20
        
        def _run_extract(args):
            idx, paper_obj = args
            try:
                ext_obj = extractor.extract(paper_obj, force=force)
                return idx, ext_obj, None
            except Exception as e:
                return idx, None, e

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(_run_extract, (i, p)) for i, p in enumerate(parsed_papers)]
            for future in as_completed(futures):
                idx, ext, err = future.result()
                if err:
                    paper_name = parsed_papers[idx].title or parsed_papers[idx].hash_id[:10]
                    progress.print(f"[red]Error extracting '{paper_name}': {err}[/red]")
                    progress.update(task2, advance=1)  # increment progress even on failure
                else:
                    extractions_list[idx] = ext
                    title_str = ext.metadata.title[:30] if ext.metadata and ext.metadata.title else ext.paper_id[:10]
                    progress.update(task2, advance=1, description=f"[cyan]Extracted: {title_str}...[/cyan]")
                    
        extractions = [e for e in extractions_list if e is not None]

        # 3. Normalization
        progress.print("[magenta]Running Normalization and Entity Resolution...[/magenta]")
        normalizer = Normalizer(settings)
        registry = normalizer.normalize_pipeline(extractions)

        # 4. Graph Construction
        progress.print("[blue]Constructing Knowledge Graph...[/blue]")
        builder = GraphBuilder(settings)
        graph = builder.build(registry, extractions)

        # 5. Save Knowledge Graph
        graph_path = Path(settings.graph.persistence_path)
        graph.save(graph_path)

        # 6. Generate Semantic Embeddings & Index
        progress.print("[green]Building Semantic Layer vector index...[/green]")
        embedder = LocalEmbedder(
            model_name=settings.embeddings.model_name,
            device=settings.embeddings.device
        )
        semantic_builder = SemanticLayerBuilder(settings, embedder)
        vector_index = semantic_builder.build_index(graph)

        # 7. Write Human-Readable Knowledge State Files (Phase 11)
        progress.print("[yellow]Writing human-readable knowledge files...[/yellow]")
        export_knowledge_state(settings, registry, graph)

    duration = time.time() - start_time
    console.print(Panel(
        f"[bold green]Build Pipeline Completed Successfully in {duration:.2f} seconds![/bold green]\n"
        f"Nodes generated: {len(graph.get_all_nodes())}\n"
        f"Edges generated: {len(graph.get_all_edges())}\n"
        f"Graph persisted to: {graph_path}"
    ))


@app.command()
def stats():
    """
    Display statistics about the constructed Knowledge Graph.
    """
    settings = get_settings()
    graph_path = Path(settings.graph.persistence_path)
    
    if not graph_path.exists():
        console.print("[red]Knowledge Graph file not found. Please run 'rke build' first.[/red]")
        raise typer.Exit(code=1)

    graph = KnowledgeGraph()
    graph.load(graph_path)

    table = Table(title="Knowledge Graph General Statistics", show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="dim")
    table.add_column("Value", justify="right")

    nodes = graph.get_all_nodes()
    edges = graph.get_all_edges()
    
    table.add_row("Total Nodes", str(len(nodes)))
    table.add_row("Total Edges", str(len(edges)))
    
    # Entity Breakdown
    type_counts = {}
    for node in nodes:
        t = node.type.value
        type_counts[t] = type_counts.get(t, 0) + 1

    console.print(table)

    type_table = Table(title="Entity Types Distribution", show_header=True, header_style="bold green")
    type_table.add_column("Entity Type", style="cyan")
    type_table.add_column("Count", justify="right")
    
    for t_name, count in sorted(type_counts.items(), key=lambda x: x[1], reverse=True):
        type_table.add_row(t_name, str(count))
        
    console.print(type_table)


@app.command()
def query(
    question: str = typer.Argument(..., help="Research question to reason over the graph")
):
    """
    Submit a research question to the Reasoning Engine.
    """
    settings = get_settings()
    graph_path = Path(settings.graph.persistence_path)
    
    if not graph_path.exists():
        console.print("[red]Knowledge Graph file not found. Please run 'rke build' first.[/red]")
        raise typer.Exit(code=1)

    # Load graph
    graph = KnowledgeGraph()
    graph.load(graph_path)

    # Load semantic index
    embedder = LocalEmbedder(
        model_name=settings.embeddings.model_name,
        device=settings.embeddings.device
    )
    vector_index = EntityVectorIndex(
        index_path=Path(settings.faiss.index_path),
        id_map_path=Path(settings.faiss.id_map_path),
        dimension=embedder.dimension
    )
    vector_index.load()

    # Query reasoning engine
    from rke.reasoning.engine import ReasoningEngine
    engine = ReasoningEngine(settings, graph, embedder, vector_index)
    
    result = engine.query(question)
    
    console.print(Panel(result.answer, title=f"Reasoning Result (Confidence: {result.confidence:.2f})", border_style="green"))


def export_knowledge_state(settings, registry, graph):
    """Generate Phase 11 human-readable knowledge output files."""
    k_dir = Path(settings.paths.knowledge_dir)
    k_dir.mkdir(parents=True, exist_ok=True)

    # 1. ontology.json
    with open(k_dir / "ontology.json", "w", encoding="utf-8") as f:
        json.dump(get_ontology_definition().model_dump(), f, indent=2, ensure_ascii=False)

    # 2. entities.json
    entities_data = []
    for node in graph.get_all_nodes():
        entities_data.append({
            "id": node.id,
            "name": node.name,
            "type": node.type.value,
            "aliases": node.aliases,
            "references": node.references,
            **node.properties
        })
    with open(k_dir / "entities.json", "w", encoding="utf-8") as f:
        json.dump(entities_data, f, indent=2, ensure_ascii=False)

    # 3. relationships.json
    rels_data = []
    for edge in graph.get_all_edges():
        rels_data.append({
            "source_id": edge.source,
            "source_name": graph.get_node(edge.source).name if graph.get_node(edge.source) else edge.source,
            "relationship": edge.relationship.value,
            "target_id": edge.target,
            "target_name": graph.get_node(edge.target).name if graph.get_node(edge.target) else edge.target,
            "confidence": edge.confidence,
            "evidence": edge.evidence,
            "paper_id": edge.paper_id
        })
    with open(k_dir / "relationships.json", "w", encoding="utf-8") as f:
        json.dump(rels_data, f, indent=2, ensure_ascii=False)

    # 4. graph_statistics.json
    node_count = len(graph.get_all_nodes())
    edge_count = len(graph.get_all_edges())
    entity_counts = {}
    for node in graph.get_all_nodes():
        t = node.type.value
        entity_counts[t] = entity_counts.get(t, 0) + 1
        
    stats = {
        "node_count": node_count,
        "edge_count": edge_count,
        "density": edge_count / (node_count * (node_count - 1)) if node_count > 1 else 0.0,
        "entity_type_distribution": entity_counts
    }
    with open(k_dir / "graph_statistics.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, ensure_ascii=False)

    # 5. knowledge_state.json
    state = {
        "last_build_timestamp": time.time(),
        "total_source_papers": len({ref for n in graph.get_all_nodes() for ref in n.references if ref != "mock"}),
        "graph_statistics": stats
    }
    with open(k_dir / "knowledge_state.json", "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


@app.command()
def inspect(
    mode: str = typer.Argument(..., help="Mode to inspect: paper | extraction | entity | edges"),
    target: str = typer.Argument(..., help="ID, name, or filename of target to inspect")
):
    """
    Inspect intermediate artifacts of the pipeline for debugging.
    """
    settings = get_settings()

    if mode == "paper":
        # Find parsed paper JSON in cache directory
        cache_dir = Path(settings.paths.cache_dir)
        matching_files = list(cache_dir.glob("*_parsed.json"))
        found = False
        for file in matching_files:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
                # check match on filename or title
                if target.lower() in file.name.lower() or (data.get("title") and target.lower() in data["title"].lower()):
                    console.print(Panel(
                        f"[bold green]Title:[/bold green] {data.get('title')}\n"
                        f"[bold green]Hash:[/bold green] {data.get('hash_id')}\n"
                        f"[bold green]File Path:[/bold green] {data.get('file_path')}\n"
                        f"[bold green]Sections Count:[/bold green] {len(data.get('sections', []))}\n"
                        f"[bold green]Preview:[/bold green] {data.get('full_text', '')[:400]}...",
                        title=f"Parsed Paper: {file.name}"
                    ))
                    found = True
                    break
        if not found:
            console.print(f"[red]No cached parsed paper found matching: {target}[/red]")

    elif mode == "extraction":
        # Find extraction JSON file
        ext_dir = Path(settings.paths.extractions_dir)
        matching_files = list(ext_dir.glob("*.json"))
        found = False
        for file in matching_files:
            with open(file, "r", encoding="utf-8") as f:
                data = json.load(f)
            # check match on filename, title or paper_id
            title = data.get("metadata", {}).get("title", "")
            if target.lower() in file.name.lower() or target.lower() in title.lower():
                console.print(Panel(
                    json.dumps(data, indent=2, ensure_ascii=False)[:1200] + "\n...",
                    title=f"Raw Extraction: {file.name}"
                ))
                found = True
                break
        if not found:
            console.print(f"[red]No extraction file found matching: {target}[/red]")

    elif mode == "entity":
        # Load graph and look for node details
        graph_path = Path(settings.graph.persistence_path)
        if not graph_path.exists():
            console.print("[red]Knowledge Graph file not found. Run 'rke build' first.[/red]")
            raise typer.Exit(code=1)
        graph = KnowledgeGraph()
        graph.load(graph_path)

        found_node = None
        for node in graph.get_all_nodes():
            if node.id.lower() == target.lower() or node.name.lower() == target.lower() or target.lower() in [a.lower() for a in node.aliases]:
                found_node = node
                break

        if found_node:
            console.print(Panel(
                f"[bold green]ID:[/bold green] {found_node.id}\n"
                f"[bold green]Canonical Name:[/bold green] {found_node.name}\n"
                f"[bold green]Type:[/bold green] {found_node.type.value}\n"
                f"[bold green]Aliases:[/bold green] {', '.join(found_node.aliases)}\n"
                f"[bold green]References (Paper Hashes):[/bold green] {', '.join(found_node.references)}\n"
                f"[bold green]Properties:[/bold green] {json.dumps(found_node.properties, indent=2, ensure_ascii=False)}",
                title=f"Entity Node Inspector: {found_node.name}"
            ))
        else:
            console.print(f"[red]Entity node not found matching ID/Name: {target}[/red]")

    elif mode == "edges":
        # Load graph and look for incoming/outgoing edges
        graph_path = Path(settings.graph.persistence_path)
        if not graph_path.exists():
            console.print("[red]Knowledge Graph file not found. Run 'rke build' first.[/red]")
            raise typer.Exit(code=1)
        graph = KnowledgeGraph()
        graph.load(graph_path)

        found_id = None
        for node in graph.get_all_nodes():
            if node.id.lower() == target.lower() or node.name.lower() == target.lower():
                found_id = node.id
                break

        if not found_id:
            console.print(f"[red]Entity node not found matching ID/Name: {target}[/red]")
            raise typer.Exit(code=1)

        table = Table(title=f"Edges for Node: {target} ({found_id})", show_header=True, header_style="bold magenta")
        table.add_column("Type", style="cyan")
        table.add_column("Source Name", style="green")
        table.add_column("Relationship", style="yellow")
        table.add_column("Target Name", style="green")
        table.add_column("Confidence", justify="right")

        # Get outgoing edges
        for neighbor, edge in graph.neighbors(found_id):
            table.add_row(
                "OUT",
                graph.get_node(edge.source).name if graph.get_node(edge.source) else edge.source,
                edge.relationship.value,
                neighbor.name,
                f"{edge.confidence:.2f}"
            )

        # Get incoming edges
        for edge in graph.get_all_edges():
            if edge.target == found_id:
                src_node = graph.get_node(edge.source)
                tgt_node = graph.get_node(edge.target)
                table.add_row(
                    "IN",
                    src_node.name if src_node else edge.source,
                    edge.relationship.value,
                    tgt_node.name if tgt_node else edge.target,
                    f"{edge.confidence:.2f}"
                )

        console.print(table)
    else:
        console.print(f"[red]Unknown inspection mode: {mode}[/red]")


if __name__ == "__main__":
    app()
