import os
import copy
import uuid
from pathlib import Path
from typing import List, Dict, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, HttpUrl

from app.services.browser_manager import BrowserManager
from app.agents.functionality_agent.functionality_agent import (
    FunctionalityAgent,
    FunctionalityStep,
)
from app.agents.uiux import UIUXAgent
from app.agents.time_simulation_agent.time_simulator import TimeSimulator
from sqlalchemy import desc
from app.agents.orchestration import OrchestrationAgent
from app.core.database import get_db
from app.models.report_record import ReportRecord
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/tests",
    tags=["Tests"],
)


@router.get("/")
async def get_tests():
    return {"message": "Tests endpoint"}


class FunctionalityTestConfig(BaseModel):
    workflow_mode: Literal["automated", "custom"] = "automated"
    custom_steps: List[FunctionalityStep] = Field(default_factory=list)
    auth_mode: Literal["none", "login", "register_and_login"] = "none"
    test_email: str | None = None
    test_password: str | None = None
    test_username: str | None = None
    login_url: str | None = None
    signup_url: str | None = None
    max_actions: int = Field(default=8, ge=1, le=12)


class TestExecutionRequest(FunctionalityTestConfig):
    url: str
    # Kept for older clients; new clients use custom_steps with workflow_mode.
    steps: List[Dict[str, Any]] = Field(default_factory=list)
    enable_time_simulation: bool = False
    time_jump_ms: int = 0


class UIUXTestRequest(BaseModel):
    url: HttpUrl

class OrchestrationRequest(BaseModel):
    url: str
    selected_agents: List[str]
    functionality_steps: List[Dict[str, Any]] = Field(default_factory=list)
    functionality_config: FunctionalityTestConfig | None = None
    time_jump_ms: int = Field(default=0, ge=0)
    max_retries: int = Field(default=1, ge=0)


@router.post("/run-custom-test")
async def run_custom_test(payload: TestExecutionRequest):
    if payload.workflow_mode == "custom" and not payload.custom_steps:
        raise HTTPException(
            status_code=422,
            detail="Custom Workflow requires at least one workflow step.",
        )

    browser = BrowserManager(headless=True)

    try:
        await browser.start()
        await browser.enable_monitoring()

        if payload.enable_time_simulation:
            time_sim = TimeSimulator(browser)
            await time_sim.install_fake_clock()
            if payload.time_jump_ms > 0:
                await time_sim.install_fake_clock(initial_offset_ms=payload.time_jump_ms)

        agent = FunctionalityAgent(browser)
        current_file_dir = Path(__file__).resolve().parent
        backend_dir = current_file_dir.parents[2]
        evidence_dir = backend_dir / "static" / "functionality" / uuid.uuid4().hex

        auth_mode = payload.auth_mode
        if "auth_mode" not in payload.model_fields_set and auth_mode == "none":
            if payload.signup_url:
                auth_mode = "register_and_login"
            elif (
                payload.login_url
                or payload.test_email
                or payload.test_password
                or payload.test_username
            ):
                auth_mode = "login"

        mode_was_sent = "workflow_mode" in payload.model_fields_set
        legacy_steps = not mode_was_sent and bool(payload.steps)
        if payload.workflow_mode == "custom":
            report = await agent.run_custom_workflow(
                payload.url,
                [step.model_dump() for step in payload.custom_steps],
            )
        else:
            report = await agent.run_functional_test(
                payload.url,
                auth_mode=auth_mode,
                test_email=payload.test_email,
                test_password=payload.test_password,
                test_username=payload.test_username,
                login_url=payload.login_url,
                signup_url=payload.signup_url,
                max_actions=payload.max_actions,
                evidence_dir=evidence_dir,
            )

        if legacy_steps:
            legacy_steps = [
                {"action": "navigate", "params": {"url": payload.url}}
            ] + payload.steps
            legacy_results = await agent.run_workflow(legacy_steps)
            for item in legacy_results:
                report["results"].append(item)
                report["steps"].append({
                    "name": f"Custom {item.get('action', 'step')}",
                    "action_type": item.get("action", "custom"),
                    "target": item.get("selector") or item.get("url") or "",
                    "status": (
                        "passed" if item.get("status") == "success" else "failed"
                    ),
                    "duration_ms": 0,
                    "url_before": payload.url,
                    "url_after": item.get("url", payload.url),
                    "errors": (
                        [item["message"]]
                        if item.get("status") == "error" and item.get("message")
                        else []
                    ),
                    "screenshot": item.get("path"),
                })
            report["checks"] = report["steps"]
            report["summary"].update({
                "total_checks": len(report["steps"]),
                "passed": sum(step.get("status") == "passed" for step in report["steps"]),
                "failed": sum(step.get("status") == "failed" for step in report["steps"]),
                "skipped": sum(step.get("status") == "skipped" for step in report["steps"]),
            })
        report["workflow_mode"] = payload.workflow_mode

        browser_errors = browser.get_error_events()
        report["summary"]["console_error_count"] = sum(
            event.get("type") in {"console", "pageerror"}
            for event in browser_errors
        )
        report["summary"]["network_error_count"] = sum(
            event.get("type") == "network" for event in browser_errors
        )

        simulated_time = None
        if payload.enable_time_simulation:
            simulated_time = await time_sim.get_current_simulated_time()

        report["simulated_timestamp"] = simulated_time
        report["status"] = (
            "completed" if report["summary"]["failed"] == 0
            else "partially_completed" if report["summary"]["passed"] > 0
            else "failed"
        )
        return report

    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        await browser.stop()


