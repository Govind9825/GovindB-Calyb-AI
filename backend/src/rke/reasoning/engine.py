"""
rke/reasoning/engine.py
=======================
Deterministic graph-traversal reasoning engine for Agentic AI research.

This is NOT a RAG system. It does NOT embed documents.
It traverses the typed knowledge graph, following explicit ontology-validated
relationships, and collects structured evidence chains to answer research queries.

Pipeline for each query:
    1. Intent Detection  — classify query type (compare, memory, benchmark, gap, survey, general)
    2. Entity Resolution — map query terms to canonical graph nodes (keyword + FAISS)
    3. BFS Traversal     — traverse from matched nodes following relationship edges
    4. Evidence Harvest  — collect edge evidence, research gaps, related papers
    5. Answer Synthesis  — structure the answer; optionally format via Claude
    6. Return            — ReasoningResult with graph highlight IDs for frontend sync

Design Decisions:
    - Traversal is always BFS (breadth-first) to prioritize close, high-confidence paths.
    - Confidence decays by hop: confidence * (1 - hop * decay_rate).
    - The LLM (Claude) is only invoked for final prose formatting — never for reasoning.
    - If no entities are found, no_results=True is returned — the engine never fabricates.
"""

import logging
import os
from typing import Any, Dict, List, Optional, Set, Tuple

from pydantic import BaseModel, Field

from rke.config import Settings
from rke.graph.knowledge_graph import KnowledgeGraph, NodeData, EdgeData
from rke.ontology.ontology import EntityType, RelationshipType
from rke.semantic.embedder import LocalEmbedder
from rke.semantic.index import EntityVectorIndex

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Output Models
# ─────────────────────────────────────────────────────────────

class ReasoningStep(BaseModel):
    """A single step in the reasoning traversal path."""
    node_id: str
    node_name: str
    node_type: str
    relationship: str        # Relationship type that led to this node
    confidence: float        # Decayed confidence at this hop
    evidence: str            # Evidence text from the edge
    description: Optional[str] = ""


class RelatedPaper(BaseModel):
    """A paper discovered as relevant during graph traversal."""
    id: str
    title: str
    arxiv_id: Optional[str] = None
    year: Optional[int] = None
    venue: Optional[str] = None
    relevance: str           # Why this paper is related


class ReasoningResult(BaseModel):
    """
    Complete structured output from a single reasoning query.

    The traversed_node_ids and traversed_edge_ids fields are used by the
    frontend to synchronize graph highlights with the chat response.
    """
    query: str
    answer: str
    confidence: float
    intent: str
    reasoning_path: List[ReasoningStep]
    traversed_node_ids: List[str]
    traversed_edge_ids: List[str]
    related_papers: List[RelatedPaper]
    research_gaps: List[str]
    suggested_reading: List[str]      # Ordered reading list (paper titles)
    concepts: List[str]               # Matched entity names
    evidence_chains: List[str]        # Key evidence quotes
    no_results: bool = False


# ─────────────────────────────────────────────────────────────
# Reasoning Engine
# ─────────────────────────────────────────────────────────────

