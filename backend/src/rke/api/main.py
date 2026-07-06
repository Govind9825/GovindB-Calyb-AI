"""
rke/api/main.py
===============
FastAPI Application for the Agentic AI Research Knowledge Engine.

Endpoints expose the knowledge graph, reasoning engine, and semantic search
layer to the React frontend and any external integrations.

All state is loaded once at startup via the lifespan manager.
Endpoints are read-only — mutations happen via the CLI pipeline only.
"""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from rke.config import get_settings, configure_logging
from rke.graph.knowledge_graph import KnowledgeGraph, NodeData, EdgeData
from rke.ontology.ontology import EntityType, RelationshipType, get_ontology_definition, OntologyEntitySchema
from rke.reasoning.engine import ReasoningEngine, ReasoningResult
from rke.semantic.embedder import LocalEmbedder
from rke.semantic.index import EntityVectorIndex

logger = logging.getLogger(__name__)

# ─── Global Singletons ──────────────────────────────────────────
graph: Optional[KnowledgeGraph] = None
embedder: Optional[LocalEmbedder] = None
vector_index: Optional[EntityVectorIndex] = None
reasoning_engine: Optional[ReasoningEngine] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load all singletons on startup; release on shutdown."""
    global graph, embedder, vector_index, reasoning_engine

    settings = get_settings()
    configure_logging(settings)

    logger.info("Starting Agentic AI Research Knowledge Engine API...")

    # 1. Embedder
    try:
        embedder = LocalEmbedder(
            model_name=settings.embeddings.model_name,
            device=settings.embeddings.device,
        )
        logger.info(f"Embedder loaded: {settings.embeddings.model_name}")
    except Exception as exc:
        logger.error(f"Failed to load embedder: {exc}")
        embedder = None

    # 2. Knowledge Graph
    graph = KnowledgeGraph()
    graph_path = Path(settings.graph.persistence_path)
    if graph_path.exists():
        try:
            graph.load(graph_path)
            logger.info(f"Graph loaded: {graph.node_count} nodes, {graph.edge_count} edges.")
        except Exception as exc:
            logger.error(f"Failed to load graph: {exc}. Starting empty.")
    else:
        logger.warning(
            f"No graph file found at {graph_path}. "
            "Run: python -m rke.cli.main build"
        )

    # 3. Vector Index
    index_path = Path(settings.faiss.index_path)
    id_map_path = Path(settings.faiss.id_map_path)
    dim = embedder.dimension if embedder else 768
    vector_index = EntityVectorIndex(index_path=index_path, id_map_path=id_map_path, dimension=dim)
    if id_map_path.exists():
        try:
            vector_index.load()
            logger.info(f"Vector index loaded: {len(vector_index.id_map)} entities indexed.")
        except Exception as exc:
            logger.error(f"Failed to load vector index: {exc}")

    # 4. Reasoning Engine
    reasoning_engine = ReasoningEngine(
        settings=settings,
        graph=graph,
        embedder=embedder,
        vector_index=vector_index,
    )
    logger.info("API services ready.")
    yield
    logger.info("Shutting down API.")


# ─── App Factory ─────────────────────────────────────────────────

app = FastAPI(
    title="Agentic AI Research Knowledge Engine",
    description=(
        "REST API for structured Agentic AI knowledge graph queries, "
        "graph visualization, and deterministic reasoning."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.api.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Request / Response Models ────────────────────────────────────

class QueryRequest(BaseModel):
    query: str


class GraphResponse(BaseModel):
    nodes: List[Dict[str, Any]]
    edges: List[Dict[str, Any]]


class StatsResponse(BaseModel):
    node_count: int
    edge_count: int
    entity_type_distribution: Dict[str, int]
    relationship_type_distribution: Dict[str, int]
    papers_indexed: int
    graph_density: float


class HealthResponse(BaseModel):
    status: str
    graph_loaded: bool
    embedder_loaded: bool
    vector_index_loaded: bool
    node_count: int
    edge_count: int


class EntitySearchResult(BaseModel):
    id: str
    name: str
    type: str
    description: str
    score: float


# ─── Helpers ─────────────────────────────────────────────────────

def _graph_or_error() -> KnowledgeGraph:
    if not graph or graph.node_count == 0:
        raise HTTPException(
            status_code=503,
            detail="Knowledge graph is not loaded. Run: python -m rke.cli.main build"
        )
    return graph


def _node_to_cytoscape(node: NodeData) -> Dict[str, Any]:
    """Format a NodeData as a Cytoscape.js-compatible node dict."""
    main_contribution = ""
    if node.type == EntityType.PAPER and graph:
        contributions = []
        for n, e in graph.neighbors(node.id):
            if n.type == EntityType.CONTRIBUTION:
                stmt = n.properties.get("statement") or n.description
                if stmt:
                    contributions.append(stmt)
        if contributions:
            main_contribution = contributions[0]

    return {
        "data": {
            "id": node.id,
            "label": node.name,
            "type": node.type.value,
            "description": node.properties.get("abstract") or node.properties.get("description", ""),
            "aliases": node.aliases,
            "references": node.references,
            # Paper-specific fields
            "title": node.properties.get("title", node.name),
            "authors": node.properties.get("authors", []),
            "year": node.properties.get("year"),
            "venue": node.properties.get("venue"),
            "arxiv_id": node.properties.get("arxiv_id"),
            "abstract": node.properties.get("abstract", ""),
            "main_contribution": main_contribution,
            # Agent-specific
            "backbone_llm": node.properties.get("backbone_llm"),
            "capabilities": node.properties.get("capabilities", []),
            # Benchmark-specific
            "tasks": node.properties.get("tasks", []),
            # Generic
            **{k: v for k, v in node.properties.items()
               if k not in {"title", "authors", "year", "venue", "arxiv_id", "abstract",
                             "backbone_llm", "capabilities", "tasks", "description", "main_contribution"}},
        }
    }


def _edge_to_cytoscape(edge: EdgeData, idx: int) -> Dict[str, Any]:
    """Format an EdgeData as a Cytoscape.js-compatible edge dict."""
    return {
        "data": {
            "id": f"e{idx}-{edge.source}-{edge.relationship.value}-{edge.target}",
            "source": edge.source,
            "target": edge.target,
            "relationship": edge.relationship.value,
            "label": edge.relationship.value.replace("_", " ").title(),
            "confidence": round(edge.confidence, 2),
            "evidence": edge.evidence[:200] if edge.evidence else "",
            "reason": edge.reason,
            "paper_id": edge.paper_id,
        }
    }


# ─── Endpoints ───────────────────────────────────────────────────

@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs")


@app.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check():
    """
    System health check. Returns loaded state of all services.
    Use this to verify the API is ready before sending queries.
    """
    g = graph or KnowledgeGraph()
    return HealthResponse(
        status="ok",
        graph_loaded=g.node_count > 0,
        embedder_loaded=embedder is not None,
        vector_index_loaded=vector_index is not None and len(vector_index.id_map) > 0,
        node_count=g.node_count,
        edge_count=g.edge_count,
    )


@app.get("/api/v1/ontology", response_model=OntologyEntitySchema, tags=["Knowledge"])
async def get_ontology():
    """
    Retrieve the complete Agentic AI ontology schema.

    Returns all entity types, relationship types, and valid (source, relationship, target)
    triples defined in the system ontology.
    """
    return get_ontology_definition()


@app.get("/api/v1/stats", response_model=StatsResponse, tags=["Knowledge"])
async def get_stats():
    """
    Knowledge graph structural statistics.

    Returns node counts by type, edge counts by relationship, and graph density.
    """
    g = _graph_or_error()
    nc = g.node_count
    ec = g.edge_count
    density = round(ec / (nc * (nc - 1)), 6) if nc > 1 else 0.0
    papers = len(g.get_nodes_by_type(EntityType.PAPER))
    return StatsResponse(
        node_count=nc,
        edge_count=ec,
        entity_type_distribution=g.entity_type_distribution(),
        relationship_type_distribution=g.relationship_type_distribution(),
        papers_indexed=papers,
        graph_density=density,
    )


@app.get("/api/v1/papers", tags=["Papers"])
async def list_papers(
    limit: int = Query(50, ge=1, le=2000),
    offset: int = Query(0, ge=0),
    year: Optional[int] = None,
    venue: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Paginated list of all indexed research papers with metadata.

    Supports optional filtering by publication year and venue.
    """
    g = _graph_or_error()
    papers = g.get_nodes_by_type(EntityType.PAPER)

    # Apply filters
    if year:
        papers = [p for p in papers if p.properties.get("year") == year]
    if venue:
        papers = [p for p in papers if venue.lower() in str(p.properties.get("venue", "")).lower()]

    # Paginate
    paginated = papers[offset: offset + limit]

    return [
        {
            "id": p.id,
            "title": p.properties.get("title", p.name),
            "authors": p.properties.get("authors", []),
            "year": p.properties.get("year"),
            "venue": p.properties.get("venue"),
            "arxiv_id": p.properties.get("arxiv_id"),
            "abstract": (p.properties.get("abstract") or "")[:300],
            "source_count": len(p.references),
        }
        for p in paginated
    ]


