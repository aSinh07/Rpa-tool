"""One-command launcher that runs both the Legacy ERP Portal (8001)
and the ServiceNow-RPA Orchestrator & Demo Dashboard (8000)."""
import threading
import time
import webbrowser
import uvicorn

from backend.config import get_settings


def start_legacy_erp(host: str, port: int) -> None:
    uvicorn.run(
        "legacy_target_app.app:app",
        host=host,
        port=port,
        log_level="warning",
    )


def main() -> None:
    settings = get_settings()
    erp_thread = threading.Thread(
        target=start_legacy_erp,
        args=(settings.legacy_app_host, settings.legacy_app_port),
        daemon=True,
    )
    erp_thread.start()

    url = f"http://{settings.orchestrator_host}:{settings.orchestrator_port}"
    print("=" * 72)
    print("  ServiceNow <-> RPA Integration Live PoC")
    print(f"  Command Center Dashboard : {url}")
    print(f"  Legacy ERP Target Portal : {settings.legacy_app_url}")
    print(f"  Mode                     : {'DEMO SANDBOX' if settings.demo_mode else 'REAL SERVICENOW PDI'}")
    print("=" * 72)

    threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    uvicorn.run(
        "backend.orchestrator:app",
        host=settings.orchestrator_host,
        port=settings.orchestrator_port,
        log_level="info",
    )


if __name__ == "__main__":
    main()
