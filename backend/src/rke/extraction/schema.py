"""
rke/extraction/schema.py
========================
Pydantic V2 extraction schema for Agentic AI research papers.

This schema defines the exact JSON structure Claude must produce.
The extraction is STRICTLY structural — Claude reads text, produces JSON.
It does NOT infer relationships, design ontology, or perform reasoning.

All entities and relationships here map 1-to-1 to the ontology defined
in rke/ontology/ontology.py. Changes to the ontology must be reflected here.
"""

from typing import List, Optional
from pydantic import BaseModel, Field, field_validator

from rke.ontology.ontology import EntityType, RelationshipType


# ─────────────────────────────────────────────────────────────
# Paper Metadata
# ─────────────────────────────────────────────────────────────

class ExtractedPaperMetadata(BaseModel):
    """Top-level metadata extracted from the paper's header or first page."""
    title: str = Field(..., description="Official paper title")
    authors: List[str] = Field(default_factory=list, description="Author full names in order")
    year: Optional[int] = Field(None, description="Publication year")
    venue: Optional[str] = Field(None, description="Conference, journal, or workshop name (e.g., NeurIPS, ICLR, arXiv)")
    arxiv_id: Optional[str] = Field(None, description="arXiv identifier e.g. 2210.03629")
    doi: Optional[str] = Field(None, description="Digital Object Identifier if available")
    abstract: Optional[str] = Field(None, description="Paper abstract (first 500 characters if long)")


# ─────────────────────────────────────────────────────────────
# Base Entity Models
# ─────────────────────────────────────────────────────────────

class ExtractedEntity(BaseModel):
    """Base model for any extracted named entity."""
    name: str = Field(..., description="Canonical name of the entity")
    description: str = Field(..., description="One sentence description from the paper's perspective")
    aliases: List[str] = Field(default_factory=list, description="Alternate names, abbreviations, or acronyms")


# ─────────────────────────────────────────────────────────────
# Agentic AI Entity Models
# ─────────────────────────────────────────────────────────────

class ExtractedAgent(ExtractedEntity):
    """An autonomous LLM-based agent system introduced or studied in the paper."""
    capabilities: List[str] = Field(default_factory=list, description="Key capabilities e.g. 'code execution', 'web browsing', 'multi-step planning'")
    backbone_llm: Optional[str] = Field(None, description="Underlying LLM used e.g. 'GPT-4', 'Claude', 'Llama'")


class ExtractedTool(ExtractedEntity):
    """An external tool or API that an agent can call."""
    tool_type: Optional[str] = Field(None, description="Category e.g. 'Code Executor', 'Search Engine', 'Calculator', 'Browser'")


class ExtractedMemory(ExtractedEntity):
    """A memory mechanism used by or proposed for agents."""
    memory_type: Optional[str] = Field(None, description="e.g. 'Episodic', 'Semantic', 'Working', 'Procedural', 'External'")


class ExtractedEnvironment(ExtractedEntity):
    """A task environment or simulation where agents operate."""
    env_type: Optional[str] = Field(None, description="e.g. 'Web', 'Terminal', 'Game', 'Coding', 'Embodied'")


class ExtractedBenchmark(ExtractedEntity):
    """A standard evaluation benchmark for agents or methods."""
    tasks: List[str] = Field(default_factory=list, description="Types of tasks covered e.g. 'Software Engineering', 'Question Answering'")
    num_tasks: Optional[int] = Field(None, description="Number of test instances if stated")


class ExtractedPlanningStrategy(ExtractedEntity):
    """A planning or reasoning strategy used by agents."""
    strategy_type: Optional[str] = Field(None, description="e.g. 'Tree Search', 'Chain of Thought', 'ReAct Loop', 'Monte Carlo'")


# ─────────────────────────────────────────────────────────────
# Traditional Research Entity Models
# ─────────────────────────────────────────────────────────────

class ExtractedMethod(ExtractedEntity):
    """A general algorithmic method or model architecture."""
    category: Optional[str] = Field(None, description="e.g. 'Architecture', 'Training', 'Prompting', 'Fine-tuning'")


class ExtractedTechnique(ExtractedEntity):
    """A lower-level technique or component used within a method."""
    pass


class ExtractedDataset(ExtractedEntity):
    """A training or evaluation dataset."""
    size: Optional[str] = Field(None, description="e.g. '10K examples', '1M tokens'")
    modality: Optional[str] = Field(None, description="e.g. 'Text', 'Code', 'Multimodal'")
    domain: Optional[str] = Field(None, description="e.g. 'NLP', 'Code', 'Web Navigation'")


class ExtractedMetric(ExtractedEntity):
    """An evaluation metric used to measure performance."""
    higher_is_better: bool = Field(True, description="True if higher score is better")
    unit: Optional[str] = Field(None, description="e.g. '%', 'tokens', 'score'")


class ExtractedResearchProblem(ExtractedEntity):
    """A scientific problem or challenge addressed in the paper."""
    domain: Optional[str] = Field(None, description="Research domain e.g. 'Agentic AI', 'Multi-Agent Systems', 'Memory'")


class ExtractedResearchArea(BaseModel):
    """A broad research area the paper belongs to."""
    name: str = Field(..., description="e.g. 'Multi-Agent Collaboration', 'Coding Agents', 'Planning'")


# ─────────────────────────────────────────────────────────────
# Knowledge / Insight Entity Models
# ─────────────────────────────────────────────────────────────

class ExtractedFinding(BaseModel):
    """A key empirical or theoretical finding from the paper."""
    statement: str = Field(..., description="The finding stated clearly")
    evidence_quote: str = Field(..., description="Direct quote from the paper supporting this finding")
    is_quantitative: bool = Field(False, description="True if the finding includes a numerical result")


