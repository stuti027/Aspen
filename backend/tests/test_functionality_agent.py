import asyncio
import unittest

from app.agents.functionality_agent.functionality_agent import FunctionalityAgent
from fastapi import HTTPException

from app.agents.orchestration.orchestration_agent import OrchestrationAgent
from app.api.routes.tests import (
    TestExecutionRequest as ExecutionRequest,
    run_custom_test,
)


class FunctionalityAgentTests(unittest.TestCase):
    def setUp(self):
        self.agent = FunctionalityAgent(browser_manager=object())

    def test_target_origin_comparison_includes_scheme_and_port(self):
        self.assertTrue(FunctionalityAgent._same_origin(
            "https://example.com/start",
            "https://example.com/next",
        ))
        self.assertFalse(FunctionalityAgent._same_origin(
            "https://example.com/start",
            "http://example.com/next",
        ))
        self.assertFalse(FunctionalityAgent._same_origin(
            "https://example.com:8443/start",
            "https://example.com/next",
        ))

    def test_auth_override_cannot_leave_target_origin(self):
        with self.assertRaisesRegex(ValueError, "target origin"):
            asyncio.run(self.agent._auth_destination(
                current_url="https://example.com/",
                controls=[],
                override="https://other.example/login",
                kind="login",
            ))

    def test_action_cap_is_validated_before_browser_access(self):
        with self.assertRaisesRegex(ValueError, "max_actions"):
            asyncio.run(self.agent.run_functional_test(
                "https://example.com/",
                max_actions=13,
            ))

    def test_url_only_request_defaults_to_optional_auth_and_eight_actions(self):
        request = ExecutionRequest(url="https://example.com")

        self.assertEqual(request.workflow_mode, "automated")
        self.assertEqual(request.custom_steps, [])
        self.assertEqual(request.steps, [])
        self.assertEqual(request.auth_mode, "none")
        self.assertEqual(request.max_actions, 8)

    def test_custom_workflow_requires_at_least_one_step(self):
        request = ExecutionRequest(
            url="https://example.com",
            workflow_mode="custom",
        )

        with self.assertRaises(HTTPException) as raised:
            asyncio.run(run_custom_test(request))
        self.assertIn("requires at least one", raised.exception.detail)

    def test_custom_step_schema_accepts_assertions_and_waits(self):
        request = ExecutionRequest(
            url="https://example.com",
            workflow_mode="custom",
            custom_steps=[
                {"action": "assert_text", "params": {"text": "Welcome"}},
                {"action": "assert_url", "params": {"value": "/home"}},
                {"action": "wait", "params": {"milliseconds": "250"}},
            ],
        )

        self.assertEqual(
            [step.action for step in request.custom_steps],
            ["assert_text", "assert_url", "wait"],
        )

    def test_custom_workflow_executes_declared_steps_in_order(self):
        class FakeBrowser:
            def __init__(self):
                self.url = "about:blank"

            async def navigate(self, url):
                self.url = url

            async def evaluate_script(self, _script):
                return self.url

            def get_error_events(self):
                return []

        browser = FakeBrowser()
        agent = FunctionalityAgent(browser)
        report = asyncio.run(agent.run_custom_workflow(
            "https://example.com/start",
            [
                {"action": "navigate", "params": {"url": "https://example.com/next"}},
                {"action": "assert_url", "params": {"value": "/next"}},
                {"action": "wait", "params": {"milliseconds": "1"}},
            ],
        ))

        self.assertEqual(report["workflow_mode"], "custom")
        self.assertEqual(
            [result["action"] for result in report["results"]],
            ["navigate", "assert_url", "wait"],
        )
        self.assertEqual(report["summary"]["passed"], 3)

    def test_orchestration_runs_only_the_selected_functionality_mode(self):
        class FakeFunctionalityAgent:
            def __init__(self):
                self.calls = []

            async def run_functional_test(self, url, **_kwargs):
                self.calls.append(("automated", url))
                return {"workflow_mode": "automated"}

            async def run_custom_workflow(self, url, steps):
                self.calls.append(("custom", url, steps))
                return {"workflow_mode": "custom"}

        orchestrator = OrchestrationAgent(object())
        fake_agent = FakeFunctionalityAgent()
        orchestrator.functionality_agent = fake_agent

        automated = asyncio.run(orchestrator.execute_task({
            "agent": "functionality",
            "input": {
                "url": "https://example.com",
                "steps": [{"action": "click", "params": {"selector": "#ignored"}}],
                "functionality_config": {"workflow_mode": "automated"},
            },
        }))
        custom_steps = [{"action": "assert_text", "params": {"text": "Ready"}}]
        custom = asyncio.run(orchestrator.execute_task({
            "agent": "functionality",
            "input": {
                "url": "https://example.com",
                "steps": [],
                "functionality_config": {
                    "workflow_mode": "custom",
                    "custom_steps": custom_steps,
                },
            },
        }))

        self.assertEqual(automated["result"]["workflow_mode"], "automated")
        self.assertEqual(custom["result"]["workflow_mode"], "custom")
        self.assertEqual(
            fake_agent.calls,
            [
                ("automated", "https://example.com"),
                ("custom", "https://example.com", custom_steps),
            ],
        )


if __name__ == "__main__":
    unittest.main()
