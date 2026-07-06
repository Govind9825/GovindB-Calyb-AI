"""
rke/ontology/ontology.py
========================
Agentic AI Research domain ontology.

This is the single source of truth for the knowledge graph's type system.
All entity types, relationship types, and allowed relationship triples are
defined here. The graph builder enforces these constraints at construction time.

Design Rationale:
    - Ontology is fixed and curated by human experts — never by LLMs.
    - LLMs only extract raw text signals; this module maps them to typed nodes.
    - Stability: once defined, entity types must not be renamed without migration.
"""

from enum import Enum
from typing import Dict, List, Set
from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────
# Entity Types
# ─────────────────────────────────────────────────────────────

class EntityType(str, Enum):
    """All node types in the Agentic AI knowledge graph."""

    # Core Paper and Attribution
    PAPER = "Paper"
    AUTHOR = "Author"
    VENUE = "Venue"

    # Agentic AI Entities
    AGENT = "Agent"                    # An autonomous LLM-based agent system
    TOOL = "Tool"                      # External tool or API callable by an agent
    MEMORY = "Memory"                  # Memory mechanism (episodic, semantic, procedural)
    ENVIRONMENT = "Environment"        # Task environment or simulation the agent operates in
    BENCHMARK = "Benchmark"            # Standard evaluation benchmark
    PLANNING_STRATEGY = "PlanningStrategy"  # High-level planning approach (e.g., Tree of Thoughts)

    # Traditional Research Entities
    METHOD = "Method"                  # Algorithmic approach or model architecture
    TECHNIQUE = "Technique"            # Lower-level component or training technique
    DATASET = "Dataset"                # Training or evaluation dataset
    METRIC = "Metric"                  # Evaluation metric (BLEU, pass@k, etc.)
    EVALUATION = "Evaluation"          # Specific experimental result (method + dataset + metric + score)

    # Knowledge / Insight Entities
    FINDING = "Finding"                # Key empirical or theoretical finding
    CONTRIBUTION = "Contribution"      # Claimed novelty of a paper
    LIMITATION = "Limitation"          # Acknowledged weakness or scope restriction
    RESEARCH_GAP = "ResearchGap"       # Open problem identified in existing literature
    FUTURE_WORK = "FutureWork"         # Concrete future direction suggested by authors

    # Domain Classification
    RESEARCH_PROBLEM = "ResearchProblem"  # High-level problem being studied
    RESEARCH_AREA = "ResearchArea"        # Broader research area (multi-agent, coding, memory, etc.)
    KEYWORD = "Keyword"


# ─────────────────────────────────────────────────────────────
# Relationship Types
# ─────────────────────────────────────────────────────────────

class RelationshipType(str, Enum):
    """All directed edge types in the Agentic AI knowledge graph."""

    # Paper structural relationships
    PROPOSES = "PROPOSES"              # Paper introduces an Agent/Method/Technique/Benchmark
    ADDRESSES = "ADDRESSES"            # Paper/Agent targets a ResearchProblem
    CONTAINS_FINDING = "CONTAINS_FINDING"
    CLAIMS_CONTRIBUTION = "CLAIMS_CONTRIBUTION"
    IDENTIFIES_LIMITATION = "IDENTIFIES_LIMITATION"
    IDENTIFIES_GAP = "IDENTIFIES_GAP"
    SUGGESTS = "SUGGESTS"              # Paper suggests FutureWork
    AUTHORED_BY = "AUTHORED_BY"
    PUBLISHED_IN = "PUBLISHED_IN"
    CITES = "CITES"
    BELONGS_TO = "BELONGS_TO"         # Paper/Agent belongs to ResearchArea

    # Agent capability relationships
    IMPLEMENTS = "IMPLEMENTS"          # Agent IMPLEMENTS PlanningStrategy/Method
    USES_TOOL = "USES_TOOL"            # Agent USES_TOOL Tool
    HAS_MEMORY = "HAS_MEMORY"          # Agent HAS_MEMORY Memory
    OPERATES_IN = "OPERATES_IN"        # Agent OPERATES_IN Environment

    # Method relationships
    USES = "USES"                      # Method/Agent USES Technique
    BUILDS_ON = "BUILDS_ON"            # Method/Agent BUILDS_ON prior Method/Agent (extends)
    OUTPERFORMS = "OUTPERFORMS"        # Agent/Method OUTPERFORMS another (comparative claim)

    # Evaluation relationships
    EVALUATED_ON = "EVALUATED_ON"     # Agent/Method EVALUATED_ON Benchmark/Dataset
    MEASURED_BY = "MEASURED_BY"        # Evaluation MEASURED_BY Metric
    REPORTS = "REPORTS"                # Evaluation REPORTS on Agent/Method
    ACHIEVES = "ACHIEVES"              # Agent/Method ACHIEVES Evaluation result

    # Dataset/Benchmark relationships
    PART_OF = "PART_OF"               # Dataset PART_OF Benchmark


