"""
tests/unit/test_normalization.py
================================
Unit tests for deterministic normalization and entity resolution.
"""

from rke.config import get_settings
from rke.normalization.normalization import Normalizer
from rke.ontology.ontology import EntityType


def test_alias_normalization_exact_and_fuzzy():
    settings = get_settings()
    normalizer = Normalizer(settings)

    # Register first method
    id_1 = normalizer.resolve_and_register(
        name="Transformer Model",
        entity_type=EntityType.METHOD,
        description="Attention based model.",
        aliases=["Transformer"],
        paper_id="paper_1"
    )

    # Register second method (should match alias or fuzzy)
    id_2 = normalizer.resolve_and_register(
        name="Transformer",
        entity_type=EntityType.METHOD,
        description="Attention-only architecture.",
        aliases=[],
        paper_id="paper_2"
    )

    assert id_1 == id_2
    canonical = normalizer.registry.entities[id_1]
    assert "paper_1" in canonical.source_papers
    assert "paper_2" in canonical.source_papers
    assert "Transformer Model" in canonical.aliases
    assert "Transformer" in canonical.aliases