class ReasoningEngine:
    """
    Agentic AI knowledge graph reasoning engine.

    Initialization:
        engine = ReasoningEngine(settings, graph, embedder, vector_index)

    Usage:
        result = engine.query("Compare ReAct and Reflexion")
    """

    # Relationship types prioritized for different query intents
    COMPARE_PRIORITY = {
        RelationshipType.OUTPERFORMS,
        RelationshipType.BUILDS_ON,
        RelationshipType.EVALUATED_ON,
        RelationshipType.ACHIEVES,
    }
    BENCHMARK_PRIORITY = {
        RelationshipType.EVALUATED_ON,
        RelationshipType.ACHIEVES,
        RelationshipType.MEASURED_BY,
    }
    MEMORY_PRIORITY = {
        RelationshipType.HAS_MEMORY,
        RelationshipType.USES,
        RelationshipType.IMPLEMENTS,
    }
    GAP_PRIORITY = {
        RelationshipType.IDENTIFIES_GAP,
        RelationshipType.SUGGESTS,
        RelationshipType.ADDRESSES,
    }

    def __init__(
        self,
        settings: Settings,
        graph: KnowledgeGraph,
        embedder: Optional[LocalEmbedder],
        vector_index: Optional[EntityVectorIndex],
    ) -> None:
        self.settings = settings
        self.graph = graph
        self.embedder = embedder
        self.vector_index = vector_index
        self._llm_client = None
        self._init_llm()

    def _init_llm(self) -> None:
        """Initialize the Anthropic client for optional answer formatting."""
        api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if api_key and self.settings.reasoning.use_llm_formatting:
            try:
                from anthropic import Anthropic
                self._llm_client = Anthropic(api_key=api_key)
                logger.info("LLM formatting enabled (Claude).")
            except Exception as exc:
                logger.warning(f"Could not initialize Anthropic client for formatting: {exc}")

    # ─── Intent Detection ─────────────────────────────────────

    def _detect_intent(self, query: str) -> str:
        """
        Classify the query intent to guide traversal strategy.

        Returns one of: compare, memory, benchmark, gap, survey, explain, general
        """
        q = query.lower()
        if any(kw in q for kw in ["compare", "vs", "versus", "difference between", "better than", "outperform"]):
            return "compare"
        if any(kw in q for kw in ["memory", "remember", "recall", "storage", "persist"]):
            return "memory"
        if any(kw in q for kw in ["benchmark", "evaluat", "measure", "test", "assess", "score"]):
            return "benchmark"
        if any(kw in q for kw in ["gap", "open problem", "unsolved", "missing", "future", "limitation"]):
            return "gap"
        if any(kw in q for kw in ["reading", "read", "order", "survey", "overview", "start", "path"]):
            return "survey"
        if any(kw in q for kw in ["how", "explain", "what is", "describe", "define"]):
            return "explain"
        return "general"

    # ─── Entity Resolution ────────────────────────────────────

    def _find_starting_entities(self, query: str) -> List[Tuple[NodeData, float]]:
        """
        Map query terms to starting graph nodes by resolving each distinct query term
        to its best-matching graph node. This prevents alias conflicts (e.g., "ReAct Loop"
        clashing with "ReAct") and ensures comparison queries select the correct entities.
        """
        results: Dict[str, float] = {}
        q_lower = query.lower()
        
        # Filter out common stop words to identify meaningful search terms
        STOP_WORDS = {
            "and", "the", "for", "with", "are", "compare", "between", 
            "how", "what", "which", "who", "why", "where", "our", "your", 
            "their", "this", "that", "these", "those", "from", "into"
        }
        q_words = [w for w in q_lower.split() if len(w) > 2 and w not in STOP_WORDS]

        # For each query word, find its best matching candidate node in the graph
        word_matches: Dict[str, List[Tuple[NodeData, float]]] = {}
        
        for word in q_words:
            word_matches[word] = []
            for node in self.graph.get_all_nodes():
                # Skip generic nodes
                if node.type in {
                    EntityType.FINDING, EntityType.CONTRIBUTION,
                    EntityType.LIMITATION, EntityType.FUTURE_WORK,
                    EntityType.EVALUATION,
                }:
                    continue
                
                name_lower = node.name.lower()
                aliases_lower = [a.lower() for a in node.aliases]

                # 1. Exact match (score 1.0)
                if name_lower == word or word in aliases_lower:
                    # Prioritize Agent type over PlanningStrategy or Paper in case of name duplicates
                    type_priority = 0.05 if node.type == EntityType.AGENT else 0.0
                    word_matches[word].append((node, 1.0 + type_priority))
                # 2. Substring match (score 0.7)
                elif word in name_lower or any(word in a for a in aliases_lower):
                    word_matches[word].append((node, 0.7))

        # Select the single best candidate node for each query word
        for word, candidates in word_matches.items():
            if candidates:
                candidates.sort(key=lambda x: x[1], reverse=True)
                best_node, best_score = candidates[0]
                results[best_node.id] = max(results.get(best_node.id, 0.0), min(1.0, best_score))

        # Strategy 2: FAISS semantic search for global context
        if self.embedder and self.vector_index and len(self.vector_index.id_map) > 0:
            try:
                q_emb = self.embedder.embed(query)
                semantic_matches = self.vector_index.search(q_emb, top_k=10)
                for ent_id, score in semantic_matches:
                    if score > 0.55 and ent_id not in results:
                        node = self.graph.get_node(ent_id)
                        if node and node.type not in {
                            EntityType.FINDING, EntityType.CONTRIBUTION,
                            EntityType.LIMITATION, EntityType.FUTURE_WORK,
                            EntityType.EVALUATION,
                        }:
                            results[ent_id] = float(score)
            except Exception as exc:
                logger.warning(f"FAISS semantic search failed: {exc}")

        # Resolve IDs to NodeData and sort
        entities = []
        for ent_id, score in sorted(results.items(), key=lambda x: x[1], reverse=True)[:8]:
            node = self.graph.get_node(ent_id)
            if node:
                entities.append((node, score))

        logger.info(f"Found {len(entities)} starting entities for query: '{query[:60]}'")
        return entities

    # ─── Graph Traversal ──────────────────────────────────────

    def _traverse(
        self,
        start_entities: List[Tuple[NodeData, float]],
        intent: str,
    ) -> Tuple[List[ReasoningStep], List[str], List[str], List[str]]:
        """
        BFS traversal from starting entities across the knowledge graph.

        Returns:
            (reasoning_steps, traversed_node_ids, traversed_edge_ids, evidence_chains)
        """
        max_hops = self.settings.reasoning.max_traversal_hops
        decay = self.settings.reasoning.confidence_decay_per_hop
        priority_rels = self._get_priority_rels(intent)

        steps: List[ReasoningStep] = []
        traversed_nodes: List[str] = []
        traversed_edges: List[str] = []
        evidence_chains: List[str] = []
        visited: Set[str] = set()

        # BFS queue: (node_id, depth, arrived_via_relationship, confidence, edge_evidence)
        queue: List[Tuple[str, int, str, float, str]] = []

        for node, score in start_entities:
            if node.id not in visited:
                visited.add(node.id)
                traversed_nodes.append(node.id)
                queue.append((node.id, 0, "MATCH", score, f"Matched query term in '{node.name}'"))

        while queue:
            curr_id, depth, rel_label, conf, evidence = queue.pop(0)

            if depth >= max_hops:
                continue

            curr_node = self.graph.get_node(curr_id)
            if not curr_node:
                continue

            # Add step (skip the seed nodes — they are just starting points)
            if depth > 0:
                node_desc = curr_node.properties.get("description") or curr_node.properties.get("abstract") or ""
                steps.append(ReasoningStep(
                    node_id=curr_id,
                    node_name=curr_node.name,
                    node_type=curr_node.type.value,
                    relationship=rel_label,
                    confidence=round(conf, 3),
                    evidence=evidence[:200] if evidence else "",
                    description=node_desc[:300] if node_desc else "",
                ))
                if evidence and len(evidence) > 20:
                    evidence_chains.append(evidence[:300])

            # Follow outgoing edges
            for neighbor, edge in self.graph.neighbors(curr_id):
                if neighbor.id in visited:
                    continue

                # Apply confidence decay
                edge_conf = edge.confidence * (1 - depth * decay)

                # Boost priority relationships for current intent
                if edge.relationship in priority_rels:
                    edge_conf = min(1.0, edge_conf * 1.2)

                if edge_conf < 0.1:
                    continue

                visited.add(neighbor.id)
                traversed_nodes.append(neighbor.id)

                # Track edge IDs for frontend highlighting
                edge_id = f"{curr_id}-{edge.relationship.value}-{neighbor.id}"
                traversed_edges.append(edge_id)

                queue.append((
                    neighbor.id,
                    depth + 1,
                    edge.relationship.value,
                    edge_conf,
                    edge.evidence,
                ))

        return steps, traversed_nodes, traversed_edges, evidence_chains

    def _get_priority_rels(self, intent: str) -> set:
        """Return the set of priority relationships for the given intent."""
        return {
            "compare": self.COMPARE_PRIORITY,
            "benchmark": self.BENCHMARK_PRIORITY,
            "memory": self.MEMORY_PRIORITY,
            "gap": self.GAP_PRIORITY,
        }.get(intent, set())

    # ─── Evidence Harvest ─────────────────────────────────────

    def _collect_research_gaps(self, node_ids: List[str]) -> List[str]:
        """Collect research gap descriptions reachable from traversed nodes."""
        gaps = []
        for nid in node_ids:
            node = self.graph.get_node(nid)
            if node and node.type == EntityType.RESEARCH_GAP:
                stmt = node.properties.get("statement", node.name)
                if stmt and stmt not in gaps:
                    gaps.append(stmt)
        return gaps[:8]

    def _collect_related_papers(self, node_ids: List[str]) -> List[RelatedPaper]:
        """Find paper nodes that reference any of the traversed entities."""
        seen: Set[str] = set()
        papers = []

        for nid in node_ids:
            node = self.graph.get_node(nid)
            if not node:
                continue

            # Check which paper nodes point to this node (via predecessors)
            for paper_node, edge in self.graph.predecessors(nid):
                if paper_node.type == EntityType.PAPER and paper_node.id not in seen:
                    seen.add(paper_node.id)
                    papers.append(RelatedPaper(
                        id=paper_node.id,
                        title=paper_node.properties.get("title", paper_node.name),
                        arxiv_id=paper_node.properties.get("arxiv_id"),
                        year=paper_node.properties.get("year"),
                        venue=paper_node.properties.get("venue"),
                        relevance=f"Paper proposes or discusses: {node.name}",
                    ))

        # Sort by year descending (most recent first)
        papers.sort(key=lambda p: p.year or 0, reverse=True)
        return papers[:8]

    def _suggested_reading_order(self, papers: List[RelatedPaper]) -> List[str]:
        """
        Generate a suggested reading order.
        Sort chronologically (oldest first) to follow the research evolution.
        """
        sorted_papers = sorted(papers, key=lambda p: p.year or 9999)
        return [p.title for p in sorted_papers][:6]

    # ─── Answer Synthesis ─────────────────────────────────────

    def _compute_confidence(
        self, start_entities: List[Tuple[NodeData, float]], steps: List[ReasoningStep]
    ) -> float:
        """Compute overall confidence score from entity match quality and traversal depth."""
        if not start_entities:
            return 0.0
        avg_start_score = sum(s for _, s in start_entities) / len(start_entities)
        traversal_bonus = min(0.15, len(steps) * 0.02)
        return min(1.0, round(avg_start_score * 0.85 + traversal_bonus, 2))

    def _build_structured_answer(
        self,
        query: str,
        intent: str,
        start_entities: List[Tuple[NodeData, float]],
        steps: List[ReasoningStep],
        evidence_chains: List[str],
        gaps: List[str],
        papers: List[RelatedPaper],
    ) -> str:
        """
        Build a structured prose answer from traversal data without using LLMs.

        This is the deterministic fallback when LLM formatting is disabled
        or when Claude is not available.
        """
        lines = []

        # 1. Matched concepts
        matched = [n.name for n, _ in start_entities]
        if not matched:
            return (
                "No matching research concepts found in the knowledge graph. "
                "Try using specific agent names (e.g., 'ReAct', 'AutoGen'), "
                "benchmark names (e.g., 'SWE-bench', 'AgentBench'), or topic "
                "keywords (e.g., 'memory', 'planning', 'tool use')."
            )

        # 2. Executive Factual Intro
        lines.append(f"# Analysis & Findings: {matched[0]}")
        lines.append("")

        # Explain the starting matched entities using their actual descriptions
        for node, _ in start_entities[:3]:
            desc = node.properties.get("description") or node.properties.get("abstract") or ""
            if desc:
                lines.append(f"**{node.name}** ({node.type.value}): {desc}")
                lines.append("")
        
        # 3. Traversal explanation section (Direct factual response)
        if intent == "compare" and len(start_entities) >= 2:
            a, b = start_entities[0][0].name, start_entities[1][0].name
            lines.append(f"Comparative evaluation of **{a}** and **{b}** shows several key differences and structural relationships:")
            lines.append("")
            found_rel = False
            for step in steps:
                if step.relationship in ("OUTPERFORMS", "BUILDS_ON", "EVALUATED_ON", "ACHIEVES"):
                    rel_name = step.relationship.replace("_", " ").title()
                    desc_str = f" (*\"{step.description}\"*)" if step.description else ""
                    lines.append(
                        f"- **{step.node_name}** ({step.node_type}){desc_str} is linked via **{rel_name}**, grounded by "
                        f"the finding: *\"{step.evidence}\"*."
                    )
                    found_rel = True
            if not found_rel:
                lines.append(
                    f"No direct relative performance claims are documented in the source literature between **{a}** and **{b}**. "
                    "However, both are recognized as primary architectures in the evaluated research threads."
                )
                lines.append("")
        elif intent == "memory":
            memory_steps = [s for s in steps if s.node_type == "Memory"]
            if memory_steps:
                lines.append("Agentic memory mechanisms are structured to persist state, recall sequences, and enable self-correction. The primary mechanisms identified are:")
                lines.append("")
                for s in memory_steps[:5]:
                    desc_str = f" (*\"{s.description}\"*)" if s.description else ""
                    lines.append(
                        f"- **{s.node_name}**{desc_str}: The literature specifies that it operates as: "
                        f"*\"{s.evidence}\"*."
                    )
                lines.append("")
            else:
                lines.append("No specific memory mechanisms or sub-components are explicitly documented for this node.")
                lines.append("")
        elif intent == "benchmark":
            bench_steps = [s for s in steps if s.node_type == "Benchmark"]
            if bench_steps:
                lines.append("To measure reasoning, execution, and coding capacities, agentic systems are evaluated against standard benchmarks:")
                lines.append("")
                for s in bench_steps[:5]:
                    desc_str = f" (*\"{s.description}\"*)" if s.description else ""
                    lines.append(
                        f"- **{s.node_name}**{desc_str}: Serves as a standard benchmark evaluation. Grounding context: "
                        f"*\"{s.evidence}\"*."
                    )
                lines.append("")
            else:
                lines.append("No specific benchmark evaluations or evaluation edges are traversed for this node.")
                lines.append("")
        elif intent == "gap":
            if gaps:
                lines.append("The literature identifies several critical challenges and research limitations in this domain:")
                lines.append("")
                for g in gaps[:5]:
                    lines.append(f"- **Research Challenge**: {g}")
                lines.append("")
        elif intent in ("survey", "explain"):
            if steps:
                lines.append(f"A review of the literature for **{matched[0]}** outlines the following structural connections and definitions:")
                lines.append("")
                for step in steps[:6]:
                    rel_label = step.relationship.replace("_", " ").title()
                    desc_str = f" (*\"{step.description}\"*)" if step.description else ""
                    lines.append(
                        f"- **{step.node_name}** ({step.node_type}){desc_str} is linked via **{rel_label}**. "
                        f"Grounding details: *\"{step.evidence}\"*."
                    )
                lines.append("")
            else:
                lines.append(f"No active relationship paths are currently documented in the knowledge base for **{matched[0]}**.")
                lines.append("")
        else:
            # General / Default synthesis
            if steps:
                lines.append(f"Research findings for **{matched[0]}** outline the following structural relationships:")
                lines.append("")
                for step in steps[:6]:
                    rel_label = step.relationship.replace("_", " ").title()
                    desc_str = f" (*\"{step.description}\"*)" if step.description else ""
                    lines.append(
                        f"- **{step.node_name}** ({step.node_type}){desc_str} is linked via **{rel_label}**. "
                        f"Grounding evidence: *\"{step.evidence}\"*."
                    )
                lines.append("")
            else:
                lines.append(f"No active relationship paths are currently documented in the knowledge base for **{matched[0]}**.")
                lines.append("")

        # 4. Grounding Context & Citations (Direct references)
        if papers:
            lines.append("## Grounding Context & Literature")
            lines.append("The following source publications establish the context and host the grounding evidence for these claims:")
            lines.append("")
            for p in papers[:4]:
                venue_str = f" in {p.venue}" if p.venue else ""
                year_str = f" ({p.year})" if p.year else ""
                lines.append(
                    f"- **{p.title}**{year_str}{venue_str}: "
                    f"Discusses {p.relevance.replace('Paper proposes or discusses:', '')}."
                )
            lines.append("")

        # 5. Implications / Gaps
        if gaps and intent != "gap":
            lines.append("## Implications & Open Research Gaps")
            lines.append("Despite these findings, several open research gaps indicate limitations in current implementations:")
            lines.append("")
            for g in gaps[:3]:
                lines.append(f"- *{g}*")
            lines.append("")

        # 6. Suggested reading list
        readings = self._suggested_reading_order(papers)
        if readings:
            lines.append("## Suggested Reading Path")
            lines.append("To systematically review this topic, we suggest reading these papers in order:")
            lines.append("")
            for idx, r in enumerate(readings, 1):
                lines.append(f"{idx}. **{r}**")
            lines.append("")

        return "\n".join(lines)

    def _format_with_llm(
        self,
        query: str,
        intent: str,
        start_entities: List[Tuple[NodeData, float]],
        steps: List[ReasoningStep],
        evidence_chains: List[str],
        gaps: List[str],
        papers: List[RelatedPaper],
    ) -> str:
        """
        Use Claude to format a prose research answer from structured traversal data.

        Claude ONLY formats — it does not reason, invent entities, or create relationships.
        All information passed to Claude comes from the knowledge graph.
        """
        if not self._llm_client:
            return self._build_structured_answer(query, intent, start_entities, steps, evidence_chains, gaps, papers)

        # Build the structured context to pass to Claude
        concepts = [f"- {n.name} ({n.type.value})" for n, _ in start_entities]
        path_desc = [
            f"- {s.relationship} → {s.node_name} ({s.node_type}): {s.evidence[:100]}"
            for s in steps[:10]
        ]
        paper_list = [f"- {p.title} ({p.year})" for p in papers[:6]]
        gap_list = [f"- {g}" for g in gaps[:4]]
        evidence_list = [f"> {e[:200]}" for e in evidence_chains[:4]]

        user_content = f"""Research Question: {query}
Query Intent: {intent}

Matched Concepts:
{chr(10).join(concepts) or 'None'}

Reasoning Path (graph traversal):
{chr(10).join(path_desc) or 'No traversal steps'}

Evidence Quotes from Papers:
{chr(10).join(evidence_list) or 'None'}

Related Papers:
{chr(10).join(paper_list) or 'None'}

Research Gaps Identified:
{chr(10).join(gap_list) or 'None'}

Write a clear, factual answer (200-350 words) to the research question using ONLY the information above.
Use specific paper names, agent names, and benchmarks where available.
Structure as: Direct Answer → Key Findings → Evidence → Implications.
Do NOT invent any information not provided above."""

        try:
            response = self._llm_client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=1024,
                temperature=0.2,
                system=(
                    "You are a research assistant. Answer research questions using ONLY the structured "
                    "knowledge provided. Be precise, cite specific papers and agents by name. "
                    "Never fabricate information. If the provided data is insufficient, say so."
                ),
                messages=[{"role": "user", "content": user_content}],
            )
            return response.content[0].text.strip()
        except Exception as exc:
            logger.warning(f"LLM formatting failed, using structured fallback: {exc}")
            return self._build_structured_answer(query, intent, start_entities, steps, evidence_chains, gaps, papers)

    # ─── Main Query Entry Point ───────────────────────────────

    def query(self, query: str) -> ReasoningResult:
        """
        Execute a research query against the knowledge graph.

        Args:
            query: A natural language research question.

        Returns:
            ReasoningResult with answer, evidence, graph highlight IDs, and related papers.
        """
        logger.info(f"Reasoning query: '{query}'")
        query = query.strip()

        # Step 1: Intent detection
        intent = self._detect_intent(query)
        logger.debug(f"Detected intent: {intent}")

        # Step 2: Entity resolution
        start_entities = self._find_starting_entities(query)

        if not start_entities:
            logger.info("No matching entities found for query.")
            return ReasoningResult(
                query=query,
                answer="No matching research concepts found in the knowledge graph. "
                       "Try using specific agent names (e.g., 'ReAct', 'AutoGen'), "
                       "benchmark names (e.g., 'SWE-bench', 'AgentBench'), "
                       "or topic keywords (e.g., 'memory', 'planning', 'tool use').",
                confidence=0.0,
                intent=intent,
                reasoning_path=[],
                traversed_node_ids=[],
                traversed_edge_ids=[],
                related_papers=[],
                research_gaps=[],
                suggested_reading=[],
                concepts=[],
                evidence_chains=[],
                no_results=True,
            )

        # Step 3: Graph traversal
        steps, traversed_nodes, traversed_edges, evidence_chains = self._traverse(
            start_entities, intent
        )

        # Step 4: Evidence harvest
        gaps = self._collect_research_gaps(traversed_nodes)
        papers = self._collect_related_papers(traversed_nodes)
        reading_order = self._suggested_reading_order(papers)

        # Step 5: Confidence computation
        confidence = self._compute_confidence(start_entities, steps)

        # Step 6: Answer synthesis
        if self._llm_client and self.settings.reasoning.use_llm_formatting:
            answer = self._format_with_llm(
                query, intent, start_entities, steps, evidence_chains, gaps, papers
            )
        else:
            answer = self._build_structured_answer(
                query, intent, start_entities, steps, evidence_chains, gaps, papers
            )

        return ReasoningResult(
            query=query,
            answer=answer,
            confidence=confidence,
            intent=intent,
            reasoning_path=steps,
            traversed_node_ids=list(dict.fromkeys(traversed_nodes)),  # preserve order, deduplicate
            traversed_edge_ids=list(dict.fromkeys(traversed_edges)),
            related_papers=papers,
            research_gaps=gaps,
            suggested_reading=reading_order,
            concepts=[n.name for n, _ in start_entities],
            evidence_chains=evidence_chains[:6],
            no_results=False,
        )
