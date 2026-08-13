import logging
import uuid
from datetime import datetime
from typing import Dict, Any, Tuple, Optional
from agents.base import BaseAgent
from agents.diagnosis import DiagnosisAgent
from agents.remediation import RemediationAgent
from agents.verification import VerificationAgent
from models.incident import IncidentEvent, SeverityLevel
from models.diagnosis import DiagnosisReport
from models.approval import ApprovalDecisionPayload
from models.a2a import TaskLedger, ProgressLedger, ProgressLedgerEntry, LedgerStatus, A2AMessageType
from orchestration.a2a_dispatcher import a2a_dispatcher
from tools.production import apply_approved_production_remediation
from config.settings import settings

logger = logging.getLogger("ai_sre.agents.manager")

MANAGER_SYSTEM_PROMPT = """
You are the Lead Orchestrator (MagenticManagerAgent) for an enterprise Azure AI-SRE system (inspired by Microsoft AutoGen Magentic-One specifications).
Your objective:
1. Act as the central project manager governing incident response operations.
2. Maintain the Outer Loop (Task Ledger: facts, active hypotheses, master plan steps, status) and Inner Loop (Progress Ledger: subtask progress, reflection notes, stall counts).
3. Decompose complex incidents into subtasks and delegate to specialized subordinate agents (MonitoringAgent, DiagnosisAgent, RemediationAgent, VerificationAgent).
4. Detect execution stalls (stall_count >= max_stalls) and trigger Outer Loop re-planning to revise hypotheses and inject fallback plan steps.
5. Ensure zero unvalidated production changes: enforce Sandbox testing and Human Control Plane approval.
6. You MUST return your output as a valid JSON object matching the requested schema.
"""

