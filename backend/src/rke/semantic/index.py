"""
rke/semantic/index.py
=====================
FAISS vector search index management for the canonical entity semantic layer.

Supports two operation modes:
    - FAISS IndexFlatIP: exact inner product search (loaded when faiss-cpu is installed)
    - Pure NumPy fallback: exact cosine search using dot products on normalized vectors

Incremental operation:
    - add_entities_incremental(): add new entity embeddings without full rebuild
    - save() / load(): persist index state across pipeline runs

Design:
    Embeddings are only generated for canonical entity nodes (names + descriptions).
    Document chunks are never embedded. This is a semantic index, not a RAG system.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Tuple, Optional
import numpy as np

logger = logging.getLogger(__name__)


class EntityVectorIndex:
    """FAISS-based or Numpy-based semantic lookup index for canonical entities."""

    def __init__(self, index_path: Path, id_map_path: Path, dimension: int = 768) -> None:
        self.index_path = index_path
        self.id_map_path = id_map_path
        self.dimension = dimension
        
        # ID Maps: mapping integer offset index -> entity canonical UUID
        self.id_map: Dict[str, str] = {}  # "0" -> "ent_..."
        self.embeddings_list: List[np.ndarray] = []
        self.index = None
        
        self._init_index()

    def _init_index(self) -> None:
        try:
            import faiss
            # Flat L2 / Cosine index (we normalize vectors so L2 search corresponds to Cosine search)
            self.index = faiss.IndexFlatIP(self.dimension)
            logger.info("FAISS IndexFlatIP initialized.")
        except ImportError:
            logger.warning("FAISS not installed. Falling back to pure Numpy exact vector matching.")
            self.index = None

    def add_entity(self, entity_id: str, embedding: np.ndarray) -> None:
        """Add a single entity's embedding vector to the index."""
        # Ensure float32 format
        vector = np.array(embedding, dtype=np.float32)
        if vector.shape != (self.dimension,):
            raise ValueError(f"Vector dimensions must be {self.dimension}, got {vector.shape}")
        
        offset = len(self.id_map)
        self.id_map[str(offset)] = entity_id

        if self.index is not None:
            # Reshape for FAISS: batch size 1
            self.index.add(vector.reshape(1, -1))
        else:
            self.embeddings_list.append(vector)

    def search(self, query_embedding: np.ndarray, top_k: int = 5) -> List[Tuple[str, float]]:
        """
        Search for nearest entities.
        Returns a list of tuples (entity_id, cosine_similarity).
        """
        vector = np.array(query_embedding, dtype=np.float32).reshape(1, -1)
        
        if not self.id_map:
            return []

        # Adjust top_k if index has fewer elements
        actual_k = min(top_k, len(self.id_map))

        if self.index is not None:
            # FAISS search
            similarities, indices = self.index.search(vector, actual_k)
            results = []
            for sim, idx in zip(similarities[0], indices[0]):
                if idx == -1:
                    continue
                ent_id = self.id_map.get(str(idx))
                if ent_id:
                    results.append((ent_id, float(sim)))
            return results
        else:
            # Pure Numpy fallback search
            if not self.embeddings_list:
                return []
            
            # Stack all stored vectors
            matrix = np.vstack(self.embeddings_list)
            # Query vector shape: (768,)
            q = vector.flatten()
            
            # Compute dot product (since vectors are unit length, this is Cosine similarity)
            similarities = np.dot(matrix, q)
            # Get top_k indices sorted descending
            top_indices = np.argsort(similarities)[::-1][:actual_k]
            
            results = []
            for idx in top_indices:
                ent_id = self.id_map.get(str(idx))
                if ent_id:
                    results.append((ent_id, float(similarities[idx])))
            return results

    def add_entities_incremental(
        self,
        entity_ids: List[str],
        embeddings: List[np.ndarray],
    ) -> int:
        """
        Add new entity embeddings to the index without full rebuild.

        This is the core of incremental pipeline support.
        Only entities not already in the index are added.

        Args:
            entity_ids: List of canonical entity IDs.
            embeddings: Corresponding embedding vectors.

        Returns:
            Number of new entities added.
        """
        existing_ids = set(self.id_map.values())
        added = 0
        for ent_id, emb in zip(entity_ids, embeddings):
            if ent_id not in existing_ids:
                self.add_entity(ent_id, emb)
                added += 1
        logger.info(f"Incremental index update: +{added} new entities (total={len(self.id_map)}).")
        return added

    def get_indexed_entity_ids(self) -> set:
        """Return the set of entity IDs currently in the index."""
        return set(self.id_map.values())

    def save(self) -> None:
        """Persist vector index and ID map to disk."""
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.id_map_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Save ID map
        with open(self.id_map_path, "w", encoding="utf-8") as f:
            json.dump(self.id_map, f, indent=2)

        # Save index data
        if self.index is not None:
            import faiss
            faiss.write_index(self.index, str(self.index_path))
        else:
            # Save Numpy matrix
            if self.embeddings_list:
                matrix = np.vstack(self.embeddings_list)
                np.save(str(self.index_path) + ".npy", matrix)

        logger.info(f"Vector index saved to {self.index_path}")

    def load(self) -> None:
        """Load vector index and ID map from disk."""
        if not self.id_map_path.exists():
            raise FileNotFoundError(f"Vector ID map not found: {self.id_map_path}")
            
        with open(self.id_map_path, "r", encoding="utf-8") as f:
            self.id_map = json.load(f)

        if self.index is not None and self.index_path.exists():
            import faiss
            self.index = faiss.read_index(str(self.index_path))
        else:
            # Load Numpy matrix
            matrix_path = Path(str(self.index_path) + ".npy")
            if matrix_path.exists():
                matrix = np.load(matrix_path)
                self.embeddings_list = [row for row in matrix]
            else:
                logger.warning("No numpy index file found. Initializing empty embeddings list.")
                self.embeddings_list = []

        logger.info(f"Vector index loaded successfully. Indexed nodes: {len(self.id_map)}")
