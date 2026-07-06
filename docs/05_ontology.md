# Ontology Reference

This document defines the formal ontology of the Research Knowledge Engine, listing all supported entities, attributes, and relationships.

---

## 1. Entity Catalog

### Paper
Represents an academic paper in the corpus.
- **Attributes**:
  - `id`: UUID (canonical)
  - `title`: String
  - `abstract`: String
  - `year`: Integer
  - `doi`: String (optional)
  - `venue`: String (optional)
  - `url`: String (optional)
- **Constraints**: Title must not be empty. Year must be greater than 1900.

### ResearchProblem
A challenge, research question, or problem domain addressed by a paper.
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `description`: String
  - `domain`: String (e.g., "NLP", "Computer Vision")
- **Constraints**: Name must be unique after normalization.

### Method
A high-level framework, model, or algorithm proposed or used (e.g., "Transformer", "ResNet").
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `description`: String
  - `category`: String (e.g., "Architecture", "Loss Function", "Optimizer")
- **Constraints**: Name must be unique.

### Technique
A fine-grained implementation detail, variant, or building block of a method (e.g., "Multi-Head Attention", "Layer Normalization").
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `description`: String
- **Constraints**: Technique should map back to a parent Method where possible.

### Dataset
A dataset used for training, evaluation, or benchmarking.
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `description`: String
  - `size`: String (optional, e.g., "10M tokens")
  - `modality`: String (e.g., "Text", "Image", "Audio")
- **Constraints**: Name must be unique.

### Metric
A measurement scale used to evaluate methods (e.g., "BLEU", "Accuracy", "F1-Score").
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `description`: String
  - `higher_is_better`: Boolean
- **Constraints**: Name must be unique.

### Evaluation
A specific measurement instance reporting the performance of a method/technique on a dataset using a metric.
- **Attributes**:
  - `id`: UUID
  - `paper_id`: UUID
  - `method_id`: UUID
  - `dataset_id`: UUID
  - `metric_id`: UUID
  - `score`: Float
  - `conditions`: String (optional, e.g., "zero-shot", "fine-tuned")
- **Constraints**: `score` must be a valid float.

### Finding
A general scientific claim, observation, or empirical result made in the paper.
- **Attributes**:
  - `id`: UUID
  - `statement`: String
  - `evidence_quote`: String
- **Constraints**: Must contain a direct quote as evidence.

### Contribution
A key novelty claim made by the authors (e.g., "A new loss function that improves convergence speed").
- **Attributes**:
  - `id`: UUID
  - `statement`: String
  - `contribution_type`: String (e.g., "Theoretical", "Empirical", "Artifact")

### Limitation
A weakness, scope boundary, or drawback of the method identified by the authors.
- **Attributes**:
  - `id`: UUID
  - `statement`: String
  - `severity`: String (e.g., "Minor", "Major", "Critical")

### FutureWork
A concrete suggestion for next steps or future research directions proposed by the authors.
- **Attributes**:
  - `id`: UUID
  - `statement`: String

### ResearchGap
An unresolved research problem or missing piece of knowledge identified in the paper.
- **Attributes**:
  - `id`: UUID
  - `statement`: String

### Task
A formal machine learning task definition (e.g., "Machine Translation", "Image Classification").
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `description`: String

### Author
A researcher who authored a paper.
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `orcid`: String (optional)

### Institution
An organization (university, company, research lab) affiliated with an author.
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `country`: String (optional)

### Venue
A conference, journal, or preprint archive where the paper was published.
- **Attributes**:
  - `id`: UUID
  - `name`: String
  - `venue_type`: String (e.g., "Conference", "Journal", "Preprint")

### Keyword
A descriptive tag or keyphrase.
- **Attributes**:
  - `id`: UUID
  - `name`: String

---

## 2. Relationship Schema

The knowledge graph enforces directions and types on all relationships. The table below lists all valid edges:

| Source Entity Type | Relationship Type | Target Entity Type | Description |
|---|---|---|---|
| `Paper` | `ADDRESSES` | `ResearchProblem` | The paper targets this problem |
| `Paper` | `PROPOSES` | `Method` | The paper introduces this method |
| `Paper` | `PROPOSES` | `Technique` | The paper introduces this technique |
| `Paper` | `PROPOSES` | `Dataset` | The paper introduces this dataset |
| `Paper` | `PROPOSES` | `Metric` | The paper introduces this metric |
| `Method` | `USES` | `Technique` | The method uses this technique as a block |
| `Method` | `BUILDS_ON` | `Method` | The method extends a previous method |
| `Technique` | `BUILDS_ON` | `Technique` | The technique extends a previous technique |
| `Method` | `ADDRESSES` | `ResearchProblem` | The method solves this problem |
| `Method` | `EVALUATED_ON` | `Dataset` | The method was tested on this dataset |
| `Evaluation` | `REPORTS` | `Method` | The evaluation measures this method |
| `Evaluation` | `ON_DATASET` | `Dataset` | The evaluation uses this dataset |
| `Evaluation` | `MEASURED_BY` | `Metric` | The evaluation uses this metric |
| `Paper` | `REPORTS_EVAL` | `Evaluation` | The paper reports this evaluation |
| `Paper` | `CONTAINS_FINDING` | `Finding` | The paper states this finding |
| `Paper` | `CLAIMS_CONTRIBUTION` | `Contribution` | The paper claims this contribution |
| `Paper` | `IDENTIFIES_LIMITATION` | `Limitation` | The paper points out this limitation |
| `Paper` | `IDENTIFIES_GAP` | `ResearchGap` | The paper highlights this gap |
| `Paper` | `SUGGESTS` | `FutureWork` | The paper suggests this future work |
| `Paper` | `AUTHORED_BY` | `Author` | The paper was written by this author |
| `Author` | `AFFILIATED_WITH` | `Institution` | The author works at this institution |
| `Paper` | `PUBLISHED_IN` | `Venue` | The paper was published in this venue |
| `Paper` | `HAS_KEYWORD` | `Keyword` | The paper is tagged with this keyword |
| `Paper` | `CITES` | `Paper` | The paper references another paper |
