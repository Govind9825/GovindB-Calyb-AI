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

## 4. Reasoning Over Graph Traversals

When a new natural language input arrives, the reasoning assistant runs **100% locally and deterministically**:

1. **Intent Detection**: The query is classified into categories (`compare`, `memory`, `benchmark`, `gap`, `survey`).
2. **Concept Mapping**: The query terms are resolved to starting graph nodes using the local FAISS semantic index and string matches.
3. **Graph Traversal (BFS)**: The engine traverses the NetworkX MultiDiGraph from the starting nodes, tracking active relationships up to 4 hops.
4. **Evidence Harvesting**: Collects direct quotes, metrics, and gaps from traversed edges.
5. **Prose Formatting**: If `use_llm_formatting: false` (default), a local Python formatter packages this path into standard markdown headers (`## Key Concepts`, `## Supporting Evidence`) immediately, requiring zero API tokens and zero networks calls.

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
