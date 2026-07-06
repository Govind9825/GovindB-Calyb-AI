"""
rke/graph/knowledge_graph.py
============================
Typed knowledge graph wrapping NetworkX MultiDiGraph.

Design Principles:
    - NetworkX is fully encapsulated. Callers never touch _graph directly.
    - All mutations go through typed add_entity_node() / add_relationship_edge().
    - Ontology constraints are enforced at the edge level.
    - The graph supports both full builds and incremental merges.
    - Persistence uses pickle for now (sufficient for research-scale graphs up to ~100K nodes).

For production at scale, this abstraction layer makes it trivial to swap in
a graph database (Neo4j, ArangoDB) by replacing the implementation only.
"""

import logging
import pickle
import time
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional, Tuple

import networkx as nx
from pydantic import BaseModel, Field

from rke.ontology.ontology import (
    EntityType,
    RelationshipType,
    VALID_RELATIONS,
    is_valid_triple,
)

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Data Models
# ─────────────────────────────────────────────────────────────

class NodeData(BaseModel):
    """Typed representation of a single knowledge graph node."""
    id: str
    name: str
    type: EntityType
    properties: Dict[str, Any] = Field(default_factory=dict)
    aliases: List[str] = Field(default_factory=list)
    references: List[str] = Field(default_factory=list)     # source paper hash IDs
    embedding_ref: Optional[str] = None                      # future: embedding store key


class EdgeData(BaseModel):
    """Typed representation of a directed knowledge graph edge."""
    source: str           # source node ID
    target: str           # target node ID
    relationship: RelationshipType
    confidence: float = 0.85
    evidence: str = ""    # direct quote or paraphrase supporting this edge
    reason: str = ""      # why this relationship exists (for explainability)
    timestamp: float = Field(default_factory=time.time)
    paper_id: str = ""    # source paper hash ID


# ─────────────────────────────────────────────────────────────
# KnowledgeGraph
# ─────────────────────────────────────────────────────────────