class ExtractedContribution(BaseModel):
    """A specific claimed novelty or contribution."""
    statement: str = Field(..., description="The contribution described concisely")
    contribution_type: str = Field("Empirical", description="One of: Theoretical, Empirical, System, Dataset, Benchmark")


class ExtractedLimitation(BaseModel):
    """An acknowledged weakness, failure mode, or scope restriction."""
    statement: str = Field(..., description="The limitation described precisely")
    severity: str = Field("Minor", description="One of: Minor, Major, Critical")


class ExtractedResearchGap(BaseModel):
    """An open problem or unresolved challenge identified in the paper."""
    statement: str = Field(..., description="The gap described precisely")
    domain: Optional[str] = Field(None, description="The research area this gap falls under")


class ExtractedFutureWork(BaseModel):
    """A concrete future research direction suggested by the authors."""
    statement: str = Field(..., description="The suggested direction")


# ─────────────────────────────────────────────────────────────
# Evaluation Record
# ─────────────────────────────────────────────────────────────

class ExtractedEvaluation(BaseModel):
    """A specific experimental result: method evaluated on a benchmark with a metric."""
    agent_or_method_name: str = Field(..., description="Name of the agent or method evaluated")
    benchmark_or_dataset_name: str = Field(..., description="Name of the benchmark or dataset")
    metric_name: str = Field(..., description="Name of the evaluation metric")
    score: float = Field(..., description="Reported numerical score")
    conditions: Optional[str] = Field(None, description="Experimental conditions e.g. 'zero-shot', '5-shot', 'GPT-4 backbone'")
    is_sota: bool = Field(False, description="True if the paper claims this is state-of-the-art")


# ─────────────────────────────────────────────────────────────
# Relationship Record
# ─────────────────────────────────────────────────────────────

class ExtractedRelationship(BaseModel):
    """A directed relationship between two entities, grounded in evidence."""
    source_type: EntityType = Field(..., description="Ontology type of source entity")
    source_name: str = Field(..., description="Name of source entity")
    relationship: RelationshipType = Field(..., description="Relationship type")
    target_type: EntityType = Field(..., description="Ontology type of target entity")
    target_name: str = Field(..., description="Name of target entity")
    confidence: float = Field(0.85, ge=0.0, le=1.0, description="Extraction confidence (0-1)")
    evidence: str = Field(..., description="Direct quote or paraphrase from the paper")
    page: Optional[int] = Field(None, description="Page number if known")


# ─────────────────────────────────────────────────────────────
# Entities Container
# ─────────────────────────────────────────────────────────────

class EntitiesContainer(BaseModel):
    """Container grouping all extracted entities by their ontology type."""

    # Agentic AI entities
    agents: List[ExtractedAgent] = Field(default_factory=list)
    tools: List[ExtractedTool] = Field(default_factory=list)
    memories: List[ExtractedMemory] = Field(default_factory=list)
    environments: List[ExtractedEnvironment] = Field(default_factory=list)
    benchmarks: List[ExtractedBenchmark] = Field(default_factory=list)
    planning_strategies: List[ExtractedPlanningStrategy] = Field(default_factory=list)

    # Traditional research entities
    methods: List[ExtractedMethod] = Field(default_factory=list)
    techniques: List[ExtractedTechnique] = Field(default_factory=list)
    datasets: List[ExtractedDataset] = Field(default_factory=list)
    metrics: List[ExtractedMetric] = Field(default_factory=list)
    research_problems: List[ExtractedResearchProblem] = Field(default_factory=list)
    research_areas: List[ExtractedResearchArea] = Field(default_factory=list)

    # Knowledge / insight entities
    findings: List[ExtractedFinding] = Field(default_factory=list)
    contributions: List[ExtractedContribution] = Field(default_factory=list)
    limitations: List[ExtractedLimitation] = Field(default_factory=list)
    research_gaps: List[ExtractedResearchGap] = Field(default_factory=list)
    future_works: List[ExtractedFutureWork] = Field(default_factory=list)


# ─────────────────────────────────────────────────────────────
# Root Extraction Model
# ─────────────────────────────────────────────────────────────

class PaperExtraction(BaseModel):
    """
    Complete structured extraction of a single research paper.
    This is the root model produced by Claude for each paper.

    Invariant: paper_id is always the SHA-256 hash of the PDF file.
    """
    paper_id: str = Field(..., description="SHA-256 hash of the PDF (stable identifier)")
    metadata: ExtractedPaperMetadata
    entities: EntitiesContainer = Field(default_factory=EntitiesContainer)
    relationships: List[ExtractedRelationship] = Field(default_factory=list)
    evaluations: List[ExtractedEvaluation] = Field(default_factory=list)

    @field_validator("relationships")
    @classmethod
    def validate_relationship_types(cls, v: List[ExtractedRelationship]) -> List[ExtractedRelationship]:
        """Validate that all extracted relationships match known ontology triples."""
        from rke.ontology.ontology import VALID_RELATIONS
        import logging
        logger = logging.getLogger(__name__)

        validated = []
        for rel in v:
            triple = (rel.source_type, rel.relationship, rel.target_type)
            if triple not in VALID_RELATIONS:
                logger.warning(
                    f"Dropping invalid ontology triple during validation: "
                    f"({rel.source_type.value}) --[{rel.relationship.value}]--> ({rel.target_type.value})"
                )
                # Drop invalid triples — do not silently corrupt the graph
            else:
                validated.append(rel)
        return validated
