# System Architecture

## Overview

The Research Knowledge Engine is a multi-layer system. Each layer has a single responsibility, a clean interface, and well-defined inputs and outputs. No layer bypasses another.

```
┌─────────────────────────────────────────────────────────────┐
│                    User Interface (React)                    │
│      Graph Visualizer │ Chat Assistant │ Ontology Explorer   │
└─────────────────────────────┬───────────────────────────────┘
                              │ REST API (FastAPI)
┌─────────────────────────────▼───────────────────────────────┐
│                      Backend API Layer                       │
│   /knowledge  /query  /graph  /search  /stats  /reasoning   │
└────────────┬──────────────┬──────────────────────────────────┘
             │              │
    ┌────────▼────────┐  ┌──▼────────────────────────────────┐
    │ Reasoning Engine│  │ Knowledge Graph (NetworkX + typed) │
    │                 │  │                                    │
    │ Intent          │  │ Nodes: typed, embedded, versioned  │
    │ Ontology Map    │◄─┤ Edges: confident, evidenced        │
    │ Sem. Expand     │  │                                    │
    │ Graph Traversal │  └──▲────────────────────────────────┘
    │ Evidence Agg.   │     │ build
    │ Confidence Rank │  ┌──┴────────────────────────────────┐
    │ Struct. Output  │  │        Normalization Layer         │
    └─────────────────┘  │ Alias resolve, dedup, canon. IDs  │
                         └──▲────────────────────────────────┘
                            │ normalized entities
                         ┌──┴────────────────────────────────┐
                         │      Knowledge Extraction          │
                         │ Claude Sonnet 4 → strict JSON      │
                         │ Pydantic validation                │
                         └──▲────────────────────────────────┘
                            │ paper text
                         ┌──┴────────────────────────────────┐
                         │        Paper Ingestion             │
                         │ PDF parse, metadata, caching       │
                         └──▲────────────────────────────────┘
                            │ PDF files
                         ┌──┴────────────────────────────────┐
                         │       Data Sources                 │
                         │ arXiv fetcher · Local PDFs         │
                         └───────────────────────────────────┘

                         ┌───────────────────────────────────┐
                         │       Semantic Layer               │
                         │ (runs AFTER graph is built)        │
                         │ BAAI/bge-base · FAISS index        │
                         │ entity embeddings only             │
                         └───────────────────────────────────┘
```

---

## Component Descriptions

### 1. Paper Ingestion

**Responsibility**: Load PDFs, extract raw text and metadata, detect changes.

**Key Decisions**:
- Uses `pdfplumber` for primary extraction (best for text-heavy academic papers)
- Falls back to `PyMuPDF` for papers with complex layouts
- SHA-256 hash-based caching prevents re-processing unchanged papers
- Splits paper into sections (Abstract, Introduction, Method, Results, etc.) using heuristic header detection

**Inputs**: PDF files or arXiv IDs  
**Outputs**: `ParsedPaper` objects with raw text, section breakdown, and metadata

---

### 2. Knowledge Extraction

**Responsibility**: Transform raw paper text into structured, validated JSON.

**Key Decisions**:
- Claude Sonnet 4 is used exclusively as a structured extraction tool
- The prompt contains the full JSON schema and strict instructions
- Temperature = 0.0 for deterministic extraction
- Pydantic V2 validates every output field before storage
- Failed extractions are logged and retried (max 3 times) — never silently ignored

**What the LLM does**: Read text → fill JSON schema  
**What the LLM does NOT do**: Design ontology, create relationships, reason, generate answers

**Inputs**: Section text from `ParsedPaper`  
**Outputs**: `PaperExtraction` Pydantic model stored as JSON

---

### 3. Normalization

**Responsibility**: Merge, deduplicate, and create canonical entities across papers.

**Key Decisions**:
- 100% deterministic — no LLM, no randomness
- Alias resolution uses three strategies in order:
  1. Exact string match (fastest)
  2. Rule-based patterns (acronym expansion, abbreviations)
  3. Embedding cosine similarity (threshold configurable, default 0.85)
- Every canonical entity gets a stable UUID that persists across rebuilds

**Inputs**: Multiple `PaperExtraction` JSONs  
**Outputs**: `EntityRegistry` with canonical entities and alias maps

---

### 4. Knowledge Graph

**Responsibility**: Represent all entities and relationships as a queryable graph.

