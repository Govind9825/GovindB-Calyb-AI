"""
rke/semantic/builder.py
=======================
Builds the semantic layer vector index using entities from the KnowledgeGraph.
Employs local embedder to embed entity representation string.
"""

import logging
from pathlib import Path
from rke.config import Settings
from rke.graph.knowledge_graph import KnowledgeGraph
from rke.semantic.embedder import LocalEmbedder
from rke.semantic.index import EntityVectorIndex

logger = logging.getLogger(__name__)


class SemanticLayerBuilder:
    """Service to create entity embeddings and populate FAISS search indices."""

    def __init__(self, settings: Settings, embedder: LocalEmbedder) -> None:
        self.settings = settings
        self.embedder = embedder

    def build_index(self, graph: KnowledgeGraph) -> EntityVectorIndex:
        """
        Extract canonical entities from the graph, generate embeddings,
        and write them to the FAISS/Numpy index.
        """
        logger.info("Initializing vector index build for entity semantic search...")
        
        index_path = Path(self.settings.faiss.index_path)
        id_map_path = Path(self.settings.faiss.id_map_path)
        
        vector_index = EntityVectorIndex(
            index_path=index_path,
            id_map_path=id_map_path,
            dimension=self.embedder.dimension
        )

        nodes = graph.get_all_nodes()
        logger.info(f"Generating embeddings for {len(nodes)} entities...")

        # Process nodes and embed them
        for node in nodes:
            # Construct a rich text representation of the entity for embedding
            # Concatenates name, aliases, description, and entity type
            aliases_str = f" Aliases: {', '.join(node.aliases)}." if node.aliases else ""
            repr_text = (
                f"Entity Type: {node.type.value}. Name: {node.name}."
                f"{aliases_str} Description: {node.properties.get('description', '') or node.properties.get('statement', '')}"
            )

            # Generate embedding
            emb = self.embedder.embed(repr_text)
            
            # Register in the index
            vector_index.add_entity(node.id, emb)

        # Save index files
        vector_index.save()
        logger.info("Vector index generation complete.")
        return vector_index
