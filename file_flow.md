# System execution & File Flow Map

This document describes how data and execution flow through the files of the **Agentic AI Research Knowledge Engine** during both the **Knowledge Graph Construction** pipeline and the **Query Reasoning** pipeline.

---

## 1. Pipeline 1: Knowledge Graph Construction (Ingestion to DB)

This flow is executed when running the build command:
```bash
python -m rke.cli.main build
```
Below is the execution flowchart showing how raw PDFs are transformed into the structured knowledge representation:

```mermaid
graph TD
    pdf[Raw PDFs in data/papers/]
    cli[backend/src/rke/cli/main.py]
    loader[backend/src/rke/ingestion/loader.py]
    parser[backend/src/rke/ingestion/parser.py]
    extractor[backend/src/rke/extraction/extractor.py]
    schema[backend/src/rke/extraction/schema.py]
    normalizer[backend/src/rke/normalization/normalization.py]
    builder[backend/src/rke/graph/builder.py]
    kg[backend/src/rke/graph/knowledge_graph.py]
    embed[backend/src/rke/semantic/embedder.py]
    index[backend/src/rke/semantic/index.py]
    db[knowledge/graph.pkl]
    faiss[data/embeddings/entity_index.faiss]

    pdf --> loader
    cli --> |1. Discover & Load| loader
    loader --> |2. Parse text blocks| parser
    cli --> |3. Extract JSON schema| extractor
    extractor --> |Uses rules| schema
    cli --> |4. Resolve entities| normalizer
    cli --> |5. Validate ontology edges| builder
    builder --> |Mutates| kg
    kg --> |6. Save state| db
    cli --> |7. Compute vectors| embed
    cli --> |8. Build FAISS index| index
    index --> |Persists index| faiss
```

### Flow Steps & File Roles:
1. **[cli/main.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/cli/main.py)** triggers the pipeline.
2. **[ingestion/loader.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/ingestion/loader.py)** scans `data/papers/` for PDFs and manages parsing cache states.
3. **[ingestion/parser.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/ingestion/parser.py)** parses PDFs into structured JSON blocks (`abstract`, `methodology`, `evaluation`) using local text extractions.
4. **[extraction/extractor.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/extraction/extractor.py)** takes parsed text blocks and sends them to Claude Sonnet to output structured JSON representations conforming to our schema.
5. **[extraction/schema.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/extraction/schema.py)** defines the Pydantic validation structures representing our domain-specific ontology entities.
6. **[normalization/normalization.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/normalization/normalization.py)** dedupes entities matching string case-insensitive, fuzzy string distances, and semantic vector similarity checks.
7. **[graph/builder.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/graph/builder.py)** processes the deduped entities and extractions, validates relationships against ontology edge constraints, and loads them into the graph.
8. **[graph/knowledge_graph.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/graph/knowledge_graph.py)** is the NetworkX container holding the graph model (`NodeData`/`EdgeData`) and handles pickle saving/loading.
9. **[semantic/embedder.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/semantic/embedder.py)** loads the `BAAI/bge-base-en-v1.5` embeddings model.
10. **[semantic/index.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/semantic/index.py)** builds and writes the FAISS vector index flat IP store to enable semantic searches on queries.

---

## 2. Pipeline 2: Query Reasoning Flow (User Input to Output UI)

This flow is executed when a user inputs a natural language query in the chat UI:

```mermaid
graph TD
    ui[frontend/src/pages/ResearchAssistant.tsx]
    client[frontend/src/lib/api.ts]
    api[backend/src/rke/api/main.py]
    engine[backend/src/rke/reasoning/engine.py]
    index[backend/src/rke/semantic/index.py]
    kg[backend/src/rke/graph/knowledge_graph.py]
    canvas[frontend/src/components/GraphCanvas.tsx]

    ui --> |1. Send Query| client
    client --> |2. POST /api/v1/reason| api
    api --> |3. Delegate query| engine
    engine --> |4. Map words to nodes| index
    engine --> |5. BFS Traversal & Extract Gaps| kg
    engine --> |6. Synthesize Factual Response| engine
    engine --> |7. Return JSON ReasoningResult| api
    api --> |8. Response HTTP JSON| client
    client --> |9. Set state| ui
    ui --> |10. Highlight sub-graph| canvas
```