@app.get("/api/v1/papers/{paper_id}", tags=["Papers"])
async def get_paper(paper_id: str) -> Dict[str, Any]:
    """
    Full details for a single paper node including neighbors in the graph.
    """
    g = _graph_or_error()
    node = g.get_node(paper_id)
    if not node:
        raise HTTPException(status_code=404, detail=f"Paper not found: {paper_id}")

    neighbors = [
        {
            "id": n.id,
            "name": n.name,
            "type": n.type.value,
            "relationship": e.relationship.value,
            "confidence": e.confidence,
        }
        for n, e in g.neighbors(paper_id)
    ]

    return {
        "id": node.id,
        "title": node.properties.get("title", node.name),
        "authors": node.properties.get("authors", []),
        "year": node.properties.get("year"),
        "venue": node.properties.get("venue"),
        "arxiv_id": node.properties.get("arxiv_id"),
        "doi": node.properties.get("doi"),
        "abstract": node.properties.get("abstract", ""),
        "aliases": node.aliases,
        "neighbors": neighbors,
    }


@app.get("/api/v1/papers/{paper_id}/neighbors", tags=["Papers"])
async def get_paper_neighbors(
    paper_id: str,
    relationship: Optional[str] = None,
    limit: int = Query(10, ge=1, le=100),
    offset: int = Query(0, ge=0),
) -> Dict[str, Any]:
    """
    Get neighbors of a paper, filtered by relationship type, paginated.
    If no relationship is specified, returns all relationships capped at the limit.
    """
    g = _graph_or_error()
    if not g.has_node(paper_id):
        raise HTTPException(status_code=404, detail=f"Paper not found: {paper_id}")

    all_connected = []

    # Outgoing edges
    for src, tgt, data in g._graph.out_edges(paper_id, data=True):
        neighbor = g.get_node(tgt)
        if neighbor:
            edge = EdgeData(
                source=src,
                target=tgt,
                relationship=data.get("relationship", RelationshipType.PROPOSES),
                confidence=data.get("confidence", 0.85),
                evidence=data.get("evidence", ""),
                reason=data.get("reason", ""),
                timestamp=data.get("timestamp", 0.0),
                paper_id=data.get("paper_id", ""),
            )
            all_connected.append((neighbor, edge))

    # Incoming edges
    for src, tgt, data in g._graph.in_edges(paper_id, data=True):
        neighbor = g.get_node(src)
        if neighbor:
            edge = EdgeData(
                source=src,
                target=tgt,
                relationship=data.get("relationship", RelationshipType.PROPOSES),
                confidence=data.get("confidence", 0.85),
                evidence=data.get("evidence", ""),
                reason=data.get("reason", ""),
                timestamp=data.get("timestamp", 0.0),
                paper_id=data.get("paper_id", ""),
            )
            all_connected.append((neighbor, edge))

    # Deduplicate edges by source-relationship-target key
    seen_keys = set()
    unique_connected = []
    for neighbor, edge in all_connected:
        edge_key = f"{edge.source}-{edge.relationship.value}-{edge.target}"
        if edge_key not in seen_keys:
            seen_keys.add(edge_key)
            unique_connected.append((neighbor, edge))

    if relationship:
        # Filter by relationship type
        filtered = [(n, e) for n, e in unique_connected if e.relationship.value.upper() == relationship.upper()]
        total = len(filtered)
        paginated = filtered[offset: offset + limit]

        nodes_out = []
        edges_out = []
        for idx, (n, e) in enumerate(paginated):
            nodes_out.append(_node_to_cytoscape(n))
            edges_out.append(_edge_to_cytoscape(e, idx + offset))

        return {
            "nodes": nodes_out,
            "edges": edges_out,
            "total": total,
            "has_more": offset + limit < total
        }
    else:
        # Group by relationship type, cap each at limit
        by_rel = {}
        for n, e in unique_connected:
            rel_name = e.relationship.value
            if rel_name not in by_rel:
                by_rel[rel_name] = []
            by_rel[rel_name].append((n, e))

        counts = {}
        nodes_out = []
        edges_out = []

        # Add the center paper node itself
        center_node = g.get_node(paper_id)
        if center_node:
            nodes_out.append(_node_to_cytoscape(center_node))

        edge_idx = 0
        for rel_name, items in by_rel.items():
            counts[rel_name] = len(items)
            for n, e in items[:limit]:
                nodes_out.append(_node_to_cytoscape(n))
                edges_out.append(_edge_to_cytoscape(e, edge_idx))
                edge_idx += 1

        # Deduplicate nodes list
        seen_nodes = set()
        dedup_nodes = []
        for n in nodes_out:
            nid = n["data"]["id"]
            if nid not in seen_nodes:
                seen_nodes.add(nid)
                dedup_nodes.append(n)

        return {
            "nodes": dedup_nodes,
            "edges": edges_out,
            "counts": counts
        }


