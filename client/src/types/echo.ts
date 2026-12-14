export interface User {
  id: string;
  email: string;
  full_name: string;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Incident {
  id: string;
  user_id: string;
  title: string;
  category: string;
  description: string;
  incident_date: string | null;
  notes: string | null;
  is_demo: boolean;
  created_at: string;
  updated_at: string;
  evidence_count: number;
  processed_count: number;
  processing_status: string;
}

export interface EvidenceFile {
  id: string;
  incident_id: string;
  uploaded_by: string;
  original_filename: string;
  stored_filename: string;
  mime_type: string;
  file_format: string;
  file_size: number;
  sha256_hash: string;
  upload_timestamp: string;
  processing_status: string;
  extraction_status: string;
  integrity_status: string;
  processing_error: string | null;
  extracted_text: string | null;
  extraction_metadata: Record<string, unknown> | null;
}

export interface ExtractedEntity {
  id: string;
  incident_id: string;
  evidence_id: string;
  entity_type: string;
  raw_value: string;
  normalized_value: string;
  confidence: number;
  extraction_method: string;
  source_location: string | null;
  needs_review: boolean;
  created_at: string;
  evidence_filename?: string;
}

export interface IncidentEvent {
  id: string;
  incident_id: string;
  evidence_id: string | null;
  evidence_filename: string | null;
  title: string;
  description: string;
  event_type: string;
  original_timestamp: string | null;
  normalized_timestamp: string | null;
  timezone_str: string | null;
  timestamp_precision: 'EXACT' | 'APPROXIMATE' | 'DATE_ONLY' | 'MISSING' | 'CONFLICTING';
  timestamp_confidence: number;
  timestamp_status: 'VALID' | 'MISSING' | 'CONFLICTING';
  extraction_method: string;
  conflict_group_id: string | null;
  related_entity_ids: string[];
  relationship_statuses: string[];
  created_at: string;
}

export interface GraphNode {
  id: string;
  node_type: 'EVIDENCE' | 'ENTITY' | 'EVENT';
  label: string;
  sub_type: string;
  data: Record<string, unknown>;
}

export interface EvidenceRelationship {
  id: string;
  incident_id: string;
  source_node_type: 'EVIDENCE' | 'ENTITY' | 'EVENT';
  source_node_id: string;
  target_node_type: 'EVIDENCE' | 'ENTITY' | 'EVENT';
  target_node_id: string;
  relationship_type: string;
  confidence: number;
  explanation: string;
  supporting_evidence_ids: string[];
  review_status: 'VERIFIED' | 'USER_LINKED' | 'AI_SUGGESTED' | 'UNCERTAIN' | 'REJECTED' | 'CONFLICTING';
  previous_review_status?: string | null;
  generation_method: string;
  matching_method?: string | null;
  related_entity?: string | null;
  supporting_entities?: Record<string, unknown>[];
  created_at: string;
  reviewed_at: string | null;
}

export interface GraphData {
  incident_id: string;
  nodes: GraphNode[];
  edges: EvidenceRelationship[];
  stats: Record<string, number>;
}

export interface IntegrityCheck {
  id: string;
  evidence_id: string;
  evidence_filename: string;
  original_hash: string;
  current_hash: string | null;
  status: 'MATCH' | 'MISMATCH' | 'UNAVAILABLE';
  notes: string | null;
  checked_at: string;
  limitation_notice: string;
}

export interface TamperSimulation {
  evidence_id: string;
  evidence_filename: string;
  original_hash: string;
  tampered_copy_hash: string;
  status: string;
  original_preserved: boolean;
  original_integrity_status: string;
  explanation: string;
}

export type GapStatus =
  | 'AVAILABLE'
  | 'MISSING'
  | 'CONFLICTED'
  | 'UNVERIFIED'
  | 'NOT_APPLICABLE'
  | 'NEEDS_REVIEW';

export interface EvidenceGap {
  id: string;
  incident_id: string;
  profile_name: string;
  requirement_key: string;
  title: string;
  description: string;
  category: string;
  status: GapStatus;
  recommendation: string;
  rationale: string | null;
  supporting_evidence_ids: string[];
  updated_at: string;
}

export interface GapAnalysisSummary {
  incident_id: string;
  profile_name: string;
  completeness_score: number;
  completeness_formula: string;
  counts: Record<string, number>;
  gaps: EvidenceGap[];
}

export interface SummarySectionItem {
  statement: string;
  supporting_evidence_ids: string[];
  confidence?: string;
}

export interface IncidentSummary {
  incident_id: string;
  ai_assisted: boolean;
  llm_used: boolean;
  mode_label: string;
  generated_at: string;
  extracted_information: SummarySectionItem[];
  user_provided_information: SummarySectionItem[];
  system_generated_interpretation: SummarySectionItem[];
  unresolved_information: SummarySectionItem[];
  disclaimer: string;
}

export interface ReportExport {
  id: string;
  incident_id: string;
  report_type: 'PDF' | 'JSON';
  filename: string;
  sha256_hash: string;
  generated_at: string;
}

export interface AuditLog {
  id: string;
  user_id: string;
  incident_id: string | null;
  action: string;
  resource_type: string;
  resource_id: string;
  details: Record<string, unknown> | null;
  timestamp: string;
  previous_record_hash: string;
  record_hash: string;
}

export interface DashboardSummary {
  total_incidents: number;
  total_evidence_files: number;
  processed_evidence: number;
  suggested_relationships_pending: number;
  integrity_warnings: number;
  unresolved_evidence_gaps: number;
  unresolved_contradictions?: number;
  high_severity_contradictions?: number;
  category_distribution: { name: string; value: number }[];
  processing_status_distribution: { name: string; value: number }[];
  relationship_status_distribution: { name: string; value: number }[];
  activity_timeline: { date: string; incidents: number; evidence: number }[];
  recent_incidents: Incident[];
}

export interface ContradictionResolution {
  id: string;
  contradiction_id: string;
  user_id: string;
  resolution_type: string;
  explanation: string;
  created_at: string;
}

export interface Contradiction {
  id: string;
  incident_id: string;
  category: string;
  severity: 'HIGH' | 'MEDIUM' | 'LOW';
  confidence: number;
  affected_evidence_ids: string[];
  conflicting_values: {
    evidence_id: string;
    evidence_filename: string;
    field: string;
    raw_value: string | null;
    normalized_value: string;
    source_location?: string;
  }[];
  source_locations: string[];
  explanation: string;
  resolution_status: 'UNRESOLVED' | 'RESOLVED' | 'EXPLAINED' | 'FALSE_POSITIVE';
  created_at: string;
  updated_at: string;
  resolutions: ContradictionResolution[];
}

export interface ContradictionSummary {
  incident_id: string;
  total: number;
  unresolved: number;
  resolved: number;
  by_severity: Record<string, number>;
  by_category: Record<string, number>;
  contradictions: Contradiction[];
}

export interface AssistantSourceReference {
  evidence_id: string;
  evidence_code: string;
  filename: string;
  excerpt: string;
  source_location?: string | null;
}

export interface AssistantMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  source_references: AssistantSourceReference[];
  tool_calls_used: string[];
  fact_separation: {
    extracted_facts?: string[];
    user_statements?: string[];
    system_suggestions?: string[];
    unverified_interpretations?: string[];
  };
  created_at: string;
}

export interface AssistantConversation {
  conversation_id: string;
  incident_id: string;
  messages: AssistantMessage[];
}

export interface IntelligenceAnalyzeResult {
  incident_id: string;
  events_count: number;
  relationships_count: number;
  contradictions_count: number;
  gaps_count: number;
  completeness_score: number;
}
