"""
rke/normalization/normalization.py
==================================
Deterministic entity normalization and canonical ID resolution for Agentic AI research.

Pipeline:
    Raw Extraction (per-paper) → Normalizer → EntityRegistry (canonical)

The Normalizer resolves duplicates across papers using three strategies in order:
    1. Exact name/alias match (string equality after lowercasing)
    2. Fuzzy string similarity (difflib SequenceMatcher)
    3. Semantic embedding similarity (BAAI/bge-base-en-v1.5 via LocalEmbedder)

Canonical entities get stable IDs (ent_<12-char hex>) that persist across pipeline runs.

Design Decisions:
    - Normalization is type-scoped: "BERT" as a Method and "BERT" as an Agent are separate nodes.
    - Longer descriptions win (more information is preserved over shorter ones).
    - All aliases are accumulated — never discarded.
    - Paper source references are tracked for provenance.
"""

import difflib
import logging
import uuid
from typing import Any, Dict, List, Optional, Set

from pydantic import BaseModel, Field

from rke.config import Settings
from rke.extraction.schema import PaperExtraction
from rke.ontology.ontology import EntityType

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Canonical Entity Model
# ─────────────────────────────────────────────────────────────

class CanonicalEntity(BaseModel):
    """The normalized, consolidated representation of a knowledge graph entity."""

    id: str = Field(default_factory=lambda: f"ent_{uuid.uuid4().hex[:12]}")
    name: str
    type: EntityType
    description: str = ""
    aliases: Set[str] = Field(default_factory=set)
    source_papers: Set[str] = Field(default_factory=set)  # set of paper hash IDs
    properties: Dict[str, Any] = Field(default_factory=dict)

    model_config = {"arbitrary_types_allowed": True}


class EntityRegistry(BaseModel):
    """
    The canonical entity registry used during graph construction.
    Contains all resolved entities and lookup tables for fast resolution.
    """
    entities: Dict[str, CanonicalEntity] = Field(default_factory=dict)   # id → entity
    name_to_id: Dict[str, str] = Field(default_factory=dict)              # normalized_name → id

    model_config = {"arbitrary_types_allowed": True}


# ─────────────────────────────────────────────────────────────
# Normalizer Service
# ─────────────────────────────────────────────────────────────

