from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class UserRegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(default="", max_length=120)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- Incidents ---
INCIDENT_CATEGORIES = [
    "Online financial fraud",
    "Phishing",
    "Identity impersonation",
    "Cyberstalking",
    "Online harassment",
    "Account compromise",
    "Other",
]


class IncidentCreateRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    category: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=5, max_length=10000)
    incident_date: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=5000)


class IncidentUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    category: Optional[str] = Field(default=None, min_length=2, max_length=80)
    description: Optional[str] = Field(default=None, min_length=5, max_length=10000)
    incident_date: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = Field(default=None, max_length=5000)


class IncidentResponse(BaseModel):
    id: str
    user_id: str
    title: str
    category: str
    description: str
    incident_date: Optional[str] = None
    notes: Optional[str] = None
    is_demo: bool
    created_at: datetime
    updated_at: datetime
    evidence_count: int = 0
    processed_count: int = 0
    processing_status: str = "EMPTY"

    model_config = {"from_attributes": True}


# --- Evidence ---
class EvidenceResponse(BaseModel):
    id: str
    incident_id: str
    uploaded_by: str
    original_filename: str
    stored_filename: str
    mime_type: str
    file_format: str
    file_size: int
    sha256_hash: str
    upload_timestamp: datetime
    processing_status: str
    extraction_status: str
    integrity_status: str
    processing_error: Optional[str] = None
    extracted_text: Optional[str] = None
    extraction_metadata: Optional[Dict[str, Any]] = None

    model_config = {"from_attributes": True}


# --- Entities ---
class EntityResponse(BaseModel):
    id: str
    incident_id: str
    evidence_id: str
    entity_type: str
    raw_value: str
    normalized_value: str
    confidence: float
    extraction_method: str
    source_location: Optional[str] = None
    needs_review: bool
    created_at: datetime
    evidence_filename: Optional[str] = None

    model_config = {"from_attributes": True}


# --- Timeline Events ---
class IncidentEventResponse(BaseModel):
    id: str
    incident_id: str
    evidence_id: Optional[str] = None
    evidence_filename: Optional[str] = None
    title: str
    description: str
    event_type: str
    original_timestamp: Optional[str] = None
    normalized_timestamp: Optional[datetime] = None
    timezone_str: Optional[str] = None
    timestamp_precision: str
    timestamp_confidence: float
    timestamp_status: str
    extraction_method: str
    conflict_group_id: Optional[str] = None
    related_entity_ids: List[str] = Field(default_factory=list)
    relationship_statuses: List[str] = Field(default_factory=list)
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Relationships & Graph ---
class RelationshipCreateRequest(BaseModel):
    source_node_type: str = Field(pattern="^(EVIDENCE|ENTITY|EVENT)$")
    source_node_id: str = Field(min_length=1, max_length=128)
    target_node_type: str = Field(pattern="^(EVIDENCE|ENTITY|EVENT)$")
    target_node_id: str = Field(min_length=1, max_length=128)
    relationship_type: str = Field(min_length=2, max_length=64)
    explanation: str = Field(min_length=5, max_length=1000)
    supporting_evidence_ids: List[str] = Field(default_factory=list)


class RelationshipReviewRequest(BaseModel):
    decision: str = Field(pattern="^(APPROVE|REJECT|UNCERTAIN|CONFLICTING|UNDO)$")


class RelationshipResponse(BaseModel):
    id: str
    incident_id: str
    source_node_type: str
    source_node_id: str
    target_node_type: str
    target_node_id: str
    relationship_type: str
    confidence: float
    explanation: str
    supporting_evidence_ids: List[str]
    review_status: str
    previous_review_status: Optional[str] = None
    generation_method: str
    matching_method: Optional[str] = None
    related_entity: Optional[str] = None
    supporting_entities: List[Dict[str, Any]] = Field(default_factory=list)
    created_at: datetime
    reviewed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class GraphNode(BaseModel):
    id: str
    node_type: str
    label: str
    sub_type: str
    data: Dict[str, Any] = Field(default_factory=dict)


class GraphResponse(BaseModel):
    incident_id: str
    nodes: List[GraphNode]
    edges: List[RelationshipResponse]
    stats: Dict[str, int] = Field(default_factory=dict)


# --- Integrity ---
class IntegrityCheckResponse(BaseModel):
    id: str
    evidence_id: str
    evidence_filename: str
    original_hash: str
    current_hash: Optional[str] = None
    status: str
    notes: Optional[str] = None
    checked_at: datetime
    limitation_notice: str = (
        "SHA-256 verifies whether the stored file matches its fingerprint recorded at upload. "
        "It does not prove that a screenshot or document was authentic or unaltered before upload."
    )


