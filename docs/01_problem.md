# Problem Statement

## Vision

Research is drowning in its own output.

Thousands of papers are published every month in machine learning alone. A researcher trying to understand the state of a field, identify open gaps, or choose the right method for a problem faces an impossible information retrieval task.

Existing tools fail at the structural level:

- **Semantic search** returns documents but not answers
- **RAG systems** generate text but cannot reason over relationships
- **Knowledge bases** exist but are manually curated and stale
- **LLMs** hallucinate and cannot cite structured evidence chains

The Research Knowledge Engine takes a different approach: extract explicit, structured knowledge from papers, represent it in a typed graph, and reason over it deterministically.

---

## The Core Problem

Given a collection of research papers, we want to answer questions like:

> "What methods have been proposed for low-resource machine translation, and how do they compare on standard benchmarks?"

> "Which papers identify limitations in attention mechanisms, and what future work do they suggest?"

> "What datasets are commonly used for semantic textual similarity, and which models achieve the best results?"

These are not keyword search problems. They are **reasoning problems** over structured knowledge.

---

## Why Not RAG?

RAG (Retrieval-Augmented Generation) retrieves text chunks and feeds them to an LLM. The LLM then generates an answer.

Problems with RAG for this use case:

| Problem | Impact |
|---|---|
| No explicit structure | Cannot answer "what methods outperform X on Y?" |
| Hallucination risk | LLM fills gaps with plausible-sounding lies |
| No evidence chain | Cannot trace where an answer came from |
| No relationship awareness | Cannot reason about method lineage or dataset coverage |
| Non-deterministic | Same question may produce different answers |

---

## Why Not a Knowledge Base / Wikipedia-style?

Curated knowledge bases (Wikidata, etc.) are:
- Manually maintained → stale
- Designed for general knowledge → not research-specific
- Not queryable with domain-specific reasoning

---

## Our Approach: Explicit Knowledge Representation

We extract structured entities and relationships from papers using a controlled LLM pipeline, then represent them in a typed knowledge graph. Reasoning is performed by graph algorithms, not by language models.

**Key properties:**

| Property | Our System |
|---|---|
| Source of truth | Knowledge graph (not LLM) |
| Extraction | LLM → strict JSON (no hallucination in schema) |
| Reasoning | Graph traversal + confidence scoring |
| Explainability | Every answer traces back to source evidence |
| Determinism | Same query → same reasoning path |
| Extensibility | New papers → incremental graph update |

---

## Scope

### In Scope

- Processing academic papers in PDF format
- Extracting: problems, methods, techniques, datasets, metrics, evaluations, findings, contributions, limitations, future work, authors, venues
- Building and persisting a typed knowledge graph
- Reasoning over the graph to answer research questions
- Interactive graph visualization in the browser
- Research assistant UI backed by the reasoning engine

### Out of Scope (v1)

- Real-time paper fetching during queries
- Multi-language papers
- Equation or figure understanding
- Conference scheduling or citation network analysis

---

## Success Criteria

1. A corpus of 20–50 papers produces a coherent, navigable knowledge graph
2. A research question produces a structured answer with traceable evidence
3. The system correctly identifies research gaps that are implicit in the graph
4. The UI allows exploration of entities, relationships, and reasoning paths
5. All reasoning is auditable — every claim can be traced to a source paper