class Normalizer:
    """
    Service responsible for resolving extracted entities to canonical graph nodes.

    Initialization:
        normalizer = Normalizer(settings)
        # Optionally pass a LocalEmbedder for semantic matching
        normalizer = Normalizer(settings, embedder=embedder)

    Usage:
        registry = normalizer.normalize_pipeline(extractions)
    """

    def __init__(self, settings: Settings, embedder: Optional[Any] = None) -> None:
        self.settings = settings
        self.embedder = embedder
        self.registry = EntityRegistry()

    # ─── Private Helpers ───────────────────────────────────────

    def _norm(self, name: str) -> str:
        """Lowercase, strip, collapse whitespace."""
        return " ".join(name.strip().lower().split())

    def _find_exact_match(self, name: str, entity_type: EntityType) -> Optional[str]:
        """Check if name or any alias maps exactly to an existing canonical entity of the same type."""
        norm = self._norm(name)
        candidate_id = self.registry.name_to_id.get(norm)
        if candidate_id and self.registry.entities[candidate_id].type == entity_type:
            return candidate_id
        # Scan aliases as secondary check
        for ent_id, ent in self.registry.entities.items():
            if ent.type != entity_type:
                continue
            for alias in ent.aliases:
                if self._norm(alias) == norm:
                    return ent_id
        return None

    def _find_fuzzy_match(self, name: str, entity_type: EntityType) -> Optional[str]:
        """String similarity matching using difflib SequenceMatcher."""
        norm = self._norm(name)
        threshold = self.settings.normalization.fuzzy_threshold
        best_id: Optional[str] = None
        best_ratio = 0.0

        for ent_id, ent in self.registry.entities.items():
            if ent.type != entity_type:
                continue
            candidates = [ent.name] + list(ent.aliases)
            for candidate in candidates:
                ratio = difflib.SequenceMatcher(None, norm, self._norm(candidate)).ratio()
                if ratio > best_ratio and ratio >= threshold:
                    best_ratio = ratio
                    best_id = ent_id

        if best_id:
            matched_name = self.registry.entities[best_id].name
            logger.debug(f"Fuzzy match: '{name}' → '{matched_name}' (score={best_ratio:.2f})")
        return best_id

    def _find_embedding_match(self, name: str, entity_type: EntityType) -> Optional[str]:
        """Semantic similarity via BAAI/bge-base-en-v1.5 embeddings."""
        if not self.embedder or not self.settings.normalization.enable_embedding_matching:
            return None
        try:
            threshold = self.settings.normalization.similarity_threshold
            name_emb = self.embedder.embed(name)
            best_id: Optional[str] = None
            best_sim = 0.0

            for ent_id, ent in self.registry.entities.items():
                if ent.type != entity_type:
                    continue
                ent_emb = self.embedder.embed(ent.name)
                sim = float(
                    sum(a * b for a, b in zip(name_emb, ent_emb))
                    / (sum(a**2 for a in name_emb) ** 0.5 * sum(b**2 for b in ent_emb) ** 0.5 + 1e-9)
                )
                if sim > best_sim and sim >= threshold:
                    best_sim = sim
                    best_id = ent_id

            if best_id:
                matched_name = self.registry.entities[best_id].name
                logger.debug(f"Semantic match: '{name}' → '{matched_name}' (sim={best_sim:.2f})")
            return best_id
        except Exception as exc:
            logger.warning(f"Embedding match failed for '{name}': {exc}")
            return None

    # ─── Core Resolution ──────────────────────────────────────

    def resolve_and_register(
        self,
        name: str,
        entity_type: EntityType,
        description: str,
        aliases: List[str],
        paper_id: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Resolve a name to a canonical entity ID, creating one if it doesn't exist.

        Resolution order:
            1. Exact name/alias match
            2. Fuzzy string similarity
            3. Semantic embedding similarity
            4. Create new canonical entity

        Returns:
            The canonical entity ID (stable across runs).
        """
        matched_id = (
            self._find_exact_match(name, entity_type)
            or self._find_fuzzy_match(name, entity_type)
            or self._find_embedding_match(name, entity_type)
        )

        if matched_id:
            ent = self.registry.entities[matched_id]
            ent.source_papers.add(paper_id)
            # Prefer longer descriptions (more informative)
            if description and len(description) > len(ent.description):
                ent.description = description
            # Accumulate all aliases
            ent.aliases.add(name)
            ent.aliases.update(aliases)
            # Merge properties (new values win for same keys)
            if properties:
                ent.properties.update(properties)
            return matched_id

        # Create new canonical entity
        canonical = CanonicalEntity(
            name=name,
            type=entity_type,
            description=description,
            aliases=set(aliases) | {name},
            source_papers={paper_id},
            properties=properties or {},
        )
        self.registry.entities[canonical.id] = canonical
        self.registry.name_to_id[self._norm(name)] = canonical.id
        for alias in aliases:
            self.registry.name_to_id[self._norm(alias)] = canonical.id
        return canonical.id

    # ─── Pipeline Entry Point ─────────────────────────────────

    def normalize_pipeline(self, extractions: List[PaperExtraction]) -> EntityRegistry:
        """
        Process a list of PaperExtraction objects, registering all entities.

        This is the primary entry point for batch normalization during graph builds.
        For incremental updates, call normalize_single() instead.

        Returns:
            The fully populated EntityRegistry.
        """
        logger.info(f"Normalizing {len(extractions)} paper extraction(s)...")

        for ext in extractions:
            self.normalize_single(ext)

        logger.info(
            f"Normalization complete. {len(self.registry.entities)} canonical entities "
            f"from {len(extractions)} paper(s)."
        )
        return self.registry

    def normalize_single(self, ext: PaperExtraction) -> None:
        """
        Normalize a single PaperExtraction into the current registry.
        Supports incremental operation — safe to call on an already-populated registry.
        """
        pid = ext.paper_id
        entities = ext.entities

        # ── Agentic AI entities ───────────────────────────────
        for agent in entities.agents:
            props: Dict[str, Any] = {}
            if agent.capabilities:
                props["capabilities"] = agent.capabilities
            if agent.backbone_llm:
                props["backbone_llm"] = agent.backbone_llm
            self.resolve_and_register(agent.name, EntityType.AGENT, agent.description, agent.aliases, pid, props)

        for tool in entities.tools:
            props = {"tool_type": tool.tool_type} if tool.tool_type else {}
            self.resolve_and_register(tool.name, EntityType.TOOL, tool.description, tool.aliases, pid, props)

        for mem in entities.memories:
            props = {"memory_type": mem.memory_type} if mem.memory_type else {}
            self.resolve_and_register(mem.name, EntityType.MEMORY, mem.description, mem.aliases, pid, props)

        for env in entities.environments:
            props = {"env_type": env.env_type} if env.env_type else {}
            self.resolve_and_register(env.name, EntityType.ENVIRONMENT, env.description, env.aliases, pid, props)

        for bench in entities.benchmarks:
            props: Dict[str, Any] = {}
            if bench.tasks:
                props["tasks"] = bench.tasks
            if bench.num_tasks is not None:
                props["num_tasks"] = bench.num_tasks
            self.resolve_and_register(bench.name, EntityType.BENCHMARK, bench.description, bench.aliases, pid, props)

        for ps in entities.planning_strategies:
            props = {"strategy_type": ps.strategy_type} if ps.strategy_type else {}
            self.resolve_and_register(ps.name, EntityType.PLANNING_STRATEGY, ps.description, ps.aliases, pid, props)

        # ── Traditional entities ──────────────────────────────
        for method in entities.methods:
            props = {"category": method.category} if method.category else {}
            self.resolve_and_register(method.name, EntityType.METHOD, method.description, method.aliases, pid, props)

        for technique in entities.techniques:
            self.resolve_and_register(technique.name, EntityType.TECHNIQUE, technique.description, technique.aliases, pid)

        for dataset in entities.datasets:
            props = {}
            if dataset.size:
                props["size"] = dataset.size
            if dataset.modality:
                props["modality"] = dataset.modality
            if dataset.domain:
                props["domain"] = dataset.domain
            self.resolve_and_register(dataset.name, EntityType.DATASET, dataset.description, dataset.aliases, pid, props)

        for metric in entities.metrics:
            props = {"higher_is_better": metric.higher_is_better}
            if metric.unit:
                props["unit"] = metric.unit
            self.resolve_and_register(metric.name, EntityType.METRIC, metric.description, metric.aliases, pid, props)

        for rp in entities.research_problems:
            props = {"domain": rp.domain} if rp.domain else {}
            self.resolve_and_register(rp.name, EntityType.RESEARCH_PROBLEM, rp.description, rp.aliases, pid, props)

        for ra in entities.research_areas:
            self.resolve_and_register(ra.name, EntityType.RESEARCH_AREA, ra.name, [], pid)

        # ── Paper entity ──────────────────────────────────────
        meta = ext.metadata
        paper_props: Dict[str, Any] = {
            "title": meta.title,
            "authors": meta.authors,
            "year": meta.year,
            "venue": meta.venue,
            "arxiv_id": meta.arxiv_id,
            "doi": meta.doi,
            "abstract": meta.abstract or "",
        }
        self.resolve_and_register(meta.title, EntityType.PAPER, meta.abstract or meta.title, [], pid, paper_props)

        # ── Knowledge entities (unique per-paper, no merging) ──
        for idx, finding in enumerate(entities.findings):
            self.resolve_and_register(
                name=f"Finding-{pid[:6]}-{idx}",
                entity_type=EntityType.FINDING,
                description=finding.statement,
                aliases=[],
                paper_id=pid,
                properties={"statement": finding.statement, "evidence_quote": finding.evidence_quote, "is_quantitative": finding.is_quantitative},
            )

        for idx, contrib in enumerate(entities.contributions):
            self.resolve_and_register(
                name=f"Contribution-{pid[:6]}-{idx}",
                entity_type=EntityType.CONTRIBUTION,
                description=contrib.statement,
                aliases=[],
                paper_id=pid,
                properties={"statement": contrib.statement, "contribution_type": contrib.contribution_type},
            )

        for idx, lim in enumerate(entities.limitations):
            self.resolve_and_register(
                name=f"Limitation-{pid[:6]}-{idx}",
                entity_type=EntityType.LIMITATION,
                description=lim.statement,
                aliases=[],
                paper_id=pid,
                properties={"statement": lim.statement, "severity": lim.severity},
            )

        for idx, gap in enumerate(entities.research_gaps):
            self.resolve_and_register(
                name=f"ResearchGap-{pid[:6]}-{idx}",
                entity_type=EntityType.RESEARCH_GAP,
                description=gap.statement,
                aliases=[],
                paper_id=pid,
                properties={"statement": gap.statement, "domain": gap.domain or ""},
            )

        for idx, fw in enumerate(entities.future_works):
            self.resolve_and_register(
                name=f"FutureWork-{pid[:6]}-{idx}",
                entity_type=EntityType.FUTURE_WORK,
                description=fw.statement,
                aliases=[],
                paper_id=pid,
                properties={"statement": fw.statement},
            )