class KnowledgeGraph:
    """
    Agentic AI research knowledge graph.

    Wraps a NetworkX MultiDiGraph with typed, ontology-validated access methods.
    Supports incremental node/edge addition for resumable pipeline runs.
    """

    def __init__(self) -> None:
        self._graph: nx.MultiDiGraph = nx.MultiDiGraph()
        logger.debug("KnowledgeGraph initialized (empty).")

    # ─── Node operations ─────────────────────────────────────

    def add_entity_node(self, node: NodeData) -> bool:
        """
        Add or update a typed node.

        If a node with the same ID already exists, its properties and references
        are merged (not replaced). This makes the operation idempotent and
        safe for incremental builds.

        Returns:
            True if the node was newly created; False if it was merged.
        """
        if self._graph.has_node(node.id):
            # Merge: accumulate references and update properties
            existing = self._graph.nodes[node.id]
            refs = list(set(existing.get("references", []) + node.references))
            aliases = list(set(existing.get("aliases", []) + node.aliases))
            props = {**existing.get("properties", {}), **node.properties}
            self._graph.nodes[node.id].update({
                "references": refs,
                "aliases": aliases,
                "properties": props,
            })
            return False
        else:
            self._graph.add_node(
                node.id,
                name=node.name,
                type=node.type,
                properties=node.properties,
                aliases=node.aliases,
                references=node.references,
                embedding_ref=node.embedding_ref,
            )
            return True

    def get_node(self, node_id: str) -> Optional[NodeData]:
        """Retrieve a node by ID, or None if it doesn't exist."""
        if not self._graph.has_node(node_id):
            return None
        data = self._graph.nodes[node_id]
        return NodeData(
            id=node_id,
            name=data.get("name", ""),
            type=data.get("type", EntityType.PAPER),
            properties=data.get("properties", {}),
            aliases=data.get("aliases", []),
            references=data.get("references", []),
            embedding_ref=data.get("embedding_ref"),
        )

    def get_all_nodes(self) -> List[NodeData]:
        """Return all nodes in the graph."""
        return [self.get_node(nid) for nid in self._graph.nodes()]  # type: ignore[misc]

    def get_nodes_by_type(self, entity_type: EntityType) -> List[NodeData]:
        """Return all nodes of a specific type."""
        return [
            self.get_node(nid)  # type: ignore[misc]
            for nid in self._graph.nodes()
            if self._graph.nodes[nid].get("type") == entity_type
        ]

    def has_node(self, node_id: str) -> bool:
        return self._graph.has_node(node_id)

    # ─── Edge operations ─────────────────────────────────────

    def add_relationship_edge(self, edge: EdgeData) -> bool:
        """
        Add a typed, ontology-validated directed edge.

        Validation checks:
            1. Both source and target nodes must exist.
            2. The (source_type, relationship, target_type) triple must be in VALID_RELATIONS.

        Duplicate edges (same source, relationship, target, paper_id) are not added.

        Returns:
            True if edge was added; False if it was a duplicate or invalid.

        Raises:
            ValueError: if source or target node does not exist.
        """
        if not self._graph.has_node(edge.source):
            raise ValueError(f"Source node not found: '{edge.source}'")
        if not self._graph.has_node(edge.target):
            raise ValueError(f"Target node not found: '{edge.target}'")

        src_type = self._graph.nodes[edge.source].get("type")
        tgt_type = self._graph.nodes[edge.target].get("type")

        if not is_valid_triple(src_type, edge.relationship, tgt_type):
            logger.warning(
                f"Rejected invalid ontology triple: "
                f"({src_type.value}) --[{edge.relationship.value}]--> ({tgt_type.value})"
            )
            return False

        # Deduplication: skip if an identical edge already exists
        for _, _, key, data in self._graph.edges(edge.source, keys=True, data=True):
            if (
                data.get("relationship") == edge.relationship
                and key == edge.target
                and data.get("paper_id") == edge.paper_id
            ):
                return False

        self._graph.add_edge(
            edge.source,
            edge.target,
            relationship=edge.relationship,
            confidence=edge.confidence,
            evidence=edge.evidence,
            reason=edge.reason,
            timestamp=edge.timestamp,
            paper_id=edge.paper_id,
        )
        return True

    def get_all_edges(self) -> List[EdgeData]:
        """Return all edges in the graph."""
        edges = []
        for src, tgt, data in self._graph.edges(data=True):
            edges.append(EdgeData(
                source=src,
                target=tgt,
                relationship=data.get("relationship", RelationshipType.PROPOSES),
                confidence=data.get("confidence", 0.85),
                evidence=data.get("evidence", ""),
                reason=data.get("reason", ""),
                timestamp=data.get("timestamp", 0.0),
                paper_id=data.get("paper_id", ""),
            ))
        return edges

    def neighbors(self, node_id: str) -> List[Tuple["NodeData", EdgeData]]:
        """Return all direct (outgoing) neighbors of a node with edge data."""
        result = []
        for src, tgt, data in self._graph.out_edges(node_id, data=True):
            neighbor = self.get_node(tgt)
            if neighbor:
                edge = EdgeData(
                    source=src,
                    target=tgt,
                    relationship=data.get("relationship", RelationshipType.PROPOSES),
                    confidence=data.get("confidence", 0.85),
                    evidence=data.get("evidence", ""),
                    reason=data.get("reason", ""),
                    timestamp=data.get("timestamp", 0.0),
                    paper_id=data.get("paper_id", ""),
                )
                result.append((neighbor, edge))
        return result

    def predecessors(self, node_id: str) -> List[Tuple["NodeData", EdgeData]]:
        """Return all direct (incoming) predecessors of a node with edge data."""
        result = []
        for src, tgt, data in self._graph.in_edges(node_id, data=True):
            predecessor = self.get_node(src)
            if predecessor:
                edge = EdgeData(
                    source=src,
                    target=tgt,
                    relationship=data.get("relationship", RelationshipType.PROPOSES),
                    confidence=data.get("confidence", 0.85),
                    evidence=data.get("evidence", ""),
                    reason=data.get("reason", ""),
                    timestamp=data.get("timestamp", 0.0),
                    paper_id=data.get("paper_id", ""),
                )
                result.append((predecessor, edge))
        return result

    def get_subgraph(self, node_id: str, hops: int = 2) -> "KnowledgeGraph":
        """
        Extract an N-hop neighbourhood subgraph around a given node.

        Args:
            node_id: The central node.
            hops: Number of hops to traverse in all directions.

        Returns:
            A new KnowledgeGraph containing only the subgraph nodes/edges.
        """
        # BFS to collect all nodes within N hops (undirected for neighbourhood discovery)
        undirected = self._graph.to_undirected()
        if not undirected.has_node(node_id):
            return KnowledgeGraph()

        reachable = nx.ego_graph(undirected, node_id, radius=hops).nodes()
        subgraph_nx = self._graph.subgraph(reachable).copy()

        sub = KnowledgeGraph()
        sub._graph = subgraph_nx
        return sub

    # ─── Graph statistics ─────────────────────────────────────

    @property
    def node_count(self) -> int:
        return self._graph.number_of_nodes()

    @property
    def edge_count(self) -> int:
        return self._graph.number_of_edges()

    def entity_type_distribution(self) -> Dict[str, int]:
        """Return count of nodes by entity type."""
        dist: Dict[str, int] = {}
        for nid in self._graph.nodes():
            t = self._graph.nodes[nid].get("type", EntityType.PAPER).value
            dist[t] = dist.get(t, 0) + 1
        return dict(sorted(dist.items(), key=lambda x: x[1], reverse=True))

    def relationship_type_distribution(self) -> Dict[str, int]:
        """Return count of edges by relationship type."""
        dist: Dict[str, int] = {}
        for _, _, data in self._graph.edges(data=True):
            r = data.get("relationship", RelationshipType.PROPOSES)
            key = r.value if hasattr(r, "value") else str(r)
            dist[key] = dist.get(key, 0) + 1
        return dict(sorted(dist.items(), key=lambda x: x[1], reverse=True))

    # ─── Persistence ──────────────────────────────────────────

    def save(self, path: Path) -> None:
        """Persist the graph to disk using pickle."""
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(self._graph, f, protocol=pickle.HIGHEST_PROTOCOL)
        logger.info(f"Knowledge Graph saved: {path} (nodes={self.node_count}, edges={self.edge_count})")

    def load(self, path: Path) -> None:
        """Load a persisted graph from disk."""
        if not path.exists():
            raise FileNotFoundError(f"Graph file not found: {path}")
        with open(path, "rb") as f:
            self._graph = pickle.load(f)
        logger.info(f"Knowledge Graph loaded: {path} (nodes={self.node_count}, edges={self.edge_count})")

    def merge_from(self, other: "KnowledgeGraph") -> Tuple[int, int]:
        """
        Merge all nodes and edges from another KnowledgeGraph into this one.

        Used for incremental graph updates when a new paper is added.
        Existing nodes are merged (references/aliases accumulated).
        Duplicate edges are skipped.

        Returns:
            (new_nodes_added, new_edges_added) counts.
        """
        new_nodes = 0
        new_edges = 0

        for nid in other._graph.nodes():
            node = other.get_node(nid)
            if node:
                added = self.add_entity_node(node)
                if added:
                    new_nodes += 1

        for edge in other.get_all_edges():
            try:
                added = self.add_relationship_edge(edge)
                if added:
                    new_edges += 1
            except ValueError:
                pass  # Source/target not found after node merge (shouldn't happen)

        logger.info(f"Graph merge complete: +{new_nodes} nodes, +{new_edges} edges.")
        return new_nodes, new_edges

    def __repr__(self) -> str:
        return f"KnowledgeGraph(nodes={self.node_count}, edges={self.edge_count})"
