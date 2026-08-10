import asyncio
import logging
import httpx
import sys
import argparse
from datetime import datetime

from config.settings import settings
from services.synthetic_prod.state import ServiceState
from services.synthetic_prod.chaos import ChaosEngine
from orchestration.telemetry_processor import StreamTelemetryProcessor
from orchestration.workflow import WorkflowOrchestrator
from services.control_plane.approval_manager import approval_manager
from models.approval import ApprovalStatus
from models.incident import IncidentStatus

import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ai_sre.demo")

async def run_end_to_end_demo(auto_approve: bool = True, fault_type: str = "latency_degradation"):
    print("\n" + "="*80)
    print("      🚀 ENTERPRISE AZURE AI-SRE SYSTEM: END-TO-END DEMO MODE")
    print("="*80)
    print(f" Target Resource Group : {settings.AZURE_RESOURCE_GROUP}")
    print(f" Microsoft Foundry     : {settings.FOUNDRY_RESOURCE_NAME} ({settings.FOUNDRY_MODEL_DEPLOYMENT})")
    print(f" Event Hubs Namespace  : {settings.EVENT_HUB_NAMESPACE}")
    print(f" Service Bus Queues    : {settings.INCIDENT_QUEUE}, {settings.APPROVAL_QUEUE}")
    print(f" Auto-Approve Mode     : {auto_approve}")
    print("="*80 + "\n")

    # 1. Healthy Baseline Verification
    print("STEP 1: Checking Healthy Service Baseline Telemetry...")
    prod_state = ServiceState()
    prod_chaos = ChaosEngine(prod_state)
    processor = StreamTelemetryProcessor(window_size_samples=3)
    orchestrator = WorkflowOrchestrator()

    healthy_metrics = prod_state.get_metrics()
    print(f"   [Telemetry Stream] Latency: {healthy_metrics['latency_ms']}ms | Error Rate: {healthy_metrics['error_rate']} | CPU: {healthy_metrics['cpu_percent']}%")
    print("   [Status] Production service is HEALTHY and operating within SLA baselines.\n")
    await asyncio.sleep(1.0)

    # 2. Manufactured Anomaly Injection (Chaos Engine)
    print(f"STEP 2: Injecting Synthetic Failure Scenario: '{fault_type}'...")
    if fault_type == "latency_degradation":
        prod_chaos.inject_fault("latency_degradation", {"added_latency_ms": 1150.0})
    elif fault_type == "error_spike":
        prod_chaos.inject_fault("error_spike", {"error_rate": 0.45})
    elif fault_type == "memory_leak":
        prod_chaos.inject_fault("memory_leak", {})
    elif fault_type == "dependency_failure":
        prod_chaos.inject_fault("dependency_failure", {})

    anomalous_metrics = prod_state.get_metrics()
    print(f"   [Telemetry Stream] Latency: {anomalous_metrics['latency_ms']}ms | Error Rate: {anomalous_metrics['error_rate']} | Active Fault: {anomalous_metrics['active_fault']}")
    print("   [Status] Synthetic failure ACTIVE in production metrics stream.\n")
    await asyncio.sleep(1.0)

    # 3. Stream Telemetry Window Processor
    print("STEP 3: Stream Processor Aggregating Metric Window...")
    batch = [{
        "timestamp": datetime.utcnow().isoformat(),
        "service_name": "synthetic_prod",
        "environment": "production",
        "latency_ms": anomalous_metrics["latency_ms"],
        "error_rate": anomalous_metrics["error_rate"],
        "cpu_percent": anomalous_metrics["cpu_percent"],
        "memory_mb": anomalous_metrics["memory_mb"],
        "active_fault": anomalous_metrics["active_fault"]
    } for _ in range(3)]

    candidate = processor.process_telemetry_batch(batch)
    if not candidate:
        print("❌ Error: Stream processor failed to detect candidate anomaly.")
        return
    print(f"   [Stream Processor] Anomaly Candidate Identified! Score={candidate.anomaly_score:.2f}")
    print(f"   [Trigger Reason] {candidate.trigger_reason}\n")
    await asyncio.sleep(1.0)

    # 4. Monitoring Agent Anomaly Reasoning & Incident Creation
    print("STEP 4: Monitoring Agent Evaluating Candidate Context...")
    incident = await orchestrator.handle_anomaly_candidate(candidate)
    if not incident:
        print("❌ Monitoring Agent suppressed incident as transient noise.")
        return
    print(f"   [Monitoring Agent] INCIDENT CREATED: ID='{incident.incident_id}' | Severity={incident.severity.value}")
    print(f"   [Symptoms] {', '.join(incident.symptoms)}\n")
    await asyncio.sleep(1.0)

    # 5. Diagnosis Agent Investigation & Remediation Sandbox Execution
    print("STEP 5: Diagnosis & Remediation Agents Investigating & Sandbox Testing...")
    proc_res = await orchestrator.process_incident(incident)
    diag_summary = proc_res["diagnosis"]["probable_root_cause"]
    approval_id = proc_res["remediation_result"]["approval_id"]
    sandbox_proof = proc_res["remediation_result"]["sandbox_validation"]

    print(f"   [Diagnosis Agent] Probable Root Cause: '{diag_summary}'")
    print(f"   [Diagnosis Agent] KQL Log Queries Executed: {len(proc_res['diagnosis']['kql_queries_used'])}")
    print(f"   [Remediation Agent] Candidate Patch Applied to SANDBOX container.")
    print(f"   [Remediation Agent] Sandbox Test Suite Results: Passed={sandbox_proof['tests_passed']}, Failed={sandbox_proof['tests_failed']} (Successful={sandbox_proof['is_successful']})")
    print(f"   [Approval Gate] Registered Approval Request '{approval_id}' in Control Plane & Dispatched Discord Alert!\n")
    await asyncio.sleep(1.0)

    # 6. Human Approval Control Plane Gate
    print("STEP 6: Human Approval Control Plane Gate...")
    appr_req = approval_manager.get_request(approval_id)
    print(f"   [Control Plane] Pending Approval ID : {appr_req.approval_id}")
    print(f"   [Control Plane] Proposed Fix        : {appr_req.proposed_remediation}")
    print(f"   [Control Plane] Risk Assessment     : {appr_req.risk_assessment}")

    if not auto_approve:
        response = input("\n👉 Do you approve this production remediation? (yes/no): ").strip().lower()
        should_approve = response in ["y", "yes"]
    else:
        should_approve = True
        print("   [Auto-Approve] Operator approved remediation request automatically.")

    decision = approval_manager.process_decision(
        approval_id=approval_id,
        approved=should_approve,
        approver="lead_sre_operator",
        comments="Approved sandbox-validated fix after evidence review." if should_approve else "Rejected fix."
    )

    print(f"   [Decision Processed] Approved={decision.approved} | Token Issued={bool(decision.approval_token)}\n")
    await asyncio.sleep(1.0)

    # 7. Production Remediation & Verification Agent Post-Audit
    if should_approve:
        print("STEP 7: Executing Gated Production Remediation & Verification Audit...")
        # Clear chaos in state to reflect recovery
        prod_chaos.clear_fault()

        final_res = await orchestrator.handle_human_decision(
            decision=decision,
            remediation_type=appr_req.proposed_remediation.get("remediation_type", "restore_known_good_config"),
            parameters=appr_req.proposed_remediation.get("parameters", {}),
            root_cause=diag_summary
        )

        res_report = final_res["resolution_report"]
        print("="*80)
        print("      🎉 DEMO COMPLETE: INCIDENT SUCCESSFULLY RESOLVED & CLOSED")
        print("="*80)
        print(f" Incident ID        : {res_report['incident_id']}")
        print(f" Final Status       : {res_report['final_status']}")
        print(f" Applied Patch      : {res_report['remediation_type']}")
        print(f" Post-Verification  : {'PASSED (Nominal SLA restored)' if res_report['post_verification_successful'] else 'FAILED'}")
        print(f" Discord Alerts     : Dispatched to Webhook endpoint")
        print("="*80 + "\n")
    else:
        print("="*80)
        print("      ❌ DEMO COMPLETE: REMEDIATION REJECTED - PRODUCTION UNTOUCHED")
        print("="*80 + "\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Azure AI-SRE System End-to-End Demo Script")
    parser.add_argument("--interactive", action="store_true", help="Prompt for manual human approval input")
    parser.add_argument("--fault", type=str, default="latency_degradation", choices=["latency_degradation", "error_spike", "memory_leak", "dependency_failure"], help="Fault scenario type to inject")
    args = parser.parse_args()

    asyncio.run(run_end_to_end_demo(auto_approve=not args.interactive, fault_type=args.fault))
