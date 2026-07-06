"""
tests/integration/test_pipeline.py
==================================
Integration test validating the full ingestion-extraction-normalization-graph-reasoning pipeline.
Runs fully offline with mock extraction.
"""

import os
from pathlib import Path
from rke.config import get_settings, reset_settings
from rke.ingestion.loader import PaperLoader
from rke.extraction.extractor import ExtractionService
from rke.normalization.normalization import Normalizer
from rke.graph.builder import GraphBuilder
from rke.semantic.embedder import LocalEmbedder
from rke.semantic.builder import SemanticLayerBuilder
from rke.reasoning.engine import ReasoningEngine


def test_full_pipeline_integration(tmp_path):
    # Setup temporary configurations
    os.environ["RKE_MOCK_EXTRACTION"] = "true"
    
    settings = get_settings()
    # Direct settings to temp folders to keep test execution isolated
    settings.paths.papers_dir = tmp_path / "papers"
    settings.paths.extractions_dir = tmp_path / "extractions"
    settings.paths.cache_dir = tmp_path / "cache"
    settings.paths.knowledge_dir = tmp_path / "knowledge"
    settings.graph.persistence_path = tmp_path / "knowledge" / "graph.pkl"
    settings.faiss.index_path = tmp_path / "embeddings" / "entity_index.faiss"
    settings.faiss.id_map_path = tmp_path / "embeddings" / "entity_id_map.json"
    
    settings.paths.ensure_all()
    Path(settings.faiss.index_path).parent.mkdir(parents=True, exist_ok=True)

    # 1. Create a dummy paper text file that acts as our paper
    dummy_pdf = settings.paths.papers_dir / "attention_is_all_you_need.pdf"
    with open(dummy_pdf, "wb") as f:
        # Write dummy bytes representing a PDF
        f.write(b"%PDF-1.4 dummy contents with Transformer and Machine Translation reference")

    # 2. Ingest with mocked parser
    from unittest.mock import patch
    from rke.ingestion.parser import ParsedPaper, ParsedSection
    
    mock_parsed = ParsedPaper(
        hash_id="dummy_hash_123",
        file_path=str(dummy_pdf),
        title="attention_is_all_you_need",
        abstract="This paper proposes Transformer model for Machine Translation task.",
        full_text="Transformer model is proposed. Evaluation achieved on GLUE.",
        sections=[ParsedSection(title="Abstract", content="Transformer model is proposed.", page_start=1, page_end=1)]
    )

    loader = PaperLoader(settings)
    discovered = loader.discover_papers()
    assert len(discovered) == 1

    with patch.object(loader.parser, 'parse', return_value=mock_parsed):
        papers_loaded = list(loader.load_papers(force_reparse=True))
        assert len(papers_loaded) == 1
        pdf_path, parsed_paper, cached = papers_loaded[0]
        assert parsed_paper.hash_id == "dummy_hash_123"

    # 3. Extract (triggers mock generator offline)
    extractor = ExtractionService(settings)
    extraction = extractor.extract(parsed_paper, force=True)
    assert extraction.metadata.title == "attention_is_all_you_need"

    # 4. Normalize
    normalizer = Normalizer(settings)
    registry = normalizer.normalize_pipeline([extraction])
    assert len(registry.entities) > 0

    # 5. Graph build
    builder = GraphBuilder(settings)
    graph = builder.build(registry, [extraction])
    assert len(graph.get_all_nodes()) > 0
    assert len(graph.get_all_edges()) > 0

    # 6. Semantic build
    embedder = LocalEmbedder(model_name=settings.embeddings.model_name, device="cpu")
    semantic_builder = SemanticLayerBuilder(settings, embedder)
    vector_index = semantic_builder.build_index(graph)
    assert len(vector_index.id_map) > 0

    # 7. Query/Reasoning
    engine = ReasoningEngine(settings, graph, embedder, vector_index)
    result = engine.query("Tell me about Transformer model")
    assert result.confidence_score > 0.0
    
    # Reset configuration singleton
    reset_settings()
