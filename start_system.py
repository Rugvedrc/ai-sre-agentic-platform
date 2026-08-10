import asyncio
import sys
import logging
import uvicorn
from multiprocessing import Process

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("ai_sre.system_launcher")

def run_synthetic_prod():
    uvicorn.run("services.synthetic_prod.app:app", host="0.0.0.0", port=8000, log_level="info")

def run_sandbox():
    uvicorn.run("services.sandbox.app:app", host="0.0.0.0", port=8001, log_level="info")

def run_control_plane():
    uvicorn.run("services.control_plane.app:app", host="0.0.0.0", port=8002, log_level="info")

def run_incident_worker():
    from orchestration.incident_worker import IncidentWorker
    worker = IncidentWorker()
    asyncio.run(worker.start())

def main():
    logger.info("=========================================================================")
    logger.info(" Starting Autonomous Enterprise Azure AI-SRE Local Orchestration Stack")
    logger.info("=========================================================================")
    logger.info(" Services launching:")
    logger.info("   • Synthetic Production Microservice : http://localhost:8000")
    logger.info("   • Sandbox Microservice            : http://localhost:8001")
    logger.info("   • Human Approval Control Plane    : http://localhost:8002")
    logger.info("   • Service Bus Incident Worker     : Active Listener")
    logger.info("=========================================================================")

    processes = [
        Process(target=run_synthetic_prod, name="SyntheticProd"),
        Process(target=run_sandbox, name="Sandbox"),
        Process(target=run_control_plane, name="ControlPlane"),
        Process(target=run_incident_worker, name="IncidentWorker")
    ]

    for p in processes:
        p.daemon = True
        p.start()

    logger.info("All AI-SRE microservices & background workers are running. Press Ctrl+C to terminate.")
    
    try:
        for p in processes:
            p.join()
    except KeyboardInterrupt:
        logger.info("\nShutting down AI-SRE orchestration stack...")
        for p in processes:
            p.terminate()
        sys.exit(0)

if __name__ == "__main__":
    main()