@router.post("/run-uiux-test")
async def run_uiux_test(
    payload: UIUXTestRequest,
    request: Request,
):
    evidence_dir = "static/uiux"
    os.makedirs(evidence_dir, exist_ok=True)

    browser = BrowserManager(headless=True)

    try:
        await browser.start()

        agent = UIUXAgent(browser)
        results = await agent.run(
            str(payload.url),
            evidence_dir=evidence_dir,
        )

        for viewport in results.get("viewports", []):
            screenshot_path = viewport.get("screenshot")

            if screenshot_path:
                filename = os.path.basename(screenshot_path)
                viewport["screenshot"] = str(request.base_url).rstrip("/") + f"/static/uiux/{filename}"

        for finding in results.get("findings", []):
            screenshot_path = finding.get("screenshot")

            if screenshot_path:
                filename = os.path.basename(screenshot_path)
                finding["screenshot"] = str(request.base_url).rstrip("/") + f"/static/uiux/{filename}"

        return {
            "status": "completed",
            **results,
        }

    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

    finally:
        await browser.stop()

@router.post("/run-orchestration-test")
async def run_orchestration_test(
    payload: OrchestrationRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    if (
        "functionality" in payload.selected_agents
        and payload.functionality_config
        and payload.functionality_config.workflow_mode == "custom"
        and not payload.functionality_config.custom_steps
    ):
        raise HTTPException(
            status_code=422,
            detail="Custom Workflow requires at least one workflow step.",
        )

    browser = BrowserManager(headless=True)

    try:
        await browser.start()
        await browser.enable_monitoring()
        orchestrator = OrchestrationAgent(browser)

        test_plan = orchestrator.create_test_plan(
            url=payload.url,
            selected_agents=payload.selected_agents,
            functionality_steps=payload.functionality_steps,
            functionality_config=(
                payload.functionality_config.model_dump(exclude_unset=True)
                if payload.functionality_config else None
            ),
            time_jump_ms=payload.time_jump_ms,
        )
        public_test_plan = copy.deepcopy(test_plan)
        for task in public_test_plan.get("execution_plan", []):
            config = task.get("input", {}).get("functionality_config")
            if isinstance(config, dict):
                config.pop("test_password", None)
        results = await orchestrator.execute_plan(
            test_plan,
            max_retries=payload.max_retries,
        )

        base_url = str(request.base_url).rstrip("/")

        def convert_screenshot_urls(uiux_result: dict[str, Any]) -> None:
            if not isinstance(uiux_result, dict):
                return
            for viewport in uiux_result.get("viewports", []):
                screenshot_path = viewport.get("screenshot")
                if screenshot_path:
                    filename = os.path.basename(screenshot_path.replace("\\", "/"))
                    viewport["screenshot"] = f"{base_url}/static/uiux/{filename}"
            for finding in uiux_result.get("findings", []):
                screenshot_path = finding.get("screenshot")
                if screenshot_path:
                    filename = os.path.basename(screenshot_path.replace("\\", "/"))
                    finding["screenshot"] = f"{base_url}/static/uiux/{filename}"

        def functionality_screenshot_url(value: str) -> str:
            normalized = value.replace("\\", "/")
            marker = "/static/"
            if marker in normalized:
                normalized = normalized.split(marker, 1)[1]
            elif normalized.startswith("static/"):
                normalized = normalized[len("static/"):]
            if normalized.startswith(("http://", "https://")):
                return normalized
            return f"{base_url}/static/{normalized.lstrip('/')}"

        def convert_functionality_screenshots(result: Any) -> None:
            if isinstance(result, list):
                for item in result:
                    convert_functionality_screenshots(item)
                return
            if not isinstance(result, dict):
                return
            for key, value in list(result.items()):
                if key in {"screenshot"} and isinstance(value, str) and value:
                    result[key] = functionality_screenshot_url(value)
                elif key == "screenshots" and isinstance(value, list):
                    result[key] = [
                        functionality_screenshot_url(item) if isinstance(item, str) else item
                        for item in value
                    ]
                else:
                    convert_functionality_screenshots(value)

        for item in results.get("results", []):
            if item.get("agent") == "uiux":
                convert_screenshot_urls(item.get("result", {}))
            elif item.get("agent") == "functionality":
                convert_functionality_screenshots(item.get("result", {}))

        functionality_result = (
            results.get("shared_context", {})
            .get("completed_results", {})
            .get("functionality")
        )
        if functionality_result:
            convert_functionality_screenshots(functionality_result)
        shared_uiux = (
            results.get("shared_context", {})
            .get("completed_results", {})
            .get("uiux")
        )
        if shared_uiux:
            convert_screenshot_urls(shared_uiux)

        # The report is generated inside orchestration before URL conversion.
        # Rewrite its screenshot paths before returning and persisting it.
        report_data = results.get("report")
        if isinstance(report_data, dict):
            for finding in report_data.get("findings", []):
                screenshot_path = finding.get("screenshot")
                if screenshot_path:
                    if finding.get("source") == "functionality":
                        finding["screenshot"] = functionality_screenshot_url(screenshot_path)
                    else:
                        filename = os.path.basename(screenshot_path.replace("\\", "/"))
                        finding["screenshot"] = f"{base_url}/static/uiux/{filename}"

            record = ReportRecord(
                url=report_data["url"],
                overall_status=report_data["overall_status"],
                report_json=report_data,
            )
            try:
                db.add(record)
                db.commit()
                db.refresh(record)
            except Exception:
                db.rollback()
                raise
            results["report_id"] = record.id

        return {
            "status": results["status"],
            "agent": "orchestration",
            "test_plan": public_test_plan,
            "execution_results": results,
        }

    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    finally:
        await browser.stop()


@router.get("/reports")
async def list_test_reports(
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
):
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="limit must be between 1 and 100.")
    if offset < 0:
        raise HTTPException(status_code=422, detail="offset cannot be negative.")

    records = (
        db.query(ReportRecord)
        .order_by(desc(ReportRecord.created_at), desc(ReportRecord.id))
        .offset(offset)
        .limit(limit)
        .all()
    )
    return {
        "items": [
            {
                "id": record.id,
                "url": record.url,
                "overall_status": record.overall_status,
                "created_at": record.created_at.isoformat(),
            }
            for record in records
        ],
        "limit": limit,
        "offset": offset,
    }


@router.get("/reports/{report_id}")
async def get_test_report(
    report_id: int,
    db: Session = Depends(get_db),
):
    report_record = db.get(ReportRecord, report_id)
    if report_record is None:
        raise HTTPException(status_code=404, detail="Test report not found.")

    return {
        "id": report_record.id,
        "url": report_record.url,
        "overall_status": report_record.overall_status,
        "created_at": report_record.created_at.isoformat(),
        "report": report_record.report_json,
    }