# ─────────────────────────────────────────────────────────────
# Valid Relationship Triples
# ─────────────────────────────────────────────────────────────

# All (source_type, relationship, target_type) triples allowed in the graph.
# This is enforced at graph construction time; invalid triples are rejected.
VALID_RELATIONS: Set[tuple] = {

    # ── Paper structural ──────────────────────────────────────
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.AGENT),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.METHOD),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.TECHNIQUE),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.BENCHMARK),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.DATASET),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.METRIC),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.TOOL),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.MEMORY),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.PLANNING_STRATEGY),
    (EntityType.PAPER, RelationshipType.PROPOSES, EntityType.ENVIRONMENT),

    (EntityType.PAPER, RelationshipType.ADDRESSES, EntityType.RESEARCH_PROBLEM),
    (EntityType.PAPER, RelationshipType.CONTAINS_FINDING, EntityType.FINDING),
    (EntityType.PAPER, RelationshipType.CLAIMS_CONTRIBUTION, EntityType.CONTRIBUTION),
    (EntityType.PAPER, RelationshipType.IDENTIFIES_LIMITATION, EntityType.LIMITATION),
    (EntityType.PAPER, RelationshipType.IDENTIFIES_GAP, EntityType.RESEARCH_GAP),
    (EntityType.PAPER, RelationshipType.SUGGESTS, EntityType.FUTURE_WORK),
    (EntityType.PAPER, RelationshipType.AUTHORED_BY, EntityType.AUTHOR),
    (EntityType.PAPER, RelationshipType.PUBLISHED_IN, EntityType.VENUE),
    (EntityType.PAPER, RelationshipType.CITES, EntityType.PAPER),
    (EntityType.PAPER, RelationshipType.BELONGS_TO, EntityType.RESEARCH_AREA),

    # ── Agent capabilities ───────────────────────────────────
    (EntityType.AGENT, RelationshipType.IMPLEMENTS, EntityType.PLANNING_STRATEGY),
    (EntityType.AGENT, RelationshipType.IMPLEMENTS, EntityType.METHOD),
    (EntityType.AGENT, RelationshipType.USES_TOOL, EntityType.TOOL),
    (EntityType.AGENT, RelationshipType.HAS_MEMORY, EntityType.MEMORY),
    (EntityType.AGENT, RelationshipType.OPERATES_IN, EntityType.ENVIRONMENT),
    (EntityType.AGENT, RelationshipType.ADDRESSES, EntityType.RESEARCH_PROBLEM),
    (EntityType.AGENT, RelationshipType.USES, EntityType.TECHNIQUE),
    (EntityType.AGENT, RelationshipType.USES, EntityType.METHOD),
    (EntityType.AGENT, RelationshipType.BUILDS_ON, EntityType.AGENT),
    (EntityType.AGENT, RelationshipType.BUILDS_ON, EntityType.METHOD),
    (EntityType.AGENT, RelationshipType.EVALUATED_ON, EntityType.BENCHMARK),
    (EntityType.AGENT, RelationshipType.EVALUATED_ON, EntityType.DATASET),
    (EntityType.AGENT, RelationshipType.ACHIEVES, EntityType.EVALUATION),
    (EntityType.AGENT, RelationshipType.OUTPERFORMS, EntityType.AGENT),
    (EntityType.AGENT, RelationshipType.OUTPERFORMS, EntityType.METHOD),
    (EntityType.AGENT, RelationshipType.BELONGS_TO, EntityType.RESEARCH_AREA),

    # ── Method relationships ─────────────────────────────────
    (EntityType.METHOD, RelationshipType.USES, EntityType.TECHNIQUE),
    (EntityType.METHOD, RelationshipType.BUILDS_ON, EntityType.METHOD),
    (EntityType.METHOD, RelationshipType.ADDRESSES, EntityType.RESEARCH_PROBLEM),
    (EntityType.METHOD, RelationshipType.EVALUATED_ON, EntityType.BENCHMARK),
    (EntityType.METHOD, RelationshipType.EVALUATED_ON, EntityType.DATASET),
    (EntityType.METHOD, RelationshipType.ACHIEVES, EntityType.EVALUATION),
    (EntityType.METHOD, RelationshipType.OUTPERFORMS, EntityType.METHOD),
    (EntityType.METHOD, RelationshipType.OUTPERFORMS, EntityType.AGENT),

    # ── Planning strategy ────────────────────────────────────
    (EntityType.PLANNING_STRATEGY, RelationshipType.USES, EntityType.TECHNIQUE),
    (EntityType.PLANNING_STRATEGY, RelationshipType.BUILDS_ON, EntityType.PLANNING_STRATEGY),

    # ── Evaluation structure ─────────────────────────────────
    (EntityType.EVALUATION, RelationshipType.REPORTS, EntityType.AGENT),
    (EntityType.EVALUATION, RelationshipType.REPORTS, EntityType.METHOD),
    (EntityType.EVALUATION, RelationshipType.MEASURED_BY, EntityType.METRIC),
    (EntityType.EVALUATION, RelationshipType.EVALUATED_ON, EntityType.BENCHMARK),
    (EntityType.EVALUATION, RelationshipType.EVALUATED_ON, EntityType.DATASET),

    # ── Memory and Tool ─────────────────────────────────────
    (EntityType.MEMORY, RelationshipType.USES, EntityType.TECHNIQUE),
    (EntityType.TOOL, RelationshipType.USES, EntityType.TECHNIQUE),

    # ── Benchmark and Dataset ────────────────────────────────
    (EntityType.DATASET, RelationshipType.PART_OF, EntityType.BENCHMARK),
    (EntityType.BENCHMARK, RelationshipType.MEASURED_BY, EntityType.METRIC),

    # ── Author ───────────────────────────────────────────────
    (EntityType.AUTHOR, RelationshipType.PUBLISHED_IN, EntityType.VENUE),
}