**Key Decisions**:
- Built on NetworkX DiGraph with a typed abstraction layer
- Raw NetworkX is NEVER exposed to other layers (all access through `KnowledgeGraph` API)
- Every edge carries: relationship type, confidence, reason, evidence text, source paper ID, timestamp
- Every node carries: entity type, canonical ID, aliases, properties, embedding reference, creation timestamp
- Graph is persisted in two formats: pickle (fast load) and JSON (human readable)

**Inputs**: `EntityRegistry` from normalization  
**Outputs**: `KnowledgeGraph` instance

---

### 5. Semantic Layer

**Responsibility**: Enable semantic similarity search over entities.

**Key Decisions**:
- Embeddings are generated AFTER the graph is built (entities are stable)
- Only entity names and descriptions are embedded — NOT document chunks
- Model: `BAAI/bge-base-en-v1.5` runs fully locally
- FAISS Flat index for exact cosine search
- Used by the reasoning engine for: synonym detection, unseen concept mapping, fuzzy entity lookup

**Inputs**: All canonical entities from `KnowledgeGraph`  
**Outputs**: FAISS index + entity ID map

---

### 6. Reasoning Engine

**Responsibility**: Answer research questions by reasoning over the graph.

This is the most complex component. It processes queries in a structured pipeline:

```
Query (natural language)
      │
      ▼
Intent Classifier
      │  Classifies into: METHOD_SEARCH, COMPARISON, GAP_FINDING,
      │  AUTHOR_SEARCH, DATASET_SEARCH, TREND_ANALYSIS
      ▼
Ontology Mapper
      │  Maps query terms to ontology entity types and
      │  known entity IDs
      ▼
Semantic Expander
      │  Uses FAISS to find related entities not found
      │  by exact match
      ▼
Graph Traversal
      │  BFS/DFS with depth limits and confidence thresholds
      │  Traversal strategy depends on intent
      ▼
Evidence Aggregator
      │  Collects all supporting evidence chains
      │  Deduplicates evidence from multiple papers
      ▼
Confidence Ranker
      │  Scores each finding by:
      │  - Edge confidence
      │  - Evidence count
      │  - Traversal depth (decay)
      │  - Source paper count
      ▼
Structured Output
      │  ReasoningResult with findings, evidence, sources
      ▼
Optional LLM Formatting
      │  Claude formats the structured output as readable prose
      │  (only if requested — the graph result is primary)
```

---

### 7. FastAPI Backend

**Responsibility**: Expose all engine capabilities via REST API.

Routes:
- `GET /api/v1/knowledge/entities` — list all entities
- `GET /api/v1/knowledge/entity/{id}` — entity details
- `GET /api/v1/knowledge/graph` — full graph for visualization
- `GET /api/v1/knowledge/subgraph/{entity_id}` — n-hop subgraph
- `POST /api/v1/reasoning/query` — submit a research question
- `GET /api/v1/stats` — graph statistics
- `GET /api/v1/search` — semantic entity search

---

### 8. React Frontend

**Three pages**:

1. **Graph Explorer** — Cytoscape.js visualization of the full knowledge graph. Supports: search, expand, collapse, filter by type, highlight reasoning paths.

2. **Research Assistant** — Chat-like interface backed by the Reasoning Engine. Responses include evidence chains and highlighted graph traversal paths.

3. **Ontology Explorer** — Browse all entity types, relationships, and their occurrences in the graph.

---

## Data Flow Summary

| Stage | Input | Output | Storage |
|---|---|---|---|
| Ingestion | PDF | ParsedPaper | `data/cache/` |
| Extraction | ParsedPaper | PaperExtraction | `data/extractions/` |
| Normalization | PaperExtractions | EntityRegistry | in-memory |
| Graph Build | EntityRegistry | KnowledgeGraph | `knowledge/graph.pkl` |
| Semantic | KnowledgeGraph | FAISS index | `data/embeddings/` |
| Reasoning | Query | ReasoningResult | — |
| API | HTTP Request | JSON | — |

---

## Technology Choices Rationale

| Choice | Reason |
|---|---|
| Claude Sonnet 4 | Best structured JSON extraction quality; supports tool use / JSON mode |
| BAAI/bge-base | Strong sentence-level embeddings, runs fully locally, MIT license |
| FAISS | Battle-tested, no server required, supports large-scale search |
| NetworkX | Standard Python graph library; our abstraction layer hides complexity |
| Pydantic V2 | Fast validation, excellent error messages, native Python types |
| FastAPI | Modern async framework, automatic OpenAPI docs |
| Cytoscape.js | Most mature graph visualization library for web |
| Typer + Rich | Type-safe CLI with beautiful terminal output |