class TamperSimulationResponse(BaseModel):
    evidence_id: str
    evidence_filename: str
    original_hash: str
    tampered_copy_hash: str
    status: str
    original_preserved: bool
    original_integrity_status: str
    explanation: str


# --- Evidence Gaps ---
class GapStatusUpdateRequest(BaseModel):
    status: str = Field(
        pattern="^(AVAILABLE|MISSING|CONFLICTED|UNVERIFIED|NOT_APPLICABLE|NEEDS_REVIEW)$"
    )


class EvidenceGapResponse(BaseModel):
    id: str
    incident_id: str
    profile_name: str
    requirement_key: str
    title: str
    description: str
    category: str
    status: str
    recommendation: str
    rationale: Optional[str] = None
    supporting_evidence_ids: List[str]
    updated_at: datetime

    model_config = {"from_attributes": True}


class GapAnalysisSummaryResponse(BaseModel):
    incident_id: str
    profile_name: str
    completeness_score: float
    completeness_formula: str
    counts: Dict[str, int]
    gaps: List[EvidenceGapResponse]


# --- Summary ---
class SummarySectionItem(BaseModel):
    statement: str
    supporting_evidence_ids: List[str] = Field(default_factory=list)
    confidence: Optional[str] = None


class IncidentSummaryResponse(BaseModel):
    incident_id: str
    ai_assisted: bool
    llm_used: bool
    mode_label: str
    generated_at: datetime
    extracted_information: List[SummarySectionItem]
    user_provided_information: List[SummarySectionItem]
    system_generated_interpretation: List[SummarySectionItem]
    unresolved_information: List[SummarySectionItem]
    disclaimer: str


# --- Reports ---
class ReportCreateRequest(BaseModel):
    report_type: str = Field(pattern="^(PDF|JSON)$")


class ReportExportResponse(BaseModel):
    id: str
    incident_id: str
    report_type: str
    filename: str
    sha256_hash: str
    generated_at: datetime

    model_config = {"from_attributes": True}


# --- Audit ---
class AuditLogResponse(BaseModel):
    id: str
    user_id: str
    incident_id: Optional[str] = None
    action: str
    resource_type: str
    resource_id: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime
    previous_record_hash: str
    record_hash: str

    model_config = {"from_attributes": True}


# --- Dashboard ---
class DashboardSummaryResponse(BaseModel):
    total_incidents: int
    total_evidence_files: int
    processed_evidence: int
    suggested_relationships_pending: int
    integrity_warnings: int
    unresolved_evidence_gaps: int
    unresolved_contradictions: int = 0
    high_severity_contradictions: int = 0
    category_distribution: List[Dict[str, Any]]
    processing_status_distribution: List[Dict[str, Any]]
    relationship_status_distribution: List[Dict[str, Any]]
    activity_timeline: List[Dict[str, Any]]
    recent_incidents: List[IncidentResponse]


# --- Contradictions & Inconsistencies ---
class ContradictionResolutionRequest(BaseModel):
    resolution_type: str = Field(pattern="^(RESOLVED|EXPLAINED|FALSE_POSITIVE|REOPENED)$")
    explanation: str = Field(min_length=3, max_length=2000)


class ContradictionResolutionResponse(BaseModel):
    id: str
    contradiction_id: str
    user_id: str
    resolution_type: str
    explanation: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ContradictionResponse(BaseModel):
    id: str
    incident_id: str
    category: str
    severity: str
    confidence: float
    affected_evidence_ids: List[str]
    conflicting_values: List[Dict[str, Any]]
    source_locations: List[str]
    explanation: str
    resolution_status: str
    created_at: datetime
    updated_at: datetime
    resolutions: List[ContradictionResolutionResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ContradictionSummaryResponse(BaseModel):
    incident_id: str
    total: int
    unresolved: int
    resolved: int
    by_severity: Dict[str, int]
    by_category: Dict[str, int]
    contradictions: List[ContradictionResponse]


# --- Investigation Assistant ---
class AssistantChatRequest(BaseModel):
    question: str = Field(min_length=2, max_length=2000)
    use_llm: bool = False


class AssistantSourceReference(BaseModel):
    evidence_id: str
    evidence_code: str
    filename: str
    excerpt: str
    source_location: Optional[str] = None


class AssistantMessageResponse(BaseModel):
    id: str
    conversation_id: str
    role: str
    content: str
    source_references: List[AssistantSourceReference] = Field(default_factory=list)
    tool_calls_used: List[str] = Field(default_factory=list)
    fact_separation: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = {"from_attributes": True}


class AssistantConversationResponse(BaseModel):
    conversation_id: str
    incident_id: str
    messages: List[AssistantMessageResponse]


class IntelligenceAnalyzeResponse(BaseModel):
    incident_id: str
    events_count: int
    relationships_count: int
    contradictions_count: int
    gaps_count: int
    completeness_score: float

