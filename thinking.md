# Engineering Journal & Design Rationale

This document records the architectural thought process, iteration design decisions, and system trade-offs that shaped the **Agentic AI Research Knowledge Engine**.

---

## 1. Problem Framing: Document Retrieval vs. Knowledge Modeling

### Iteration 1: The RAG Instinct
* **Problem**: When faced with a large corpus of research documents, the standard modern approach is to chunk the texts, embed them, store them in a vector database, and perform semantic search (Retrieval-Augmented Generation).
* **Decision**: I rejected the RAG model. RAG treats documents as flat, isolated chunks of text. It cannot answer questions requiring explicit relationships (e.g. *"Which planning strategy does this agent build upon, and on what benchmarks did it outperform prior work?"*).
* **Trade-off**: Building an explicit graph requires a complex offline construction pipeline (ontology design, validation, registry mapping) but enables deterministic, explainable path traversal reasoning.

---

## 2. Decoupling extraction: Schema-Constrained Information Extraction

### Iteration 2: Autonomous vs. Controlled Graph Construction
* **Problem**: If we ask an LLM to generate a knowledge graph dynamically from documents (e.g., *"extract all entities and relationships"*), the LLM makes the design decisions. This results in synonym duplication (e.g. `ReAct-style` vs `ReAct architecture`), relationship name drift, and a chaotic graph schema.
* **Decision**: Enforced a manual, pre-defined ontology (22 entity types, 23 relationship types). The LLM is used strictly as a **schema-constrained information extraction parser**. It converts PDF sections into JSON objects matching our strict Pydantic schemas. 
* **Trade-off**: The LLM cannot invent new relationships. The system validation layer handles edge correctness and canonical registration locally. This reduces LLM intelligence demands to simple extraction, while keeping graph integrity fully deterministic.

---

## 3. Resolving the Semantic Gap: Hybrid Symbolic-Semantic Graph

### Iteration 3: Symbolic Graph vs. Embedding Match
* **Problem**: In a purely symbolic graph, synonym nodes (e.g. `GPT-4` vs `gpt4`) appear completely isolated. Furthermore, if a query uses synonym terms, the system fails to match the correct starting graph nodes.
* **Decision**: Layered a local FAISS semantic index over the symbolic graph. Cosine similarity embeddings (`BAAI/bge-base-en-v1.5`) are used strictly to:
  1. Map query phrases to canonical graph nodes at query time.
  2. Resolve duplicates during ingestion (Fuzzy match threshold >0.90, semantic threshold >0.82).
* **Trade-off**: Embeddings are never used to retrieve chunks of text. The graph remains the single source of truth, but vector mappings translate natural language into canonical node lookups.

---

## 4. Reasoning Layer & Search Strategy

### Iteration 4: Traversal Search: BFS vs. DFS vs. A*
* **Problem**: How to traverse the graph starting from matched query terms to find evidence, related papers, and research gaps.
* **Decision**: Implemented a Queue-based **Breadth-First Search (BFS)** traversal bounded by $d \le 4$ hops.
* **Why not DFS?**: DFS follows deep citation chains sequentially (e.g., Paper A -> Paper B -> Paper C...) which drifts far away from the initial concept context. BFS evaluates immediate neighborhoods first, prioritizing direct comparative claims and immediate parent/child relationships.
* **Why not A*?**: A* requires a target destination node. However, research queries are exploratory and open-ended (e.g., *"How is memory implemented?"* has no single target node). BFS retrieves all memory-related nodes in the vicinity.
* **Trade-off**: BFS requires managing traversal queues, but it naturally groups results by distance (direct neighbors first).

### Algorithmic Complexity
- **Semantic Node Lookup**: $O(\log n)$ using the FAISS index binary search tree.
- **Graph Traversal**: $O(V + E)$ where $V$ represents nodes and $E$ represents edges, bounded by max hops $d \le 4$.
- **Entity Normalization**: $O(\log n)$ lookup per canonical entity resolved during onboarding.
- **Incremental Merge**: $O(1)$ amortized insertion since only local neighbor connections are modified.

---

## 5. Confidence Propagation & Edge Weights

### Iteration 5: Confidence Calculation
* **Problem**: Multi-hop connections are less reliable than direct ones. We need to measure our reasoning certainty.
* **Decision**: Propagated confidence decay along paths. Every edge in the ontology carries a base confidence score (default $0.85$). As the engine traverses further from the start nodes, confidence decays per hop:
$$\text{Path Confidence} = \text{Edge Confidence} \times (1 - \text{hop} \times \text{decay\_rate})$$
We apply an intent boost (multiplying path confidence by $1.2$) for priority relationships matching the query type (e.g., boosting `OUTPERFORMS` edges for comparison queries), capping the final confidence score at $1.0$.
* **Trade-off**: Bounding decay prevents infinite loops, ensuring the engine focuses on relevant close-context assertions.

---

## 6. Architecture Separation & Data Persistence

### Iteration 6: Decoupling Build vs. Runtime (Pickle vs. Neo4j)
* **Problem**: Extracting relationships from PDFs requires slow LLM API calls and text parsing. Reasoning queries must be fast and offline-capable.
* **Decision**: Separated the pipeline into two decoupled phases:
  - **Offline Phase**: Ingests PDFs -> Extracts JSON -> Resolves Entities -> Builds NetworkX Graph -> Persists to `graph.pkl` / `entity_index.faiss`.
  - **Runtime Phase**: Loads index & graph once -> Performs BFS traversal locally -> Returns structured Markdown/JSON answer.
* **Why Pickle & NetworkX?**: NetworkX allows fast, deterministic local memory execution without introducing database server dependencies (like Neo4j or RDF Triplestores) in the development/research phase.
* **Trade-off**: The `KnowledgeGraph` class isolates all NetworkX logic. Swapping this out for Neo4j in production requires replacing only the storage backend implementation—the rest of the pipeline remains unchanged.

---

## 7. Interactive Visual UI Layout

### Iteration 7: Neighborhood Visual Expansions
* **Problem**: Rendering all 1,500 nodes and 2,519 edges simultaneously causes visual clutter and browser lag.
* **Decision**: Designed an exploration-first UI. The graph explorer page initially renders *only the Paper nodes*. Clicking a paper acts as the center of focus, enabling the user to toggle specific checkboxes (e.g., `+ proposes`, `+ builds_on`) to load neighbor nodes incrementally, capped at 10 neighbors per type.
* **Trade-off**: Users do not see the entire database at once, but the rendering is lightning fast, highly responsive, and keeps visual attention focused on the local subgraph.
