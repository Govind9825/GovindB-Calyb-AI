# Key Design Decisions

This document captures the critical design choices and architectural trade-offs made in the Research Knowledge Engine.

---

## 1. Custom Graph Wrapper vs. Raw NetworkX / Neo4j

### Decision
We wrap NetworkX inside a custom `KnowledgeGraph` abstraction. We do not expose raw NetworkX objects outside the graph module, and we do not use Neo4j.

### Rationale
- **Decoupling**: By hiding NetworkX behind a clean interface, we can replace the underlying graph storage (e.g., with SQLite, igraph, or even Neo4j in the future) without changing the reasoning engine or backend API.
- **Strict Typing**: NetworkX graphs are untyped by default. Our wrapper enforces node type constraints and edge direction/relationship constraints at insertion time.
- **Embedded Environment**: Neo4j requires running an external database process, which makes local environment initialization more complex. NetworkX is a pure Python library, permitting a self-contained local setup.

---

## 2. LLM as Schema Ingestion Only

### Decision
The LLM (Claude Sonnet 4) is restricted to extracting structured entities and relationships from individual papers according to a strict JSON schema. It is completely isolated from graph construction, alias resolution, relationship inference, and reasoning.

### Rationale
- **Hallucination Containment**: Language models are highly prone to hallucinating connections when asked to reason over large contexts or build graphs directly. By restricting the LLM to local extraction from a single paper (with forced JSON schema validation), we ensure high-fidelity inputs.
- **Auditability**: If a relationship in the graph is questioned, we can trace it back to the exact JSON extraction, the exact section text, and the quote/page number provided by the LLM during ingestion.
- **Compute Efficiency**: Running graph reasoning via LLM prompts is slow and expensive. Graph traversal algorithms in Python (NetworkX) run in milliseconds at negligible cost.

---

## 3. Local Embedding Generation

### Decision
We use a local embedding model (`BAAI/bge-base-en-v1.5`) via `sentence-transformers` running on CPU/GPU locally.

### Rationale
- **Zero API Dependency**: Ensures the pipeline remains runnable offline once the model weights are downloaded.
- **Entity-Level Embeddings only**: We do not embed large paragraphs or text chunks. We only embed canonical names, aliases, and descriptions of ontology entities. This reduces the embedding vector count and keeps the FAISS index highly precise.
- **Cost**: Embedding generation and vector search are 100% free of run-time API costs.

---

## 4. Deterministic Normalization over Neural Linking

### Decision
We resolve entity aliases and duplicates using a deterministic pipeline (exact match -> rule-based clean -> local embedding similarity threshold) instead of relying on an LLM to "link" entities.

### Rationale
- **Consistency**: Repeated normalization runs over the same extraction files produce identical canonical entity lists.
- **Control**: Developers can tweak the `similarity_threshold` or add rules for specific acronyms in the settings config.
- **Explainability**: If two methods are merged (e.g., "Transformer" and "Transformer Architecture"), we can log the exact rule or embedding similarity score that caused the merge.