@app.get("/api/v1/entities", tags=["Entities"])
async def list_entities(
    type_filter: Optional[str] = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> List[Dict[str, Any]]:
    """
    Paginated entity list, optionally filtered by entity type.

    Entity types: Agent, Method, Benchmark, Tool, Memory, Environment,
    PlanningStrategy, Dataset, Metric, ResearchProblem, etc.
    """
    g = _graph_or_error()
    nodes = g.get_all_nodes()
    if type_filter:
        nodes = [n for n in nodes if n.type.value.lower() == type_filter.lower()]
    paginated = nodes[offset: offset + limit]
    return [
        {
            "id": n.id,
            "name": n.name,
            "type": n.type.value,
            "description": n.properties.get("description") or n.properties.get("abstract", ""),
            "aliases": n.aliases[:5],
            "source_count": len(n.references),
        }
        for n in paginated
    ]


@app.get("/api/v1/entities/{entity_id}", tags=["Entities"])
async def get_entity(entity_id: str) -> Dict[str, Any]:
    """
    Full details for a specific entity node.
    """
    g = _graph_or_error()
    node = g.get_node(entity_id)
    if not node:
        raise HTTPException(status_code=404, detail=f"Entity not found: {entity_id}")

    neighbors_out = [
        {"id": n.id, "name": n.name, "type": n.type.value, "relationship": e.relationship.value}
        for n, e in g.neighbors(entity_id)
    ]
    neighbors_in = [
        {"id": n.id, "name": n.name, "type": n.type.value, "relationship": e.relationship.value}
        for n, e in g.predecessors(entity_id)
    ]

    return {
        "id": node.id,
        "name": node.name,
        "type": node.type.value,
        "description": node.properties.get("description") or node.properties.get("abstract", ""),
        "aliases": node.aliases,
        "references": node.references,
        "properties": node.properties,
        "outgoing": neighbors_out,
        "incoming": neighbors_in,
    }


@app.get("/api/v1/entities/{entity_id}/subgraph", response_model=GraphResponse, tags=["Entities"])
async def get_entity_subgraph(
    entity_id: str,
    hops: int = Query(2, ge=1, le=4),
) -> GraphResponse:
    """
    Return the N-hop neighbourhood subgraph centered on an entity.

    Use hops=1 for direct neighbors, hops=2 for extended context.
    """
    g = _graph_or_error()
    if not g.has_node(entity_id):
        raise HTTPException(status_code=404, detail=f"Entity not found: {entity_id}")

    sub = g.get_subgraph(entity_id, hops=hops)

    nodes = [_node_to_cytoscape(n) for n in sub.get_all_nodes()]
    edges = [_edge_to_cytoscape(e, i) for i, e in enumerate(sub.get_all_edges())]
    return GraphResponse(nodes=nodes, edges=edges)


@app.get("/api/v1/entities/{entity_id}/neighbors", tags=["Entities"])
async def get_entity_neighbors(entity_id: str) -> List[Dict[str, Any]]:
    """
    Direct outgoing + incoming neighbors of an entity.
    """
    g = _graph_or_error()
    if not g.has_node(entity_id):
        raise HTTPException(status_code=404, detail=f"Entity not found: {entity_id}")

    neighbors_out = [
        {
            "id": n.id,
            "name": n.name,
            "type": n.type.value,
            "relationship": e.relationship.value,
            "direction": "outgoing",
            "confidence": e.confidence,
            "evidence": e.evidence[:150],
        }
        for n, e in g.neighbors(entity_id)
    ]
    neighbors_in = [
        {
            "id": n.id,
            "name": n.name,
            "type": n.type.value,
            "relationship": e.relationship.value,
            "direction": "incoming",
            "confidence": e.confidence,
            "evidence": e.evidence[:150],
        }
        for n, e in g.predecessors(entity_id)
    ]
    return neighbors_out + neighbors_in


@app.get("/api/v1/knowledge/graph", response_model=GraphResponse, tags=["Visualization"])
async def get_full_graph() -> GraphResponse:
    """
    Full knowledge graph formatted for Cytoscape.js.

    Returns all nodes and edges. For large graphs (>500 nodes), prefer
    GET /api/v1/entities/{id}/subgraph for focused exploration.
    """
    g = _graph_or_error()
    nodes = [_node_to_cytoscape(n) for n in g.get_all_nodes()]
    edges = [_edge_to_cytoscape(e, i) for i, e in enumerate(g.get_all_edges())]
    return GraphResponse(nodes=nodes, edges=edges)


@app.get("/api/v1/search", tags=["Search"])
async def search_entities(
    q: str,
    type_filter: Optional[str] = None,
    limit: int = Query(10, ge=1, le=50),
) -> List[Dict[str, Any]]:
    """
    Semantic + substring entity search.

    Combines exact substring matching with FAISS vector similarity.
    Returns the top N most relevant entities for the query.
    """
    g = _graph_or_error()
    results: Dict[str, float] = {}

    # 1. Substring match (fast, catches exact known names)
    q_lower = q.lower()
    for node in g.get_all_nodes():
        if type_filter and node.type.value.lower() != type_filter.lower():
            continue
        if q_lower in node.name.lower() or any(q_lower in a.lower() for a in node.aliases):
            results[node.id] = 1.0

    # 2. Semantic match via vector index
    if embedder and vector_index and len(vector_index.id_map) > 0:
        try:
            import numpy as np
            q_emb = embedder.embed(q)
            matches = vector_index.search(q_emb, top_k=limit * 2)
            for ent_id, score in matches:
                if ent_id not in results:
                    node = g.get_node(ent_id)
                    if node and (not type_filter or node.type.value.lower() == type_filter.lower()):
                        results[ent_id] = float(score)
        except Exception as exc:
            logger.warning(f"Semantic search error: {exc}")

    # Sort by score descending and return top results
    sorted_ids = sorted(results.items(), key=lambda x: x[1], reverse=True)[:limit]
    output = []
    for ent_id, score in sorted_ids:
        node = g.get_node(ent_id)
        if node:
            output.append({
                "id": node.id,
                "name": node.name,
                "type": node.type.value,
                "description": node.properties.get("description") or node.properties.get("abstract", "")[:200],
                "score": round(score, 3),
            })
    return output


@app.post("/api/v1/reasoning/query", response_model=ReasoningResult, tags=["Reasoning"])
async def submit_reasoning_query(request: QueryRequest):
    """
    Submit a research question to the Agentic AI Reasoning Engine.

    The engine performs deterministic graph traversal starting from matched
    entities, follows relationship chains, collects evidence, and returns
    a structured reasoning result with confidence, evidence, and related papers.

    Example queries:
    - "Compare ReAct and Reflexion"
    - "How do modern agents implement memory?"
    - "Which benchmarks evaluate coding agents?"
    - "What research gaps exist in multi-agent collaboration?"
    """
    if not reasoning_engine:
        raise HTTPException(status_code=503, detail="Reasoning engine not initialized.")
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query must not be empty.")

    try:
        result = reasoning_engine.query(request.query)
        return result
    except Exception as exc:
        logger.error(f"Reasoning query failed: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Reasoning error: {exc}")
