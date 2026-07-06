// TypeScript interfaces mirroring the backend API response shapes.
// Keep in sync with rke/api/main.py and rke/reasoning/engine.py

export type EntityType =
  | 'Agent' | 'Method' | 'Benchmark' | 'Tool' | 'Memory'
  | 'Environment' | 'PlanningStrategy' | 'Dataset' | 'Metric'
  | 'Paper' | 'Technique' | 'ResearchProblem' | 'ResearchArea'
  | 'Finding' | 'Contribution' | 'Limitation' | 'ResearchGap'
  | 'FutureWork' | 'Evaluation' | 'Author' | 'Venue' | 'Keyword';

export type RelationshipType =
  | 'PROPOSES' | 'ADDRESSES' | 'IMPLEMENTS' | 'USES_TOOL' | 'HAS_MEMORY'
  | 'OPERATES_IN' | 'USES' | 'BUILDS_ON' | 'OUTPERFORMS' | 'EVALUATED_ON'
  | 'ACHIEVES' | 'MEASURED_BY' | 'CONTAINS_FINDING' | 'CLAIMS_CONTRIBUTION'
  | 'IDENTIFIES_LIMITATION' | 'IDENTIFIES_GAP' | 'SUGGESTS' | 'CITES'
  | 'BELONGS_TO' | 'REPORTS' | 'PART_OF' | 'AUTHORED_BY' | 'PUBLISHED_IN';

export interface GraphNode {
  id: string;
  label: string;
  type: EntityType;
  description?: string;
  aliases?: string[];
  references?: string[];
  // Paper fields
  title?: string;
  authors?: string[];
  year?: number;
  venue?: string;
  arxiv_id?: string;
  abstract?: string;
  // Agent fields
  backbone_llm?: string;
  capabilities?: string[];
  // Benchmark fields
  tasks?: string[];
  // Generic
  [key: string]: unknown;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  relationship: RelationshipType;
  label: string;
  confidence: number;
  evidence?: string;
  reason?: string;
  paper_id?: string;
}

export interface CytoscapeNode {
  data: GraphNode;
}

export interface CytoscapeEdge {
  data: GraphEdge;
}

export interface GraphData {
  nodes: CytoscapeNode[];
  edges: CytoscapeEdge[];
}

export interface StatsData {
  node_count: number;
  edge_count: number;
  entity_type_distribution: Record<string, number>;
  relationship_type_distribution: Record<string, number>;
  papers_indexed: number;
  graph_density: number;
}

export interface PaperSummary {
  id: string;
  title: string;
  authors: string[];
  year?: number;
  venue?: string;
  arxiv_id?: string;
  abstract?: string;
  source_count: number;
}

export interface EntitySummary {
  id: string;
  name: string;
  type: EntityType;
  description?: string;
  aliases?: string[];
  source_count: number;
}

export interface EntityDetail extends EntitySummary {
  references: string[];
  properties: Record<string, unknown>;
  outgoing: NeighborEntry[];
  incoming: NeighborEntry[];
}

export interface NeighborEntry {
  id: string;
  name: string;
  type: EntityType;
  relationship: RelationshipType;
  direction?: 'incoming' | 'outgoing';
  confidence?: number;
  evidence?: string;
}

// Reasoning types
export interface ReasoningStep {
  node_id: string;
  node_name: string;
  node_type: EntityType;
  relationship: string;
  confidence: number;
  evidence: string;
}

export interface RelatedPaper {
  id: string;
  title: string;
  arxiv_id?: string;
  year?: number;
  venue?: string;
  relevance: string;
}

export interface ReasoningResult {
  query: string;
  answer: string;
  confidence: number;
  intent: string;
  reasoning_path: ReasoningStep[];
  traversed_node_ids: string[];
  traversed_edge_ids: string[];
  related_papers: RelatedPaper[];
  research_gaps: string[];
  suggested_reading: string[];
  concepts: string[];
  evidence_chains: string[];
  no_results: boolean;
}

export interface OntologyData {
  entity_types: string[];
  relationship_types: string[];
  valid_relations: Array<{
    source: string;
    relationship: string;
    target: string;
  }>;
}

export interface SearchResult {
  id: string;
  name: string;
  type: EntityType;
  description?: string;
  score: number;
}

export interface HealthData {
  status: string;
  graph_loaded: boolean;
  embedder_loaded: boolean;
  vector_index_loaded: boolean;
  node_count: number;
  edge_count: number;
}

export interface InitialNeighborsResponse {
  nodes: CytoscapeNode[];
  edges: CytoscapeEdge[];
  counts: Record<string, number>;
}

export interface PaginatedNeighborsResponse {
  nodes: CytoscapeNode[];
  edges: CytoscapeEdge[];
  total: number;
  has_more: boolean;
}