# ─────────────────────────────────────────────────────────────
# Ontology Query Helpers
# ─────────────────────────────────────────────────────────────

def get_valid_sources_for(relationship: RelationshipType) -> Set[EntityType]:
    """Return all entity types that can be sources of a given relationship."""
    return {src for src, rel, _ in VALID_RELATIONS if rel == relationship}


def get_valid_targets_for(relationship: RelationshipType) -> Set[EntityType]:
    """Return all entity types that can be targets of a given relationship."""
    return {tgt for _, rel, tgt in VALID_RELATIONS if rel == relationship}


def is_valid_triple(source: EntityType, relationship: RelationshipType, target: EntityType) -> bool:
    """Check whether a given (source, relationship, target) triple is ontologically valid."""
    return (source, relationship, target) in VALID_RELATIONS


# ─────────────────────────────────────────────────────────────
# API Serialization
# ─────────────────────────────────────────────────────────────

class OntologyEntitySchema(BaseModel):
    """Serialized ontology schema exposed via REST API and frontend."""
    entity_types: List[str]
    relationship_types: List[str]
    valid_relations: List[Dict[str, str]]


def get_ontology_definition() -> OntologyEntitySchema:
    """Return a serialized representation of the full ontology for API / frontend use."""
    relations = [
        {"source": src.value, "relationship": rel.value, "target": tgt.value}
        for src, rel, tgt in VALID_RELATIONS
    ]
    return OntologyEntitySchema(
        entity_types=[e.value for e in EntityType],
        relationship_types=[r.value for r in RelationshipType],
        valid_relations=relations,
    )
