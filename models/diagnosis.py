from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Dict, Any

class EvidenceItem(BaseModel):
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    source_tool: str
    query_or_action: str
    observation: str
    confidence_impact: float = 0.0

class DiagnosisReport(BaseModel):
    incident_id: str
    correlation_id: str
    diagnosed_at: datetime = Field(default_factory=datetime.utcnow)
    probable_root_cause: str
    confidence_score: float = Field(ge=0.0, le=1.0)
    supporting_evidence: List[str]
    evidence_items: List[EvidenceItem] = []
    kql_queries_used: List[str] = []
    affected_components: List[str] = []
