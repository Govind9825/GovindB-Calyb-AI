"""
rke/graph/builder.py
====================
Graph construction from normalized extractions.

The GraphBuilder translates a populated EntityRegistry + PaperExtraction list
into a typed KnowledgeGraph, enforcing ontology constraints at every edge.

Two modes:
    - Full build: build(registry, extractions) — builds from scratch.
    - Incremental: build_incremental(extraction, registry) — merges a single
      paper's data into an existing graph without touching other nodes.

Design:
    - Only deterministic, explicit relationships are added.
    - Structural edges (Paper→Finding, Paper→Contribution, etc.) are generated
      from the extraction structure, not inferred.
    - Explicit relationships from Claude's extraction are validated and added.
    - Evaluation records generate Evaluation nodes connecting agent+dataset+metric.
"""

import logging
import time
from typing import Dict, List, Optional

from rke.config import Settings
from rke.extraction.schema import PaperExtraction
from rke.graph.knowledge_graph import EdgeData, KnowledgeGraph, NodeData
from rke.normalization.normalization import CanonicalEntity, EntityRegistry
from rke.ontology.ontology import EntityType, RelationshipType, is_valid_triple

logger = logging.getLogger(__name__)


class GraphBuilder:
    """
    Constructs and incrementally updates the knowledge graph from normalised extractions.

    The builder operates on an EntityRegistry (which holds stable canonical IDs) and
    a list of PaperExtraction objects (which hold the relationships extracted by Claude).
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    # ─── Full Build ───────────────────────────────────────────

    def build(self, registry: EntityRegistry, extractions: List[PaperExtraction]) -> KnowledgeGraph:
        """
        Build a complete knowledge graph from scratch.

        Steps:
            1. Add all canonical entities as typed nodes.
            2. Add structural edges (Paper→Finding, Paper→Contribution, etc.).
            3. Add explicit extraction relationships (Claude-extracted, ontology-validated).
            4. Add evaluation-derived edges (Agent→Evaluation→Benchmark→Metric).

        Returns:
            A fully constructed KnowledgeGraph.
        """
        graph = KnowledgeGraph()

        # Step 1: Add all canonical entity nodes
        self._add_canonical_nodes(graph, registry)

        # Steps 2-4: Add edges per paper
        for ext in extractions:
            self._add_edges_for_paper(graph, registry, ext)

        logger.info(
            f"Graph build complete: {graph.node_count} nodes, {graph.edge_count} edges."
        )
        return graph

    # ─── Incremental Build ────────────────────────────────────

    def build_incremental(
        self,
        existing_graph: KnowledgeGraph,
        registry: EntityRegistry,
        new_extraction: PaperExtraction,
        new_entities: List[CanonicalEntity],
    ) -> KnowledgeGraph:
        """
        Merge a single new paper into an existing graph without full rebuild.

        Steps:
            1. Add only the newly resolved canonical entity nodes.
            2. Add structural and extraction edges for the new paper only.

        Args:
            existing_graph: The current live graph (mutated in place).
            registry: The full registry (including newly normalized entities).
            new_extraction: The PaperExtraction for the new paper.
            new_entities: Canonical entities that are new (not already in the graph).

        Returns:
            The mutated existing_graph with new nodes/edges merged in.
        """
        # Add new entity nodes
        for entity in new_entities:
            node = self._canonical_to_node(entity)
            existing_graph.add_entity_node(node)

        # Add edges from the new paper
        self._add_edges_for_paper(existing_graph, registry, new_extraction)

        logger.info(
            f"Incremental merge for '{new_extraction.metadata.title[:60]}': "
            f"+{len(new_entities)} entities. "
            f"Graph now: {existing_graph.node_count} nodes, {existing_graph.edge_count} edges."
        )
        return existing_graph

    # ─── Private Helpers ──────────────────────────────────────

    def _canonical_to_node(self, entity: CanonicalEntity) -> NodeData:
        """Convert a CanonicalEntity to a NodeData for graph insertion."""
        props = {**entity.properties}
        if entity.description:
            props["description"] = entity.description
        return NodeData(
            id=entity.id,
            name=entity.name,
            type=entity.type,
            properties=props,
            aliases=list(entity.aliases),
            references=list(entity.source_papers),
        )

    def _add_canonical_nodes(self, graph: KnowledgeGraph, registry: EntityRegistry) -> None:
        """Add all canonical entities from the registry as graph nodes."""
        for entity in registry.entities.values():
            node = self._canonical_to_node(entity)
            graph.add_entity_node(node)
        logger.debug(f"Added {registry.entities.__len__()} canonical nodes.")

    def _resolve_id(self, name: str, registry: EntityRegistry) -> Optional[str]:
        """Resolve an entity name to its canonical ID via the registry."""
        norm = " ".join(name.strip().lower().split())
        return registry.name_to_id.get(norm)

    def _safe_add_edge(self, graph: KnowledgeGraph, edge: EdgeData) -> bool:
        """Add an edge, logging failures gracefully without crashing."""
        try:
            return graph.add_relationship_edge(edge)
        except ValueError as exc:
            logger.debug(f"Edge skipped: {exc}")
            return False

    def _add_edges_for_paper(
        self, graph: KnowledgeGraph, registry: EntityRegistry, ext: PaperExtraction
    ) -> None:
        """Add all edges (structural + extracted) for a single paper."""
        pid = ext.paper_id
        ts = time.time()

        # ── 1. Resolve paper node ID ──────────────────────────
        paper_id_in_graph = self._resolve_id(ext.metadata.title, registry)
        if not paper_id_in_graph or not graph.has_node(paper_id_in_graph):
            logger.warning(f"Paper node not found for '{ext.metadata.title}' — skipping edges.")
            return

        # ── 2. Structural edges: Paper → knowledge entities ───
        self._add_structural_edges(graph, registry, ext, paper_id_in_graph, pid, ts)

        # ── 3. Explicit extraction relationships ──────────────
        self._add_extraction_relationships(graph, registry, ext, pid, ts)

        # ── 4. Evaluation edges ───────────────────────────────
        self._add_evaluation_edges(graph, registry, ext, pid, ts)

    def _add_structural_edges(
        self,
        graph: KnowledgeGraph,
        registry: EntityRegistry,
        ext: PaperExtraction,
        paper_node_id: str,
        pid: str,
        ts: float,
    ) -> None:
        """Add implicit structural edges derived from the extraction schema."""
        entities = ext.entities

        def link(paper_id_in_graph: str, rel: RelationshipType, target_name: str, evidence_text: str) -> None:
            target_id = self._resolve_id(target_name, registry)
            if target_id and graph.has_node(target_id):
                self._safe_add_edge(graph, EdgeData(
                    source=paper_id_in_graph,
                    target=target_id,
                    relationship=rel,
                    confidence=0.95,
                    evidence=evidence_text,
                    reason="Structural extraction relation",
                    timestamp=ts,
                    paper_id=pid,
                ))

        # Paper PROPOSES agents/methods/benchmarks/etc.
        for agent in entities.agents:
            link(paper_node_id, RelationshipType.PROPOSES, agent.name, f"Paper proposes agent '{agent.name}'.")
        for method in entities.methods:
            link(paper_node_id, RelationshipType.PROPOSES, method.name, f"Paper proposes method '{method.name}'.")
        for bench in entities.benchmarks:
            link(paper_node_id, RelationshipType.PROPOSES, bench.name, f"Paper proposes benchmark '{bench.name}'.")
        for ps in entities.planning_strategies:
            link(paper_node_id, RelationshipType.PROPOSES, ps.name, f"Paper proposes planning strategy '{ps.name}'.")
        for tool in entities.tools:
            link(paper_node_id, RelationshipType.PROPOSES, tool.name, f"Paper proposes tool '{tool.name}'.")
        for mem in entities.memories:
            link(paper_node_id, RelationshipType.PROPOSES, mem.name, f"Paper proposes memory '{mem.name}'.")
        for env in entities.environments:
            link(paper_node_id, RelationshipType.PROPOSES, env.name, f"Paper proposes environment '{env.name}'.")

        # Paper ADDRESSES research problems
        for rp in entities.research_problems:
            link(paper_node_id, RelationshipType.ADDRESSES, rp.name, f"Paper addresses: {rp.name}")

        # Paper BELONGS_TO research areas
        for ra in entities.research_areas:
            link(paper_node_id, RelationshipType.BELONGS_TO, ra.name, f"Paper belongs to area: {ra.name}")

        # Paper structural knowledge links
        for idx, finding in enumerate(entities.findings):
            link(paper_node_id, RelationshipType.CONTAINS_FINDING, f"Finding-{pid[:6]}-{idx}", "Structural finding relation")
        for idx, contrib in enumerate(entities.contributions):
            link(paper_node_id, RelationshipType.CLAIMS_CONTRIBUTION, f"Contribution-{pid[:6]}-{idx}", "Structural contribution relation")
        for idx, lim in enumerate(entities.limitations):
            link(paper_node_id, RelationshipType.IDENTIFIES_LIMITATION, f"Limitation-{pid[:6]}-{idx}", "Structural limitation relation")
        for idx, gap in enumerate(entities.research_gaps):
            link(paper_node_id, RelationshipType.IDENTIFIES_GAP, f"ResearchGap-{pid[:6]}-{idx}", "Structural gap relation")
        for idx, fw in enumerate(entities.future_works):
            link(paper_node_id, RelationshipType.SUGGESTS, f"FutureWork-{pid[:6]}-{idx}", "Structural future work relation")

    def _add_extraction_relationships(
        self,
        graph: KnowledgeGraph,
        registry: EntityRegistry,
        ext: PaperExtraction,
        pid: str,
        ts: float,
    ) -> None:
        """Add all explicitly extracted relationships from Claude's output."""
        for rel in ext.relationships:
            source_id = self._resolve_id(rel.source_name, registry)
            target_id = self._resolve_id(rel.target_name, registry)

            if not source_id:
                logger.debug(f"Source not in registry: '{rel.source_name}'")
                continue
            if not target_id:
                logger.debug(f"Target not in registry: '{rel.target_name}'")
                continue
            if not graph.has_node(source_id) or not graph.has_node(target_id):
                continue

            self._safe_add_edge(graph, EdgeData(
                source=source_id,
                target=target_id,
                relationship=rel.relationship,
                confidence=rel.confidence,
                evidence=rel.evidence,
                reason="Explicit extraction from paper text",
                timestamp=ts,
                paper_id=pid,
            ))

    def _add_evaluation_edges(
        self,
        graph: KnowledgeGraph,
        registry: EntityRegistry,
        ext: PaperExtraction,
        pid: str,
        ts: float,
    ) -> None:
        """
        Create Evaluation nodes from ExtractedEvaluation records and connect them.

        For each evaluation:
            Agent/Method --(ACHIEVES)--> Evaluation --(MEASURED_BY)--> Metric
            Evaluation --(EVALUATED_ON)--> Benchmark/Dataset
        """
        import uuid
        for idx, ev in enumerate(ext.evaluations):
            # Create a unique Evaluation node name
            eval_name = f"Eval-{pid[:6]}-{idx}"

            # Register Evaluation node directly (not through normalizer — always unique)
            eval_id = f"ent_{uuid.uuid4().hex[:12]}"
            eval_node = NodeData(
                id=eval_id,
                name=eval_name,
                type=EntityType.EVALUATION,
                properties={
                    "agent_or_method": ev.agent_or_method_name,
                    "benchmark_or_dataset": ev.benchmark_or_dataset_name,
                    "metric": ev.metric_name,
                    "score": ev.score,
                    "conditions": ev.conditions or "",
                    "is_sota": ev.is_sota,
                },
                references=[pid],
            )
            graph.add_entity_node(eval_node)

            # Resolve agent/method → Evaluation
            agent_method_id = self._resolve_id(ev.agent_or_method_name, registry)
            if agent_method_id and graph.has_node(agent_method_id):
                self._safe_add_edge(graph, EdgeData(
                    source=agent_method_id,
                    target=eval_id,
                    relationship=RelationshipType.ACHIEVES,
                    confidence=1.0,
                    evidence=f"Evaluation record: {ev.agent_or_method_name} on {ev.benchmark_or_dataset_name}",
                    reason="Evaluation record from paper",
                    timestamp=ts,
                    paper_id=pid,
                ))

            # Resolve Evaluation → Benchmark/Dataset
            bench_id = self._resolve_id(ev.benchmark_or_dataset_name, registry)
            if bench_id and graph.has_node(bench_id):
                self._safe_add_edge(graph, EdgeData(
                    source=eval_id,
                    target=bench_id,
                    relationship=RelationshipType.EVALUATED_ON,
                    confidence=1.0,
                    evidence=f"Evaluated on {ev.benchmark_or_dataset_name}",
                    reason="Evaluation record from paper",
                    timestamp=ts,
                    paper_id=pid,
                ))

            # Resolve Evaluation → Metric
            metric_id = self._resolve_id(ev.metric_name, registry)
            if metric_id and graph.has_node(metric_id):
                self._safe_add_edge(graph, EdgeData(
                    source=eval_id,
                    target=metric_id,
                    relationship=RelationshipType.MEASURED_BY,
                    confidence=1.0,
                    evidence=f"Measured by {ev.metric_name}: {ev.score}",
                    reason="Evaluation record from paper",
                    timestamp=ts,
                    paper_id=pid,
                ))