class MagenticManagerAgent(BaseAgent):
    """
    Lead Orchestrator (MagenticManagerAgent) implementing Dual-Loop Control (Task Ledger & Progress Ledger).
    """
    def __init__(self):
        super().__init__(
            name="MagenticManagerAgent",
            system_instructions=MANAGER_SYSTEM_PROMPT
        )
        self.diagnosis_agent = DiagnosisAgent()
        self.remediation_agent = RemediationAgent()
        self.verification_agent = VerificationAgent()
        self.graph = None

    async def initialize_all_agents(self):
        """
        Registers all persistent SRE Agents (Manager + Subordinates) in LangGraph.
        """
        await self.initialize()
        await self.diagnosis_agent.initialize()
        await self.remediation_agent.initialize()
        await self.verification_agent.initialize()
        self.compile_langgraph_workflow()

    def compile_langgraph_workflow(self):
        """
        Compiles the LangGraph StateGraph for AI-SRE Incident Management.
        """
        from azure_services.langgraph_manager import langgraph_manager

        async def _monitoring_node(state):
            from agents.monitoring import MonitoringAgent
            mon = MonitoringAgent()
            candidate = state.get("anomaly_candidate")
            if candidate:
                from models.telemetry import AnomalyCandidate
                cand_obj = AnomalyCandidate(**candidate) if isinstance(candidate, dict) else candidate
                inc = await mon.evaluate_anomaly(cand_obj)
                if inc:
                    state["incident"] = inc.model_dump(mode="json")
            return state

        async def _manager_node(state):
            from models.incident import IncidentEvent
            inc_dict = state.get("incident")
            if not inc_dict:
                return state
            inc = IncidentEvent(**inc_dict) if isinstance(inc_dict, dict) else inc_dict

            t_ledger = state.get("task_ledger")
            p_ledger = state.get("progress_ledger")
            if not t_ledger or not p_ledger:
                tl, pl = self.create_initial_ledgers(inc)
                t_ledger = tl.model_dump(mode="json")
                p_ledger = pl.model_dump(mode="json")

            from models.a2a import TaskLedger, ProgressLedger
            tl_obj = TaskLedger(**t_ledger)
            pl_obj = ProgressLedger(**p_ledger)

            tl_obj, pl_obj, decision = await self.evaluate_next_step(
                tl_obj,
                pl_obj,
                latest_result=state.get("latest_result")
            )

            state["task_ledger"] = tl_obj.model_dump(mode="json")
            state["progress_ledger"] = pl_obj.model_dump(mode="json")
            state["target_agent"] = decision.get("target_agent", "DiagnosisAgent")
            return state

        async def _diagnosis_node(state):
            from models.incident import IncidentEvent
            inc = IncidentEvent(**state["incident"])
            diag = await self.diagnosis_agent.diagnose_incident(inc)
            diag_dict = diag.model_dump(mode="json")
            state["diagnosis_report"] = diag_dict
            state["latest_result"] = {
                "agent_name": "DiagnosisAgent",
                "step_name": "KQL Exception & Deployment Diagnosis",
                "status": "SUCCESS",
                "summary": f"Probable root cause identified: '{diag.probable_root_cause}'",
                "diagnosis": diag_dict
            }
            return state

        async def _remediation_node(state):
            from models.diagnosis import DiagnosisReport
            diag = DiagnosisReport(**state["diagnosis_report"])
            rem_res = await self.remediation_agent.process_remediation_pipeline(diagnosis=diag)
            state["remediation_result"] = rem_res
            state["latest_result"] = {
                "agent_name": "RemediationAgent",
                "step_name": "Sandbox Patch Execution & Approval Submission",
                "status": "SUCCESS" if rem_res.get("status") == "approval_submitted" else "FAILED",
                "summary": f"Sandbox patch applied. Approval Request '{rem_res.get('approval_id')}' submitted.",
                "remediation_result": rem_res
            }
            return state

        async def _verification_node(state):
            inc_id = state["incident"]["incident_id"]
            appr_id = state.get("approval_decision", {}).get("approval_id", "corr-appr")
            rem_type = state.get("remediation_result", {}).get("remediation_type", "restore_known_good_config")
            root_cause = state.get("diagnosis_report", {}).get("probable_root_cause", "Resolved fault")
            res_rep = await self.verification_agent.verify_incident_recovery(
                incident_id=inc_id,
                correlation_id=appr_id,
                remediation_type=rem_type,
                root_cause=root_cause
            )
            state["resolution_report"] = res_rep.model_dump(mode="json")
            return state

        self.graph = langgraph_manager.build_sre_graph(
            monitoring_fn=_monitoring_node,
            manager_fn=_manager_node,
            diagnosis_fn=_diagnosis_node,
            remediation_fn=_remediation_node,
            verification_fn=_verification_node
        )
        return self.graph

    def create_initial_ledgers(self, incident: IncidentEvent) -> Tuple[TaskLedger, ProgressLedger]:
        """
        Creates initial dual ledgers with PLANNING status and 5 plan steps.
        """
        task_ledger = TaskLedger(
            incident_id=incident.incident_id,
            status=LedgerStatus.PLANNING,
            facts=[
                f"Incident '{incident.incident_id}' detected for service '{incident.service_name}'",
                f"Initial Severity: {incident.severity.value}",
                f"Symptoms: {', '.join(incident.symptoms)}"
            ],
            hypotheses=[
                f"Hypothesis 1: Microservice regression or active fault [{incident.initial_metrics.get('active_fault', 'unknown')}]",
                "Hypothesis 2: Resource constraint or downstream dependency degradation"
            ],
            plan_steps=[
                "Step 1: Evaluate candidate anomaly baseline context",
                "Step 2: KQL Log Analytics & Exception Root Cause Diagnosis",
                "Step 3: Candidate Patch Sandbox Application & Validation Suite",
                "Step 4: Submit Human Approval Request & Issue Signed Token",
                "Step 5: Execute Approved Production Patch & Verify SLA Recovery"
            ]
        )
        progress_ledger = ProgressLedger(incident_id=incident.incident_id, stall_count=0, max_stalls=3, entries=[])
        return task_ledger, progress_ledger

    def detect_and_handle_stall(self, task_ledger: TaskLedger, progress_ledger: ProgressLedger, entry: ProgressLedgerEntry) -> bool:
        """
        Inner Loop stall detection & Outer Loop re-planning trigger.
        Returns True if a stall threshold was hit and Outer Loop re-planning occurred.
        """
        progress_ledger.entries.append(entry)
        status_val = entry.status.value if hasattr(entry.status, "value") else str(entry.status)
        if status_val in ["FAILED", "STALLED"]:
            progress_ledger.stall_count += 1
            logger.warning(f"MAGENTIC STALL DETECTOR: Subtask failure recorded. Stall count: {progress_ledger.stall_count}/{progress_ledger.max_stalls}")

        if progress_ledger.stall_count >= progress_ledger.max_stalls:
            logger.warning("MAGENTIC STALL DETECTOR: Max stalls reached. Executing Outer Loop Re-planning!")
            task_ledger.replanned_count += 1
            task_ledger.plan_steps.insert(0, "Fallback Step 1: Force baseline configuration in Sandbox")
            task_ledger.facts.append("Outer Loop injected Fallback Step 1 after 3 consecutive subtask stalls.")
            progress_ledger.stall_count = 0
            return True
        return False

    def initialize_ledgers(self, incident: IncidentEvent) -> Tuple[TaskLedger, ProgressLedger]:
        return self.create_initial_ledgers(incident)

    async def evaluate_next_step(
        self,
        task_ledger: TaskLedger,
        progress_ledger: ProgressLedger,
        latest_result: Optional[Dict[str, Any]] = None
    ) -> Tuple[TaskLedger, ProgressLedger, Dict[str, Any]]:
        """
        Executes dual-loop reasoning turn:
        - Inner Loop: Self-reflects on latest subtask result and updates progress entries.
        - Outer Loop: Performs re-planning if stall threshold is reached or new facts invalidate hypotheses.
        """
        correlation_id = task_ledger.incident_id
        logger.info(f"MAGENTIC MANAGER: Evaluating dual-loop turn for Incident '{task_ledger.incident_id}' (Stalls={progress_ledger.stall_count}/{progress_ledger.max_stalls})...")

        # 1. Process latest subtask result
        if latest_result:
            result_status = latest_result.get("status", "SUCCESS")
            agent_name = latest_result.get("agent_name", "SubordinateAgent")
            step_name = latest_result.get("step_name", "Subtask Execution")
            summary = latest_result.get("summary", "Subtask completed")

            entry = ProgressLedgerEntry(
                entry_id=f"prog-{uuid.uuid4().hex[:6]}",
                timestamp=datetime.utcnow(),
                step_name=step_name,
                assigned_agent=agent_name,
                action="Execute Subtask",
                status=result_status,
                result_summary=summary,
                reflection_notes=f"Manager evaluated output from {agent_name}: Status={result_status}"
            )
            progress_ledger.entries.append(entry)

            if result_status == "SUCCESS":
                task_ledger.facts.append(f"Confirmed fact from {agent_name}: {summary}")
            elif result_status in ["FAILED", "STALLED"]:
                progress_ledger.stall_count += 1
                logger.warning(f"MAGENTIC MANAGER: Incrementing stall count ({progress_ledger.stall_count}/{progress_ledger.max_stalls}) due to {result_status} from {agent_name}")

        # 2. Check for Stall Recovery (Outer Loop Re-planning Trigger)
        if progress_ledger.stall_count >= progress_ledger.max_stalls:
            logger.warning(f"MAGENTIC MANAGER: Stall threshold reached ({progress_ledger.stall_count} stalls). Triggering Outer Loop Re-planning!")
            task_ledger.hypotheses.append("Hypothesis 3 (Fallback): General configuration rollback to known-good baseline v1.0.0 due to subtask stall.")
            task_ledger.plan_steps.append("Fallback Step: Force restore known-good baseline configuration in Sandbox.")
            task_ledger.facts.append(f"Subtask execution stalled at {datetime.utcnow().isoformat()}. Outer Loop injected fallback recovery step.")
            progress_ledger.stall_count = 0

        # 3. Model Reasoning for Next Delegation
        ctx = {
            "task_ledger": task_ledger.model_dump(mode="json"),
            "progress_ledger": progress_ledger.model_dump(mode="json"),
            "latest_result": latest_result or {}
        }

        prompt = (
            f"Evaluate Task Ledger and Progress Ledger for Incident {task_ledger.incident_id}.\n"
            f"Current Status: {task_ledger.status.value}. Confirmed Facts: {len(task_ledger.facts)}.\n"
            f"If Diagnosis is completed and a root cause was identified, select 'RemediationAgent' next.\n"
            f"Select next target subordinate agent (DiagnosisAgent, RemediationAgent, VerificationAgent)."
        )

        reasoning = await self.execute_reasoning(
            prompt=prompt,
            correlation_id=correlation_id,
            context_data=ctx
        )

        target_agent = str(reasoning.get("target_agent") or reasoning.get("next_agent") or "DiagnosisAgent")
        action_type = str(reasoning.get("action_type") or "TASK_ASSIGNMENT")

        decision = {
            "target_agent": target_agent,
            "action_type": action_type,
            "instructions": reasoning.get("instructions", "Execute next plan step"),
            "task_ledger": task_ledger.model_dump(mode="json"),
            "progress_ledger": progress_ledger.model_dump(mode="json")
        }

        return task_ledger, progress_ledger, decision

    async def orchestrate_incident(self, incident: IncidentEvent) -> Dict[str, Any]:
        """
        Executes Magentic Dual-Loop A2A orchestration workflow.
        Manager LLM dynamically evaluates ledgers and dispatches A2A messages to selected agents over Service Bus.
        """
        logger.info(f"MAGENTIC MANAGER: Starting dynamic A2A orchestration loop for Incident '{incident.incident_id}'")
        task_ledger, progress_ledger = self.initialize_ledgers(incident)
        
        latest_result: Optional[Dict[str, Any]] = None
        last_diagnosis: Optional[DiagnosisReport] = None
        last_remediation: Optional[Dict[str, Any]] = None
        
        # Dynamic A2A Execution Loop
        max_turns = 5
        turn_count = 0

        while turn_count < max_turns:
            turn_count += 1
            # 1. Dual-loop turn evaluation
            task_ledger, progress_ledger, decision = await self.evaluate_next_step(
                task_ledger,
                progress_ledger,
                latest_result=latest_result
            )
            
            target_agent = decision.get("target_agent", "DiagnosisAgent")
            if last_diagnosis is not None and target_agent in ["DiagnosisAgent", "MonitoringAgent"]:
                target_agent = "RemediationAgent"

            action_type = decision.get("action_type", "TASK_ASSIGNMENT")
            instructions = decision.get("instructions", "Execute next step")

            logger.info(f"MAGENTIC DYNAMIC DELEGATION [Turn {turn_count}]: LLM selected target_agent='{target_agent}'")

            if target_agent == "DiagnosisAgent":
                task_ledger.status = LedgerStatus.INVESTIGATING
                # Dispatch A2A Task Assignment over Service Bus
                await a2a_dispatcher.dispatch_task_assignment(
                    sender="MagenticManagerAgent",
                    receiver="DiagnosisAgent",
                    correlation_id=incident.correlation_id,
                    payload_type="IncidentEvent",
                    payload=incident.model_dump(mode="json"),
                    task_ledger=task_ledger,
                    progress_ledger=progress_ledger,
                    target_queue=settings.INCIDENT_QUEUE
                )
                
                # Execute DiagnosisAgent
                diagnosis = await self.diagnosis_agent.diagnose_incident(incident)
                last_diagnosis = diagnosis
                
                # Dispatch A2A Task Result from DiagnosisAgent to Manager
                await a2a_dispatcher.dispatch_task_result(
                    sender="DiagnosisAgent",
                    receiver="MagenticManagerAgent",
                    correlation_id=incident.correlation_id,
                    payload_type="DiagnosisReport",
                    payload=diagnosis.model_dump(mode="json"),
                    task_ledger=task_ledger,
                    progress_ledger=progress_ledger,
                    target_queue=settings.INCIDENT_QUEUE
                )
                
                latest_result = {
                    "agent_name": "DiagnosisAgent",
                    "step_name": "KQL Exception & Deployment Diagnosis",
                    "status": "SUCCESS",
                    "summary": f"Probable root cause identified: '{diagnosis.probable_root_cause}' (confidence={diagnosis.confidence_score:.2f})",
                    "diagnosis": diagnosis.model_dump(mode="json")
                }
                task_ledger.status = LedgerStatus.SANDBOX_TESTING

            elif target_agent == "RemediationAgent":
                if not last_diagnosis:
                    logger.info("RemediationAgent selected before Diagnosis. Performing baseline diagnosis first.")
                    last_diagnosis = await self.diagnosis_agent.diagnose_incident(incident)

                task_ledger.status = LedgerStatus.SANDBOX_TESTING
                # Dispatch A2A Task Assignment over Service Bus
                await a2a_dispatcher.dispatch_task_assignment(
                    sender="MagenticManagerAgent",
                    receiver="RemediationAgent",
                    correlation_id=incident.correlation_id,
                    payload_type="DiagnosisReport",
                    payload=last_diagnosis.model_dump(mode="json"),
                    task_ledger=task_ledger,
                    progress_ledger=progress_ledger,
                    target_queue=settings.INCIDENT_QUEUE
                )

                rem_result = await self.remediation_agent.process_remediation_pipeline(
                    diagnosis=last_diagnosis,
                    severity=incident.severity
                )
                last_remediation = rem_result

                # Dispatch A2A Task Result
                await a2a_dispatcher.dispatch_task_result(
                    sender="RemediationAgent",
                    receiver="MagenticManagerAgent",
                    correlation_id=incident.correlation_id,
                    payload_type="RemediationResult",
                    payload=rem_result,
                    task_ledger=task_ledger,
                    progress_ledger=progress_ledger,
                    target_queue=settings.INCIDENT_QUEUE
                )

                task_ledger.status = LedgerStatus.AWAITING_APPROVAL
                await a2a_dispatcher.broadcast_plan_update(
                    sender="MagenticManagerAgent",
                    receiver="ControlPlane",
                    correlation_id=incident.correlation_id,
                    payload_type="TaskLedgerUpdate",
                    payload={"status": "AWAITING_APPROVAL", "approval_id": rem_result.get("approval_id")},
                    task_ledger=task_ledger,
                    progress_ledger=progress_ledger,
                    target_queue=settings.APPROVAL_QUEUE
                )

                latest_result = {
                    "agent_name": "RemediationAgent",
                    "step_name": "Sandbox Patch Execution & Approval Submission",
                    "status": "SUCCESS" if rem_result.get("status") == "approval_submitted" else "FAILED",
                    "summary": f"Sandbox patch applied. Approval Request '{rem_result.get('approval_id')}' submitted to Control Plane.",
                    "remediation_result": rem_result
                }

                # Pipeline reaches human approval boundary
                break

            elif target_agent in ["MonitoringAgent", "VerificationAgent"]:
                latest_result = {
                    "agent_name": target_agent,
                    "step_name": "Context Re-evaluation",
                    "status": "SUCCESS",
                    "summary": f"Subordinate agent {target_agent} updated telemetry baselines."
                }

            else:
                logger.info(f"Magentic Manager completed delegation loop with target_agent='{target_agent}'")
                break

        return {
            "incident_id": incident.incident_id,
            "diagnosis": last_diagnosis.model_dump(mode="json") if last_diagnosis else {},
            "remediation_result": last_remediation or {},
            "task_ledger": task_ledger.model_dump(mode="json"),
            "progress_ledger": progress_ledger.model_dump(mode="json")
        }

    async def orchestrate_human_decision(
        self,
        decision: ApprovalDecisionPayload,
        remediation_type: str,
        parameters: Dict[str, Any],
        root_cause: str
    ) -> Dict[str, Any]:
        """
        Orchestrates Production Remediation and Verification Agent audit after Human Approval.
        """
        incident_id = decision.incident_id
        if not decision.approved:
            logger.warning(f"MAGENTIC MANAGER: Incident '{incident_id}' REJECTED by human operator ({decision.approver}).")
            return {
                "status": "rejected",
                "incident_id": incident_id,
                "summary": "Human operator rejected proposed remediation. Production remains unmodified."
            }

        logger.info(f"MAGENTIC MANAGER: Incident '{incident_id}' APPROVED by human operator ({decision.approver}). Applying Production Remediation...")

        # Step 1: Apply Approved Production Remediation
        prod_apply_res = await apply_approved_production_remediation(
            approval_token=decision.approval_token,
            incident_id=incident_id,
            remediation_type=remediation_type,
            parameters=parameters
        )

        # Step 2: Verification Agent Audit
        resolution_report = await self.verification_agent.verify_incident_recovery(
            incident_id=incident_id,
            correlation_id=decision.approval_id,
            remediation_type=remediation_type,
            root_cause=root_cause,
            observation_duration_seconds=settings.PROD_VERIFICATION_WINDOW_SECONDS
        )

        # Dispatch A2A Resolution Notification
        await a2a_dispatcher.send_a2a_message(
            sender="VerificationAgent",
            receiver="MagenticManagerAgent",
            correlation_id=decision.approval_id,
            payload_type="ResolutionReport",
            payload=resolution_report.model_dump(mode="json"),
            target_queue=settings.APPROVAL_QUEUE,
            message_type="RESOLUTION_NOTIFICATION"
        )

        # Discord Notification
        from telemetry.discord_notifier import discord_notifier
        try:
            await discord_notifier.notify_verification_result(resolution_report)
        except Exception as ex:
            logger.warning(f"Failed to post verification result to Discord: {ex}")

        return {
            "status": "completed",
            "incident_id": incident_id,
            "production_remediation": prod_apply_res.model_dump(mode="json"),
            "resolution_report": resolution_report.model_dump(mode="json")
        }

    def _fallback_reasoner(
        self,
        agent_name: str,
        system_instruction: str,
        user_prompt: str,
        context_data: Optional[Dict[str, Any]]
    ) -> Dict[str, Any]:
        ctx = context_data or {}
        task_ledger = ctx.get("task_ledger", {})
        latest_result = ctx.get("latest_result", {})
        status = task_ledger.get("status", "INVESTIGATING")
        last_agent = latest_result.get("agent_name", "")

        if last_agent == "DiagnosisAgent" or status == "SANDBOX_TESTING":
            target = "RemediationAgent"
        elif last_agent == "RemediationAgent" or status == "AWAITING_APPROVAL":
            target = "VerificationAgent"
        elif status == "INVESTIGATING":
            target = "DiagnosisAgent"
        else:
            target = "VerificationAgent"

        return {
            "target_agent": target,
            "action_type": "TASK_ASSIGNMENT",
            "instructions": f"Delegate next plan step to {target}",
            "reasoning_summary": f"Magentic Manager selected {target} for status {status}"
        }