### Flow Steps & File Roles:
1. **[ResearchAssistant.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/ResearchAssistant.tsx)** renders the chat panel and sends input queries.
2. **[api.ts](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/lib/api.ts)** issues a `POST` request to `/api/v1/reason`.
3. **[api/main.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/api/main.py)** handles the request and invokes `ReasoningEngine.query()`.
4. **[reasoning/engine.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/reasoning/engine.py)**:
   - Identifies the query intent.
   - Leverages **[semantic/index.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/semantic/index.py)** to resolve search terms to canonical entity nodes.
   - Performs BFS traversal through **[graph/knowledge_graph.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/graph/knowledge_graph.py)** to trace relationship paths up to 4 hops.
   - Collects evidence and gap notes, and synthesizes a direct, description-rich prose answer without hallucinations.
5. **[api/main.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/api/main.py)** returns the structured `ReasoningResult` (comprising text answer, confidence, papers list, plus a list of traversed node IDs and edge IDs).
6. **[ResearchAssistant.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/ResearchAssistant.tsx)** updates state, displaying the formatted answer and embedding the live **[GraphCanvas.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/components/GraphCanvas.tsx)**, which highlights only the traversed nodes and relationship lines on the Cytoscape canvas.

---

## 3. Directory Code Map (File Responsibilities)

### Backend Services (`backend/src/rke`)

| Filename | Purpose |
|----------|---------|
| **[config.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/config.py)** | Initializes and validates configuration parameters loaded from `config/settings.yaml` and environment variables. |
| **[cli/main.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/cli/main.py)** |Typer Command Line Interface defining build pipelines, graph stats inspections, and interactive CLI query reasoning. |
| **[ingestion/loader.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/ingestion/loader.py)** | Scans folders, handles database cache verification, and feeds PDF binaries into the parsing pipeline. |
| **[ingestion/parser.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/ingestion/parser.py)** | Uses `pdfplumber` to extract metadata and section content from raw scientific articles. |
| **[extraction/extractor.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/extraction/extractor.py)** | Orchestrates Anthropic Claude Sonnet structure extraction. |
| **[extraction/schema.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/extraction/schema.py)** | Defines strictly-validated Pydantic V2 schemas representing our domain ontology schema representation. |
| **[normalization/normalization.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/normalization/normalization.py)** | Resolves synonym aliases and fuzzy/exact/semantic entity duplicates. |
| **[graph/knowledge_graph.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/graph/knowledge_graph.py)** | Graph database container wrapping a NetworkX MultiDiGraph, validating node IDs and edge types. |
| **[graph/builder.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/graph/builder.py)** | Wires entities, structural elements (Findings/Contributions), and validated relationships into a unified graph structures. |
| **[semantic/embedder.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/semantic/embedder.py)** | Simple embedding model loader (`BAAI/bge-base-en-v1.5`). |
| **[semantic/index.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/semantic/index.py)** | FAISS IP flat index wrapper for vector retrieval. |
| **[reasoning/engine.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/reasoning/engine.py)** | Intent classifier, path traversal BFS engine, and prose narrative synthesis builder. |
| **[api/main.py](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/backend/src/rke/api/main.py)** | FastAPI routing layer exposing REST endpoints to interact with the frontend client. |

### Frontend UI Modules (`frontend/src`)

| Filename | Purpose |
|----------|---------|
| **[lib/api.ts](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/lib/api.ts)** | HTTP client that maps and handles all endpoints connecting to the FastAPI server. |
| **[lib/entityColors.ts](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/lib/entityColors.ts)** | Configures color mappings for each entity type in the ontology. |
| **[components/GraphCanvas.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/components/GraphCanvas.tsx)** | Renders the Cytoscape canvas, manages highlights, selection states, custom styles, and hover tooltips. |
| **[pages/Dashboard.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/Dashboard.tsx)** | Renders ontology metrics, entity distribution graphs, and stats summaries. |
| **[pages/ResearchAssistant.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/ResearchAssistant.tsx)** | A chat-focused view for testing natural language queries with live highlight links. |
| **[pages/KnowledgeGraphPage.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/KnowledgeGraphPage.tsx)** | An interactive explorer allowing custom relationship filtering and dynamic neighbor expansions. |
| **[pages/OntologyExplorer.tsx](file:///d:/Calyb/Research%20Knowledge/research-knowledge-engine/frontend/src/pages/OntologyExplorer.tsx)** | Glossary displaying entities, validation criteria, and relationships. |
