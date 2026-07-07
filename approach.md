# Project Approach & Design Rationale — Research Knowledge Engine

This document details the architectural decisions, ontology design, and trade-offs made while building the **Agentic AI Research Knowledge Engine** for the Calyb AI Engineering Intern Assignment.

---

## 1. Chosen Domain & Data Subset

We selected **Domain B: Research Paper Onboarding** focusing specifically on the **Agentic AI Research** field. 

### Why this domain & subset?
Agentic AI (the design of autonomous systems utilizing LLMs for reasoning, memory, tool use, and multi-agent collaboration) is experiencing an unprecedented surge in publications. Fresh researchers face a significant entry barrier:
1. Ideas are heavily interconnected (e.g., *Reflexion* builds on *ReAct*; *AutoGen* adapts *generative agents* memory loops).
2. Benchmarks (e.g., *SWE-bench*, *GAIA*) and environments are tightly coupled to specific agent capabilities.
3. Citation graphs indicate influence but do not capture the explicit semantic relationships (e.g., which agent outperforms another on which metric).

We compiled a curated roadmap of **48 high-quality Agentic AI research papers** spanning foundations (ReAct), planning (Tree of Thoughts), memory (MemGPT), multi-agent systems (AutoGen), coding agents (SWE-agent), reflection (Reflexion), and benchmarks (GAIA, WebArena).

---

## 2. Knowledge Representation & Ontology Design

Rather than using flat text documents or standard RAG (Vector Search), the system structures the domain using a hand-crafted, explicit ontology. 

### Entity Types (22 modeled)
- **Paper**: The source document (metadata, authors, venue, year).
- **Agent**: The autonomous system architecture (e.g., `SWE-agent`, `ReAct`).
- **Benchmark**: The evaluation testbed (e.g., `SWE-bench`, `GAIA`).
- **Tool**: External actions/APIs available (e.g., `Python REPL`, `File Editor`).
- **Memory**: The storage layer (e.g., `episodic`, `sliding context window`).
- **PlanningStrategy**: Algorithmic decision loops (e.g., `tree search`, `reflection`).
- **Evaluation / Metric**: Structured test records (e.g., percentage pass rate).
- **ResearchProblem / ResearchGap / FutureWork**: Structured tracking of open problems and future directions.

### Relationship Types (23 modeled)
- `PROPOSES`: Connects a `Paper` to the core concepts it introduces (e.g., `Paper --[PROPOSES]--> Agent`).
- `BUILDS_ON`: Shows structural inheritance (e.g., `Reflexion --[BUILDS_ON]--> ReAct`).
- `OUTPERFORMS`: Models comparative performance claims (with direct evidence quotes).
- `EVALUATED_ON` / `MEASURED_BY`: Links agents to benchmarks and metrics.
- `USES_TOOL` / `HAS_MEMORY`: Maps architectural dependencies.
- `IDENTIFIES_GAP`: Links papers to unresolved research limitations.

### Design Rationale
This ontology transforms the citation network into a **semantic model**. A standard search engine can find papers mentioning "concurrency", but this schema allows the graph to answer structural queries like: *"Which proposed agents implement episodic memory, and what benchmarks were they evaluated on?"*

---

## 3. Knowledge Construction Pipeline & Trade-offs

The construction pipeline ingests PDFs and produces an ontology-validated graph database:

```
PDFs ──► Section Parsing ──► Claude Extraction ──► Entity Resolution ──► NetworkX Graph ──► FAISS Index
```

### Ingestion & Section Parsing
PDFs are parsed into structural blocks (`abstract`, `introduction`, `methodology`, `evaluation`, `conclusion`) using local PDF utilities. This minimizes prompt sizes by sending only relevant methodology and evaluation chapters to the LLM.

### Structured LLM Extraction
We wrote custom Pydantic V2 schemas representing the ontology target JSON layout. The extraction prompt enforces:
1. **Ontology Validation**: Claude is strictly forbidden from inventing relationship types outside the 23 permitted schema relations.
2. **Qualitative Capping**: To prevent token limit truncation (a major issue for dense papers like `AgentBench`), we enforced a strict cap of **max 6 agents, max 20 relationships, and max 8 evaluations per paper**, forcing Claude to extract only primary contributions.

### Multi-Tier Entity Resolution & Normalization
Entity names in raw text vary greatly (e.g., `GPT-4`, `GPT-4o`, `gpt4`). We built a deduplication registry:
- **String Exact Match**: Cleaned casing and punctuation.
- **Fuzzy Matching**: Levenshtein distance check (threshold >0.90).
- **Semantic Embeddings**: Generated vectors using a local embedding model (`BAAI/bge-base-en-v1.5`) and checked cosine similarity.
Canonical entities are registered with stable IDs, ensuring the graph merges cleanly.

