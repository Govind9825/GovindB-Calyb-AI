# Pipeline Design

This document details the step-by-step pipeline of the Research Knowledge Engine, showing the transformation of data at each stage.

---

## Complete Pipeline Flow

```
Raw PDFs / arXiv Fetcher
         │
         ▼ (Phase 4: Ingestion)
┌─────────────────────────────────┐
│ ParsedPaper Object              │
│ - SHA-256 hash                  │
│ - Raw text metadata             │
│ - Structural sections           │
└────────┬────────────────────────┘
         │
         ▼ (Phase 5: Extraction)
┌─────────────────────────────────┐
│ Extraction Schema Validation    │
│ - Claude Sonnet 4 structured JSON│
│ - Pydantic verification         │
│ - Section-by-section merge      │
└────────┬────────────────────────┘
         │
         ▼ (Phase 6: Normalization)
┌─────────────────────────────────┐
│ Normalized Entity Registry      │
│ - Canonical Entity IDs (UUIDs)  │
│ - Alias Resolution (cosine sim) │
│ - Deduplicated relations        │
└────────┬────────────────────────┘
         │
         ▼ (Phase 7: Graph Construction)
┌─────────────────────────────────┐
│ NetworkX Typed Graph            │
│ - Directed edges (Typed)        │
│ - Node metadata + references    │
│ - Edge confidence & evidence    │
└────────┬────────────────────────┘
         │
         ▼ (Phase 8: Semantic Layer)
┌─────────────────────────────────┐
│ FAISS Entity Index              │
│ - BAAI/bge-base entity vectors   │
│ - Fast top-k synonym expansion   │
└────────┬────────────────────────┘
         │
         ▼ (Phase 9: Reasoning Engine)
┌─────────────────────────────────┐
│ Query Reasoning Output          │
│ - Subgraph paths highlighted    │
│ - Evidence logs, source links   │
│ - Custom confidence scores      │
└─────────────────────────────────┘
```

---

## Stage Details

### 1. Ingestion Pipeline

The system processes incoming files incrementally:
1. **Hash Verification**: Read the file's SHA-256 hash. If it matches a saved cache entry and the extraction schema hasn't changed, skip to graph construction using the cached extraction.
2. **Text Parsing**: Extract text from sections (Abstract, Introduction, Method, Experiments, Conclusion). Heuristic section matching splits text cleanly.
3. **Metadata Extraction**: Parse title, publication year, venue, authors, and DOI.

### 2. Knowledge Extraction

For each parsed paper:
1. **Chunking/Context Window Management**: Since full papers can exceed LLM context windows or result in sparse extractions if sent in one go, text is processed section by section.
2. **Strict JSON Schema prompting**: Instruct Claude to extract ontology entities (Methods, Techniques, Datasets, etc.) and relationships using a tool call / structured JSON block.
3. **Pydantic Validation**: Ensure the output matches the strict `PaperExtraction` schema.
4. **Storage**: Save output JSON files in `data/extractions/`.

### 3. Normalization & Entity Resolution

This stage removes duplicates and standardizes naming:
1. **Exact String Match**: Fast lookup for exact duplicate entities.
2. **Synonym Detection via Embeddings**: Use the local embedding model to compute cosine similarity between entity names. If similarity is above the threshold (e.g. `similarity_threshold = 0.85`), merge them into a single canonical entity.
3. **Acronym Resolution**: Map common acronyms (e.g., "NER" -> "Named Entity Recognition").
4. **Stable ID Generation**: Map all variant names and aliases to a single UUID canonical entity ID.

### 4. Graph Construction

Populate the custom graph layer wrapping NetworkX:
1. **Nodes**: Add canonical entities. Node properties store: canonical name, type, descriptions, aliases, source paper citations.
2. **Edges**: Create typed directed edges. Edge properties store: relationship type, confidence score, evidence text, source paper reference, timestamp.

### 5. Semantic Indexing

Generate embeddings for canonical entities using `BAAI/bge-base-en-v1.5`:
1. Concatenate canonical name and descriptions.
2. Generate a 768-dimensional dense vector.
3. Add the vector to a local FAISS index, mapping the index offset to the canonical entity UUID.

### 6. Reasoning Pipeline

When a query is received:
1. **Query Intent Classification**: Determine what the user is asking for (e.g. finding methods, checking evaluations, identifying limitations).
2. **Ontology Mapping & Expansion**: Map terms in the query to entity types and retrieve similar entities from the FAISS vector index.
3. **Graph Traversal**: Run targeted traversal algorithms (e.g., Dijkstra's shortest path, Personalized PageRank, or bounded BFS) to find connections, paths, or neighborhoods.
4. **Confidence Computation**: Aggregate confidence values along paths:
   $$\text{Confidence}(Path) = \prod_{e \in Path} \text{Confidence}(e) \times (1 - \lambda)^{\text{length}(Path)-1}$$
5. **Output Generation**: Structure the response with paths, nodes, and quotes. Formats are converted to JSON and sent to the frontend.
