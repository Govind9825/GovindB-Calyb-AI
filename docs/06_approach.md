# Technical Approach

This document outlines the software engineering approach and modular decomposition of the Research Knowledge Engine.

---

## 1. Domain-Driven Design (DDD) Principles

To keep the codebase maintainable and clean, we adopt several DDD-inspired patterns:

- **Entity Registry (Repository Pattern)**: A central registry manages all canonical entities. Normalization logic is isolated inside the registry, exposing clean methods to resolve aliases and retrieve stable canonical nodes.
- **Service Layer**: The extraction, normalization, embedding generation, and graph construction stages are encapsulated in distinct service classes (`PaperLoaderService`, `ExtractionService`, `NormalizationService`, `GraphBuilderService`).
- **Value Objects**: Models representing graph nodes, edge data, and parsed text elements are immutable or strictly validated Pydantic models.

---

## 2. Decoupled Graph Store

The graph traversal and queries do not directly access the NetworkX graph API. Instead, they interact with the `KnowledgeGraph` class which defines a clean domain-specific API:
- `add_node(node_id, node_type, properties)`
- `add_edge(source_id, target_id, rel_type, properties)`
- `get_neighbors(node_id, rel_type)`
- `find_paths(source_id, target_id, max_depth)`

This allows us to write traversal code that is completely database-agnostic.

---

## 3. Local-First Vector Indexing

The FAISS vector database works alongside the Graph database. 
- The FAISS index stores entity name and description embeddings generated via `BAAI/bge-base-en-v1.5`.
- A bidirection mapping dictionary translates FAISS integer IDs to canonical entity UUIDs.
- This mapping allows the reasoning engine to translate fuzzy query terms (e.g., "MHA") to a set of potential canonical node UUIDs in the graph, which are then used as entry points for traversal.