---

## 4. Reasoning Over Graph Traversals & Algorithmic Design

When a new natural language input arrives, the reasoning assistant executes a local, deterministic traversal pipeline:

1. **Intent Detection**: Classifies query intent (`compare`, `memory`, `benchmark`, `gap`, `survey`, `explain`) using keyword regex rules to set search priorities.
2. **Concept Mapping (Semantic Node Lookup)**: Maps natural language terms to starting graph nodes using local FAISS index lookup and exact name matches.
3. **Graph Traversal (BFS)**: Traverses the NetworkX MultiDiGraph up to a maximum depth of 4 hops, gathering evidence edges.
4. **Evidence Harvesting**: Collects direct quotes, metrics, and gaps from traversed edges.
5. **Structured Answer Synthesis**: Injects resolved entity descriptions, formats comparative findings, lists citations, and suggests a reading path.

### Algorithmic Complexity
- **Semantic Node Lookup**: $O(\log n)$ using the FAISS vector index Flat IP binary search tree.
- **Graph Traversal**: $O(V + E)$ where $V$ represents nodes and $E$ represents edges, using a classic Queue-based Breadth-First Search (BFS) bounded by max hops $d \le 4$.
- **Entity Normalization (Pipeline)**: $O(\log n)$ per entity resolved during ingestion, using FAISS semantic index maps instead of pairwise $O(n^2)$ similarity matrices.
- **Incremental Merge**: $O(1)$ amortized insertion time since it only updates/merges properties of the newly ingested paper node and its immediate neighbors without modifying independent subgraphs.

### Confidence Propagation & Decay
Confidence is propagated along traversal paths. Each edge in the ontology carries a base confidence score (default $0.85$). As the engine traverses further from the matched starting nodes, confidence decays per hop:
$$\text{Path Confidence} = \text{Edge Confidence} \times (1 - \text{hop} \times \text{decay\_rate})$$
To align with the query intent, the engine applies an **intent-specific boost** (multiplying the path confidence by $1.2$) for priority relationships (e.g., boosting `OUTPERFORMS` edges for comparison queries), capping the final confidence score at $1.0$.

### Traversal Strategy: Why BFS?
- **Prioritizes Local Context**: In academic literature, direct relationships (like builds-on or outperforms) are localized. BFS guarantees we evaluate nearest-neighbor connections first, capturing direct influences.
- **Why not DFS?**: A Depth-First Search would plunge down arbitrary citation chains (following paper after paper) without checking other close, direct relationships of the starting concepts, leading to low-relevance reasoning paths.
- **Why not A*?**: A* requires a target destination node. However, research queries are exploratory and open-ended (e.g., *"How is memory implemented?"* has no single target destination). BFS allows us to scan the neighborhood of memory concepts globally.

### Storage & Serialization: Why Pickle?
- **Deterministic Local Execution**: We used a NetworkX `MultiDiGraph` serialized via Python `pickle` (`knowledge/graph.pkl`) to enable fast local execution and unit-testing without requiring external server dependencies (like Neo4j or RDF Triplestores).
- **Extensible Abstraction**: The code isolates NetworkX behind a clean `KnowledgeGraph` class interface. Swapping this out for Neo4j in production requires replacing only the storage backend implementation—the rest of the pipelines (normalization, reasoning, API) remain completely unchanged.

---

## 5. UI Layout & Cytoscape Optimization

For the frontend graph explorer (`pages/KnowledgeGraphPage.tsx`), displaying all 1,317 nodes and 2,203 edges caused severe rendering lag. We implemented two key optimizations:

1. **Focus on Papers (Initial View)**: The graph explorer initially renders **only the 39 Paper nodes**.
2. **Dynamic neighborhood expansion**: When a paper is clicked, users toggle specific relationships (e.g., `+ proposes`) on the sidebar. This adds neighbor entities on-the-fly, **capped at at most 10 nodes per relationship type** to avoid visual clutter.
3. **Local Tap Focus**: Clicking any node dims all unrelated items (opacity 0.12) using Cytoscape `.neighborhood()` selectors, highlighting only the local sub-network.

---

## 6. What to Build Next

If given more time, we would implement:
1. **Schema Learning**: Dynamically extend the ontology when new entity classes are discovered.
2. **Vector-Augmented Graph Traversals (Sub-Graph Retrieval)**: Combine Graph traversals with dense vector embeddings to hop between conceptually similar but uncited paper subgraphs.
3. **Incremental LLM Annotations**: A UI overlay allowing human researchers to append corrections or approve disputed edges directly in the frontend, persisting edits back to `graph.pkl`.
