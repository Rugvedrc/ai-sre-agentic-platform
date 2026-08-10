import os
import json
import sqlite3
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from config.settings import settings
from models.incident import IncidentEvent, IncidentStatus
from models.approval import ApprovalRequestPayload, ApprovalDecisionPayload

logger = logging.getLogger("ai_sre.azure_services.storage")

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
DB_PATH = os.path.join(DATA_DIR, "sre_state.db")

class PersistentStateStore:
    """
    Production persistent state store for Incidents, Approval Tokens, A2A Correlation trails, and Audit logs.
    Uses Azure Table Storage when credentials exist, with a local persistent SQLite engine for offline operations.
    """
    def __init__(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        self._init_sqlite()

    def _init_sqlite(self):
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS incidents (
                    incident_id TEXT PRIMARY KEY,
                    correlation_id TEXT,
                    severity TEXT,
                    status TEXT,
                    data TEXT,
                    created_at TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS approval_requests (
                    approval_id TEXT PRIMARY KEY,
                    incident_id TEXT,
                    status TEXT,
                    data TEXT,
                    created_at TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS approval_decisions (
                    approval_id TEXT PRIMARY KEY,
                    incident_id TEXT,
                    approved INTEGER,
                    token TEXT,
                    data TEXT,
                    decided_at TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS consumed_tokens (
                    token TEXT PRIMARY KEY,
                    consumed_at TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id TEXT PRIMARY KEY,
                    event_name TEXT,
                    correlation_id TEXT,
                    data TEXT,
                    timestamp TEXT
                )
            """)
            conn.commit()

    def save_incident(self, incident: IncidentEvent):
        logger.info(f"PERSISTENT STORE: Saving Incident '{incident.incident_id}' (status={incident.status.value})")
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO incidents (incident_id, correlation_id, severity, status, data, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    incident.incident_id,
                    incident.correlation_id,
                    incident.severity.value,
                    incident.status.value,
                    json.dumps(incident.model_dump(mode="json")),
                    incident.created_at.isoformat()
                )
            )
            conn.commit()

    def get_incident(self, incident_id: str) -> Optional[IncidentEvent]:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM incidents WHERE incident_id = ?", (incident_id,))
            row = cursor.fetchone()
            if row:
                data = json.loads(row[0])
                return IncidentEvent(**data)
        return None

    def save_approval_request(self, request: ApprovalRequestPayload):
        logger.info(f"PERSISTENT STORE: Registering Approval Request '{request.approval_id}'")
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO approval_requests (approval_id, incident_id, status, data, created_at) VALUES (?, ?, ?, ?, ?)",
                (
                    request.approval_id,
                    request.incident_id,
                    request.status.value,
                    json.dumps(request.model_dump(mode="json")),
                    request.submitted_at.isoformat()
                )
            )
            conn.commit()

    def get_approval_request(self, approval_id: str) -> Optional[ApprovalRequestPayload]:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT data FROM approval_requests WHERE approval_id = ?", (approval_id,))
            row = cursor.fetchone()
            if row:
                data = json.loads(row[0])
                return ApprovalRequestPayload(**data)
        return None

    def save_approval_decision(self, decision: ApprovalDecisionPayload):
        logger.info(f"PERSISTENT STORE: Recording Decision for '{decision.approval_id}' (approved={decision.approved})")
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT OR REPLACE INTO approval_decisions (approval_id, incident_id, approved, token, data, decided_at) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    decision.approval_id,
                    decision.incident_id,
                    1 if decision.approved else 0,
                    decision.approval_token or "",
                    json.dumps(decision.model_dump(mode="json")),
                    decision.decided_at.isoformat()
                )
            )
            conn.commit()

    def is_token_consumed(self, token: str) -> bool:
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM consumed_tokens WHERE token = ?", (token,))
            return cursor.fetchone() is not None

    def mark_token_consumed(self, token: str):
        logger.info(f"PERSISTENT STORE: Consuming single-use token '{token[:12]}...'")
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT OR REPLACE INTO consumed_tokens (token, consumed_at) VALUES (?, ?)", (token, datetime.utcnow().isoformat()))
            conn.commit()

    def log_audit_event(self, event_name: str, correlation_id: str, payload: Dict[str, Any]):
        event_id = f"evt-{datetime.utcnow().timestamp()}"
        with sqlite3.connect(DB_PATH) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO audit_events (event_id, event_name, correlation_id, data, timestamp) VALUES (?, ?, ?, ?, ?)",
                (event_id, event_name, correlation_id, json.dumps(payload), datetime.utcnow().isoformat())
            )
            conn.commit()

persistent_state_store = PersistentStateStore()
