# Thinking Process

This document records the engineering thought process that led to the final architecture of the project.

Rather than immediately starting implementation, I wanted to understand what the assignment was actually evaluating. The final architecture is the result of multiple iterations, rejected ideas, tradeoffs, and refinements.

---

# Understanding the Assignment

Initially, my instinct was similar to many modern AI projects:

```
Research Papers
        ↓
Chunking
        ↓
Embeddings
        ↓
Vector Database
        ↓
LLM
        ↓
Answer
```

However, after carefully reading the assignment multiple times, I realized this completely missed the objective.

The assignment repeatedly emphasized:

- explicit knowledge representation
- knowledge modeling
- relationships
- reasoning
- inspectable knowledge state

rather than document retrieval.

That immediately ruled out building another RAG system.

---

# First Idea — A Traditional Knowledge Graph

The next idea was to simply build a knowledge graph directly from research papers.

```
Research Papers
        ↓
LLM
        ↓
Knowledge Graph
```

Although this sounded reasonable initially, after thinking more about it, several problems became obvious.

The LLM would effectively be making architectural decisions for the system:

- deciding entities
- deciding relationships
- deciding graph structure

This meant the intelligence of the system would largely belong to the model rather than to the software itself.

That felt contrary to the spirit of the assignment.

---

# Separating Responsibilities

The next refinement was separating responsibilities.

Instead of asking the model to construct the graph, I decided that the ontology should be designed manually.

The LLM would only convert papers into a predefined structured schema.

```
Paper
      ↓
Structured JSON
      ↓
Validation
      ↓
Normalization
      ↓
Graph Construction
```

Now the software—not the LLM—became responsible for:

- ontology
- normalization
- canonical entities
- relationship inference
- graph construction

The LLM became only an information extraction component.

This architecture was significantly more deterministic and explainable.

---

# The Semantic Problem

While designing the graph, another issue appeared.

Suppose two papers mention different datasets solving the same task.

A purely symbolic graph would treat them as completely unrelated unless there was an explicit relationship.

Similarly,

- aliases
- synonyms
- new terminology
- newly published benchmarks

would all appear as unrelated nodes.

A deterministic graph alone was not enough.

---

# Introducing a Semantic Layer

Instead of replacing the graph with vector search, I decided to augment it.

The graph remains the source of truth.

Embeddings are only used to provide semantic understanding.

```
Knowledge Graph
        +
Semantic Embeddings
        ↓
Reasoning Engine
```

This allows the system to understand concepts that are semantically related without sacrificing explainability.

Unlike Hybrid RAG, embeddings are never used to retrieve documents.

Instead, they help map concepts into the graph.

---

# Choosing the Research Domain

The assignment offered three possible domains.

Initially, I evaluated each one.

## Python Evolution

Pros

- rich relationships
- engineering focused

Cons

- requires deep language knowledge
- difficult ontology
- time-consuming

---

## Reddit Discussions

Pros

- easy to collect data
- abundant relationships

Cons

- noisy
- inconsistent
- weaker reasoning opportunities

---

## Research Papers

This eventually became the obvious choice.

Research papers naturally contain

- problems
- methods
- datasets
- metrics
- limitations
- future work
- research gaps

which are ideal knowledge graph entities.

---

# Why Agentic AI?

After deciding on research papers, I still needed a research domain.

Instead of selecting a random AI topic, I wanted one where concepts naturally evolve and build upon one another.

Agentic AI satisfied this perfectly.

It contains rich interconnected concepts such as

- planning
- memory
- tool use
- reflection
- multi-agent collaboration
- evaluation
- benchmarks
- coding agents

These concepts naturally form an interconnected graph instead of isolated documents.

This also allowed reasoning across multiple dimensions instead of simply recommending papers.

---

# Reasoning Instead of Retrieval

The next major design question was:

How should user queries be answered?

Initially I considered retrieval.

```
Query
    ↓
Search
    ↓
LLM
```

Again, this looked too similar to traditional RAG.

Instead, I designed the pipeline as

```
User Query

↓

Intent Detection

↓

Ontology Mapping

↓

Semantic Expansion

↓

Graph Traversal

↓

Evidence Collection

↓

Confidence Ranking

↓

Structured Recommendation
```

The graph performs the reasoning.

The language model is only responsible for presenting the reasoning in a readable format.

---

# Offline Knowledge Construction

Another design decision was separating graph construction from runtime reasoning.

Building the graph requires expensive extraction.

Reasoning should not.

Therefore the project was split into two independent stages.

## Offline

Research Papers

↓

Extraction

↓

Normalization

↓

Knowledge Graph

↓

Embeddings

↓

Serialized Knowledge State

## Runtime

User Query

↓

Reasoning Engine

↓

Answer

This makes the runtime

- deterministic
- fast
- independent of extraction

---

# Incremental Updates

Initially I considered rebuilding the graph whenever new papers were added.

This quickly proved impractical.

Instead, the graph supports incremental updates.

New Paper

↓

Extraction

↓

Normalization

↓

Relationship Inference

↓

Merge into Existing Graph

↓

Update Embeddings

↓

Persist

This avoids rebuilding the entire graph every time new research appears.

---

# Graph Visualization

The original implementation rendered the complete graph.

As the corpus grew, this quickly became cluttered and difficult to navigate.

The graph was redesigned into an exploration-first interface.

Instead of rendering every node, users begin by selecting a paper.

The selected paper becomes the center of the graph.

Relationships are loaded incrementally.

Additional neighbors are fetched only when requested.

This dramatically improves usability while keeping the graph responsive.

---

# Final Architecture

The final architecture combines symbolic knowledge representation with semantic understanding.

```
Research Papers

↓

Structured Extraction

↓

Validation

↓

Normalization

↓

Knowledge Graph

↓

Entity Embeddings

↓

Reasoning Engine

↓

Interactive Graph Explorer

+

Research Assistant
```

The result is neither a chatbot nor a RAG application.

It is a Research Knowledge Engine that models explicit knowledge, performs deterministic reasoning over that knowledge, and presents explainable answers backed by evidence from the graph.
