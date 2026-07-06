"""
tests/unit/test_graph.py
========================
Unit tests for custom typed knowledge graph abstraction.
"""

import pytest
from rke.graph.knowledge_graph import KnowledgeGraph, NodeData, EdgeData
from rke.ontology.ontology import EntityType, RelationshipType


def test_typed_graph_operations():
    graph = KnowledgeGraph()

    # Add valid nodes
    p_node = NodeData(
        id="paper_1", name="Paper One", type=EntityType.PAPER,
        properties={"year": 2024}, aliases=[], references=["paper_1"]
    )
    m_node = NodeData(
        id="method_1", name="Method One", type=EntityType.METHOD,
        properties={}, aliases=[], references=["paper_1"]
    )
    graph.add_entity_node(p_node)
    graph.add_entity_node(m_node)

    assert len(graph.get_all_nodes()) == 2

    # Add valid edge: Paper -> PROPOSES -> Method
    edge = EdgeData(
        source="paper_1", target="method_1",
        relationship=RelationshipType.PROPOSES, confidence=0.95,
        evidence="We introduce Method One", timestamp=0.0, paper_id="paper_1"
    )
    graph.add_relationship_edge(edge)
    
    assert len(graph.get_all_edges()) == 1
    
    # Try adding invalid edge (ontology violation): Method -> REPORTS_EVAL -> Paper
    invalid_edge = EdgeData(
        source="method_1", target="paper_1",
        relationship=RelationshipType.REPORTS_EVAL, confidence=0.8,
        evidence="violation", timestamp=0.0, paper_id="paper_1"
    )
    graph.add_relationship_edge(invalid_edge)
    
    # Edge count should remain 1
    assert len(graph.get_all_edges()) == 1
