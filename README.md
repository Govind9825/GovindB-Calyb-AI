# Agentic AI Research Knowledge Engine

<div align="center">

**An explicit knowledge representation system for Agentic AI research.**

*Not a chatbot. Not a RAG system. Not a search engine.*

[![Python](https://img.shields.io/badge/Python-3.11+-blue?style=flat-square&logo=python)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-green?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18-blue?style=flat-square&logo=react)](https://react.dev)
[![Claude](https://img.shields.io/badge/Claude-Sonnet%204.5-orange?style=flat-square)](https://anthropic.com)
[![License](https://img.shields.io/badge/License-MIT-gray?style=flat-square)](LICENSE)

</div>

---

## What is this?

The Research Knowledge Engine transforms a curated corpus of Agentic AI research papers into an **explicit, typed knowledge graph** that can be traversed, queried, and reasoned over.

The system extracts structured entities and relationships from papers using Claude Sonnet 4.5, normalizes them into a canonical knowledge representation, and builds a typed graph that respects a domain-specific ontology.

When you ask a research question, the engine traverses this graph following typed edges, collects evidence chains, and returns a structured answer with full provenance — not a hallucinated synthesis.

## What it is NOT

| This IS | This is NOT |
|---------|-------------|
| Explicit typed knowledge graph | RAG (retrieval-augmented generation) |
| Deterministic graph traversal | A chatbot or generative AI |
| Evidence-backed reasoning | A semantic search engine |
| Ontology-validated relationships | GraphRAG / embedding-based reasoning |
| Structured extraction from papers | A document summarizer |

---

## Architecture

```
┌────────────────────────────────────────────────────────────────┐
│                    Research Papers (PDF)                        │
│                    50-70 Agentic AI Papers                      │
└─────────────────────────┬──────────────────────────────────────┘
                           │
                     ┌─────▼──────┐
                     │  Ingestion  │  pdfminer / pdfplumber
                     │   Parser    │  Section extraction
                     └─────┬──────┘
                           │ ParsedPaper
                     ┌─────▼──────┐
                     │ Extraction  │  Claude Sonnet 4.5
                     │  Service    │  Structured JSON output
                     └─────┬──────┘
                           │ PaperExtraction (Pydantic)
                     ┌─────▼──────┐
                     │ Normalizer  │  Exact match → Fuzzy → Semantic
                     │  + Registry │  Canonical entity deduplication
                     └─────┬──────┘
                           │ EntityRegistry
                     ┌─────▼──────┐
                     │    Graph    │  NetworkX MultiDiGraph
                     │   Builder   │  Ontology-validated edges
                     └─────┬──────┘
                           │ KnowledgeGraph
              ┌────────────┼─────────────┐
              │            │             │
       ┌──────▼───┐  ┌─────▼─────┐  ┌──▼──────────┐
       │ Semantic  │  │ Reasoning │  │   REST API  │
       │  Index    │  │  Engine   │  │  (FastAPI)  │
       │  (FAISS)  │  │  (BFS)    │  │             │
       └──────┬───┘  └─────┬─────┘  └──┬──────────┘
              │            │            │
              └────────────▼────────────┘
                           │
                    ┌──────▼───────┐
                    │   Frontend   │
                    │   (React)    │
                    │  4-page UI   │
                    └──────────────┘
```

## Codebase Map & File Flowchart

Here is the flowchart showing how the files and modules connect across the codebase:

```mermaid
graph TD
    subgraph backend [Backend Architecture: src/rke]
        config[config.py] --> logger[configure_logging]
        cli[cli/main.py] --> loader[ingestion/loader.py]
        loader --> parser[ingestion/parser.py]
        cli --> extractor[extraction/extractor.py]
        extractor --> schema[extraction/schema.py]
        extractor --> prompt[prompts/extraction_prompt.txt]
        cli --> normalizer[normalization/normalization.py]
        cli --> builder[graph/builder.py]
        builder --> kg[graph/knowledge_graph.py]
        cli --> indexer[semantic/index.py]
        indexer --> embedder[semantic/embedder.py]
        
        api[api/main.py] --> engine[reasoning/engine.py]
        engine --> kg
        engine --> indexer
    end
    
    subgraph frontend [React Frontend: src]
        apiClient[lib/api.ts] --> pages[Pages]
        pages --> Dashboard[pages/Dashboard.tsx]
        pages --> Assistant[pages/ResearchAssistant.tsx]
        pages --> GraphPage[pages/KnowledgeGraphPage.tsx]
        pages --> OntologyExplorer[pages/OntologyExplorer.tsx]
        GraphPage --> Canvas[components/GraphCanvas.tsx]
    end
    
    apiClient -.-> |HTTP requests| api
```

### Module Descriptions

#### Backend (`backend/src/rke`)
* **[config.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/config.py)**: Centralized configuration manager. Loads YAML settings, wires dotenv, and unsets conflicting system overrides.
* **[cli/main.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/cli/main.py)**: CLI command dispatcher. Runs the parallel ThreadPoolExecutor PDF-to-graph build command.
* **[ingestion/loader.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/ingestion/loader.py)**: Paper loader. Scans directory for PDFs, handles cached state, and handles batch parsing.
* **[ingestion/parser.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/ingestion/parser.py)**: Parses PDF metadata, sections, and abstracts from PDFs.
* **[extraction/extractor.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/extraction/extractor.py)**: structured JSON extractions via Claude API with Tenacity exponential-backoff retries.
* **[extraction/schema.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/extraction/schema.py)**: Pydantic V2 schemas representing the target JSON mapping.
* **[normalization/normalization.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/normalization/normalization.py)**: Normalizes entity names using exact, fuzzy, and embedding-based similarity lookup.
* **[graph/knowledge_graph.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/graph/knowledge_graph.py)**: Wrapper class around the NetworkX MultiDiGraph database representing typed entities and edges.
* **[graph/builder.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/graph/builder.py)**: Builds the NetworkX graph and validates all edges against ontology constraints.
* **[semantic/index.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/semantic/index.py)**: FAISS Index Flat IP wrapper that holds entity name/description vector lookups.
* **[semantic/embedder.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/semantic/embedder.py)**: CPU-based SentenceTransformer wrapper (utilizing `BAAI/bge-base-en-v1.5`).
* **[reasoning/engine.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/reasoning/engine.py)**: Local BFS-traversal reasoning engine. Harvests graph evidence chains and optionally formats them via Claude.
* **[api/main.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/api/main.py)**: FastAPI web app exposing graph search, stats, details, and query reasoning endpoints.

#### Frontend (`frontend/src`)
* **[lib/api.ts](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/lib/api.ts)**: Centralized HTTP client fetching API paths.
* **[lib/entityColors.ts](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/lib/entityColors.ts)**: Config maps routing background colors to each of the 22 ontology entity types.
* **[components/GraphCanvas.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/components/GraphCanvas.tsx)**: Cytoscape.js rendering canvas supporting zoom, pan, select, hover, and highlight sync.
* **[pages/Dashboard.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/Dashboard.tsx)**: System stats panel showing type/relation distributions and quick suggestions.
* **[pages/ResearchAssistant.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/ResearchAssistant.tsx)**: Dialog panel exposing query input and evidence node highlight overlays.
* **[pages/KnowledgeGraphPage.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/KnowledgeGraphPage.tsx)**: Explorer canvas. Focuses on Paper nodes by default with side panel checkboxes to dynamically expand relationships.
* **[pages/OntologyExplorer.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/OntologyExplorer.tsx)**: Reference dictionary containing valid ontology rules, aliases, and specific properties.

---

## Domain: Agentic AI Research

The knowledge graph focuses specifically on the Agentic AI research domain, organized into 10 research threads:

| Category | Papers | Key Concepts |
|----------|--------|-------------|
| **Foundations** | ReAct, Toolformer, MRKL | Tool augmentation, reasoning loops |
| **Planning** | Tree of Thoughts, Graph of Thoughts, RAP | Planning strategies, search |
| **Memory** | MemGPT, Generative Agents, RET-LLM | Memory types, external storage |
| **Multi-Agent** | AutoGen, MetaGPT, CAMEL, ChatDev | Collaboration, roles, debate |
| **Coding Agents** | SWE-agent, OpenHands, CodeAct, Agentless | Software engineering tasks |
| **Reflection** | Reflexion, LATS, CRITIC, Self-Refine | Self-improvement, critique |
| **Long Context** | LongAgent, MemoryBank, ReadAgent | Context extension |
| **Benchmarks** | SWE-bench, AgentBench, GAIA, WebArena | Evaluation environments |
| **Safety** | Agent safety surveys, prompt injection | Robustness, security |
| **Surveys** | LLM Agent surveys, overviews | Research landscape |

## Ontology

The system uses a hand-crafted domain ontology with 22 entity types and 23 relationship types.

**Key Entity Types:**
- `Agent` — Autonomous LLM-based agent systems (ReAct, AutoGen, SWE-agent)
- `Benchmark` — Evaluation benchmarks (SWE-bench, AgentBench, GAIA)
- `Tool` — External tools callable by agents (Python REPL, Search Engine)
- `Memory` — Memory mechanisms (episodic, semantic, external)
- `Environment` — Task environments (WebArena, SWE-bench environment)
- `PlanningStrategy` — Planning approaches (Tree of Thoughts, ReAct loop)
- `Method` — Algorithmic methods and architectures
- `ResearchGap` — Open problems identified in literature
- `Paper` — Root research paper entities

**Key Relationship Types:**
- `PROPOSES` — Paper introduces an agent or method
- `IMPLEMENTS` — Agent implements a planning strategy
- `USES_TOOL` — Agent uses an external tool
- `HAS_MEMORY` — Agent employs a memory mechanism
- `EVALUATED_ON` — Method evaluated on a benchmark
- `OUTPERFORMS` — Comparative performance claim
- `BUILDS_ON` — Method extends a prior method
- `IDENTIFIES_GAP` — Paper identifies a research gap

## Setup & Installation

### Prerequisites
- Python 3.11+
- Node.js 18+
- Anthropic API key

### Backend

```bash
cd research-knowledge-engine

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # macOS/Linux

# Install dependencies
pip install -e ".[dev]"

# Configure API key
cp .env.example .env
# Edit .env and add: ANTHROPIC_API_KEY=your-key-here
```

### Frontend

```bash
cd frontend
npm install
```

## Building the Knowledge Graph

```bash
# Step 1: Download curated corpus (50+ Agentic AI papers)
python scripts/fetch_curated_corpus.py --delay 3.0

# Step 2: Build the knowledge graph (runs Claude extraction)
python -m rke.cli.main build

# Optional: Force re-extraction (ignores cache)
python -m rke.cli.main build --force

# Optional: Custom batch settings
python -m rke.cli.main build --batch-size 5 --batch-delay 10.0
```

### Incremental Updates

```bash
# Add a single new paper without full rebuild
python -m rke.cli.main add-paper path/to/new_paper.pdf
```

## Running the System

```bash
# Terminal 1: Start the backend API
python -m uvicorn rke.api.main:app --reload --host 0.0.0.0 --port 8000

# Terminal 2: Start the frontend
cd frontend && npm run dev

# Open: http://localhost:5173
```

## CLI Commands

```bash
# Build the knowledge graph from scratch
python -m rke.cli.main build

# View graph statistics
python -m rke.cli.main stats

# Query the reasoning engine
python -m rke.cli.main query "Compare ReAct and Reflexion"

# Inspect intermediate artifacts
python -m rke.cli.main inspect paper "Attention Is All You Need"
python -m rke.cli.main inspect extraction "BERT"
python -m rke.cli.main inspect entity "ReAct"

# Add a single paper incrementally
python -m rke.cli.main add-paper data/papers/new_paper.pdf
```

## Example Queries

The reasoning engine answers questions by traversing the knowledge graph:

```
"Compare ReAct and Reflexion"
→ Finds both agents, traverses BUILDS_ON and OUTPERFORMS edges,
  collects evaluations, returns evidence-backed comparison

"How do modern agents implement memory?"
→ Finds Memory nodes, follows HAS_MEMORY edges from Agent nodes,
  returns memory mechanism taxonomy with paper citations

"Which benchmarks evaluate coding agents?"
→ Finds SWE-bench, AgentBench, HumanEval via EVALUATED_ON edges,
  returns benchmark comparison with supported tasks and metrics

"What research gaps exist in multi-agent collaboration?"
→ Traverses ResearchGap nodes from relevant papers,
  returns structured list of open problems with source papers
```

## Frontend Pages

| Page | Description |
|------|-------------|
| **Overview** | Corpus stats, entity distribution, recent papers, suggestion chips |
| **Research Assistant** | Chat interface + synchronized graph highlighting |
| **Knowledge Graph** | Full-screen interactive Cytoscape.js graph |
| **Ontology Explorer** | Entity browser, relationship rules, valid triple table |

## Key Design Decisions

See [`docs/approach.md`](docs/approach.md) for detailed rationale.

1. **No RAG** — Documents are never chunked and embedded. Only canonical entity names and descriptions are embedded.
2. **Ontology-first** — All entity types and relationships are defined by humans, not by the LLM.
3. **Deterministic reasoning** — Graph traversal follows typed edges; results are reproducible.
4. **LLM as extractor only** — Claude only reads paper text and produces structured JSON. It never designs the ontology or infers relationships.
5. **LLM as formatter** — Claude optionally formats the final answer prose, using only evidence collected from the graph.
6. **Incremental graph** — New papers are merged into the existing graph without full rebuilds.

## Project Structure

```
research-knowledge-engine/
├── backend/
│   └── src/rke/
│       ├── api/          FastAPI application
│       ├── cli/          Typer CLI
│       ├── config.py     Centralized settings
│       ├── extraction/   Claude extraction service + prompts
│       ├── graph/        KnowledgeGraph + GraphBuilder
│       ├── ingestion/    PDF parsing
│       ├── normalization/ Entity deduplication
│       ├── ontology/     Domain ontology (single source of truth)
│       ├── reasoning/    Graph traversal engine
│       └── semantic/     FAISS vector index
├── config/
│   └── settings.yaml     System configuration
├── data/
│   ├── papers/           PDF corpus
│   ├── extractions/      Cached Claude extraction JSONs
│   └── embeddings/       FAISS index files
├── docs/                 Architecture documentation
├── frontend/
│   └── src/
│       ├── pages/        Dashboard, Assistant, Graph, Ontology
│       ├── components/   GraphCanvas, reusable components
│       ├── lib/          API client, entity colors
│       └── types/        TypeScript interfaces
├── knowledge/            Built graph files
├── scripts/              Corpus download scripts
└── tests/                Test suite
```

---

*Built as a portfolio project demonstrating production-grade software architecture for AI research tooling.*
