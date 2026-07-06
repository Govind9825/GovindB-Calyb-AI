"""
tests/unit/test_reasoning.py
============================
Unit tests for the IntentClassifier and ReasoningEngine path queries.
"""

from unittest.mock import MagicMock
import numpy as np
import pytest

from rke.config import get_settings
from rke.graph.knowledge_graph import KnowledgeGraph, NodeData, EdgeData
from rke.ontology.ontology import EntityType, RelationshipType
from rke.reasoning.intent import IntentClassifier, QueryIntent
from rke.reasoning.engine import ReasoningEngine


def test_intent_classification():
    classifier = IntentClassifier()
    assert classifier.classify("Compare Transformers vs LSTM") == QueryIntent.COMPARISON
    assert classifier.classify("What are the gaps in attention mechanism?") == QueryIntent.GAP_FINDING
    assert classifier.classify("Show BLEU scores for BERT model") == QueryIntent.EVALUATION_SEARCH
    assert classifier.classify("Tell me about Transformer model") == QueryIntent.METHOD_SEARCH
    assert classifier.classify("Who is the author of this paper?") == QueryIntent.GENERAL_EXPLORE


def test_reasoning_engine_queries():
    settings = get_settings()
    
    # Set up mock Graph
    graph = KnowledgeGraph()
    m_node = NodeData(id="m_1", name="BERT", type=EntityType.METHOD, properties={}, aliases=["BERT"], references=[])
    d_node = NodeData(id="d_1", name="GLUE", type=EntityType.DATASET, properties={}, aliases=["GLUE"], references=[])
    graph.add_entity_node(m_node)
    graph.add_entity_node(d_node)
    
    # Mock Embedder
    embedder = MagicMock()
    embedder.embed.return_value = np.zeros(768, dtype=np.float32)
    embedder.dimension = 768
    
    # Mock Vector Index
    vector_index = MagicMock()
    # Mock returning BERT as search result
    vector_index.search.return_value = [("m_1", 0.95)]
    
    engine = ReasoningEngine(settings, graph, embedder, vector_index)
    
    # Execute query
    result = engine.query("What is the BERT model?")
    assert result.intent == QueryIntent.METHOD_SEARCH
    assert len(result.matched_entities) == 1
    assert result.matched_entities[0].id == "m_1"
