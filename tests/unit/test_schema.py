"""
tests/unit/test_schema.py
=========================
Unit tests for the Pydantic structured extraction schema.
"""

import pytest
from rke.extraction.schema import PaperExtraction, ExtractedPaperMetadata, EntitiesContainer


def test_valid_paper_extraction_parsing():
    payload = {
        "paper_id": "test_hash_123",
        "metadata": {
            "title": "Attention Is All You Need",
            "authors": ["Ashish Vaswani", "Noam Shazeer"],
            "year": 2017,
            "venue": "NIPS",
            "doi": "10.48550/arXiv.1706.03762",
            "url": "https://arxiv.org/abs/1706.03762"
        },
        "entities": {
            "methods": [
                {
                    "name": "Transformer",
                    "description": "A novel sequence-to-sequence model architecture based solely on attention mechanisms.",
                    "aliases": ["Transformer Architecture"]
                }
            ],
            "research_problems": [
                {
                    "name": "Machine Translation",
                    "description": "Translating natural language sentences from a source language to a target language.",
                    "domain": "NLP"
                }
            ]
        },
        "relationships": [
            {
                "source_type": "Paper",
                "source_name": "Attention Is All You Need",
                "relationship": "PROPOSES",
                "target_type": "Method",
                "target_name": "Transformer",
                "confidence": 0.99,
                "evidence": "We propose a new simple network architecture, the Transformer..."
            }
        ]
    }
    
    extraction = PaperExtraction.model_validate(payload)
    assert extraction.paper_id == "test_hash_123"
    assert extraction.metadata.title == "Attention Is All You Need"
    assert len(extraction.entities.methods) == 1
    assert extraction.entities.methods[0].name == "Transformer"
    assert len(extraction.relationships) == 1
    assert extraction.relationships[0].relationship.value == "PROPOSES"
