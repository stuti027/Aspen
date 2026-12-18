
import asyncio
import json
import re
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Literal
from urllib.parse import urljoin, urlparse

from pydantic import BaseModel, Field

from app.services.browser_manager import BrowserManager
from app.services.llm_service import GeminiLLMService, LLMServiceError


class FunctionalityStep(BaseModel):
    action: Literal[
        "navigate",
        "click",
        "fill",
        "screenshot",
        "assert_text",
        "assert_url",
        "wait",
    ]
    params: Dict[str, Any] = Field(default_factory=dict)


class GeneratedTestPlan(BaseModel):
    objective: str
    steps: List[FunctionalityStep] = Field(min_length=1, max_length=12)


class FailureInsight(BaseModel):
    step_index: int
    action: str
    likely_cause: str
    explanation: str
    recommendation: str


class FailureAnalysis(BaseModel):
    overall_assessment: str
    failures: List[FailureInsight]


class ToolExecutor:

    def __init__(self, browser_manager: BrowserManager):
        self.browser = browser_manager

    async def execute_action(
        self,
        action_type: str,
        params: Dict[str, Any]
    ) -> Dict[str, Any]:

        try:
            if not isinstance(params, dict):
                return {
                    "status": "error",
                    "message": "Action parameters must be an object."
                }

            if action_type == "navigate":

                url = params.get("url")

                if not isinstance(url, str):
                    return {
                        "status": "error",
                        "message": "A valid URL string is required."
                    }

                url = url.strip()
                parsed = urlparse(url)

                if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                    return {
                        "status": "error",
                        "message": "A valid HTTP or HTTPS URL is required."
                    }

                await self.browser.navigate(url)

                return {
                    "status": "success",
                    "action": "navigate",
                    "url": url
                }

            elif action_type == "click":

                selector = params.get("selector")
                target = params.get("target")
                text = params.get("text")

                if not any(
                    isinstance(value, str) and value.strip()
                    for value in (selector, target, text)
                ):
                    return {
                        "status": "error",
                        "message": "A CSS selector or visible control text is required."
                    }

                selector_json = json.dumps(selector if selector else None)
                target_json = json.dumps(target if target else None)
                text_json = json.dumps(text if text else None)

                script = f"""
                    (() => {{
                        const selector = {selector_json};
                        const target = {target_json};
                        const text = {text_json};
                        let element = null;
                        const query = selector || target;
                        if (query) {{
                            try {{ element = document.querySelector(query); }}
                            catch {{ }}
                        }}
                        const label = text || target;
                        if (!element && label) {{
                            const normalize = value => (value || "").trim().replace(/\\s+/g, " ").toLowerCase();
                            const expected = normalize(label);
                            element = Array.from(document.querySelectorAll(
                                "button, a, [role='button'], input[type='button'], input[type='submit']"
                            )).find(item => {{
                                const style = getComputedStyle(item);
                                const rect = item.getBoundingClientRect();
                                const visible = style.display !== "none"
                                    && style.visibility !== "hidden"
                                    && rect.width > 0 && rect.height > 0;
                                const value = item.value || "";
                                const labelText = item.innerText || item.getAttribute("aria-label") || value;
                                return visible && normalize(labelText) === expected;
                            }});
                        }}

                        if (!element || element.disabled) return false;

                        element.click();

                        return true;
                    }})()
                """

                clicked = await self.browser.evaluate_script(script)

                if not clicked:
                    return {
                        "status": "error",
                        "message": f"Control not found or disabled: {selector or text or target}"
                    }

                return {
                    "status": "success",
                    "action": "click",
                    "selector": selector,
                    "target": text or target or selector,
                }

            elif action_type == "fill":

                selector = params.get("selector")
                value = params.get("value", "")

                if not isinstance(selector, str) or not selector.strip():
                    return {
                        "status": "error",
                        "message": "A valid CSS selector is required."
                    }

                if not isinstance(value, str):
                    return {
                        "status": "error",
                        "message": "Input value must be a string."
                    }

                await self.browser.fill_input(selector, value)

                return {
                    "status": "success",
                    "action": "fill",
                    "selector": selector
                }

            elif action_type == "screenshot":

                path = params.get("path", "screenshot.png")

                if not isinstance(path, str) or not path.strip():
                    return {
                        "status": "error",
                        "message": "A valid screenshot path is required."
                    }

                await self.browser.capture_screenshot(path)

                return {
                    "status": "success",
                    "action": "screenshot",
                    "path": path
                }

            elif action_type == "assert_text":
                expected = params.get("text")
                selector = params.get("selector")
                if not isinstance(expected, str) or not expected.strip():
                    return {
                        "status": "error",
                        "message": "Expected text is required."
                    }
                selector_json = json.dumps(selector if isinstance(selector, str) else None)
                expected_json = json.dumps(expected)
                matched = await self.browser.evaluate_script(f"""
                    (() => {{
                        const selector = {selector_json};
                        const expected = {expected_json};
                        const element = selector
                            ? document.querySelector(selector)
                            : document.body;
                        return Boolean(element)
                            && (element.innerText || element.textContent || "").includes(expected);
                    }})()
                """)
                if not matched:
                    return {
                        "status": "error",
                        "message": f"Expected text was not found: {expected}"
                    }
                return {
                    "status": "success",
                    "action": "assert_text",
                    "text": expected,
                }

            elif action_type == "assert_url":
                expected = params.get("value", params.get("url"))
                if not isinstance(expected, str) or not expected.strip():
                    return {
                        "status": "error",
                        "message": "Expected URL text is required."
                    }
                current_url = await self.browser.evaluate_script("window.location.href")
                if expected not in str(current_url):
                    return {
                        "status": "error",
                        "message": f"Current URL does not contain: {expected}"
                    }
                return {
                    "status": "success",
                    "action": "assert_url",
                    "url": str(current_url),
                }

            elif action_type == "wait":
                milliseconds = params.get("milliseconds")
                if isinstance(milliseconds, str) and milliseconds.isdecimal():
                    milliseconds = int(milliseconds)
                if (
                    not isinstance(milliseconds, int)
                    or isinstance(milliseconds, bool)
                    or not 1 <= milliseconds <= 30000
                ):
                    return {
                        "status": "error",
                        "message": "Wait duration must be between 1 and 30000 milliseconds."
                    }
                await asyncio.sleep(milliseconds / 1000)
                return {
                    "status": "success",
                    "action": "wait",
                    "milliseconds": milliseconds,
                }

            else:

                return {
                    "status": "error",
                    "message": f"Unknown action type: {action_type}"
                }

        except Exception as exc:

            return {
                "status": "error",
                "message": str(exc)
            }


class FunctionalityAgent:

    def __init__(self, browser_manager: BrowserManager):
        self.browser = browser_manager
        self.executor = ToolExecutor(browser_manager)

    @staticmethod
    def _same_origin(left: str, right: str) -> bool:
        first = urlparse(left)
        second = urlparse(right)
        first_port = first.port or (443 if first.scheme == "https" else 80)
        second_port = second.port or (443 if second.scheme == "https" else 80)
        return (
            first.scheme == second.scheme
            and first.hostname == second.hostname
            and first_port == second_port
        )

    @staticmethod
    def _visible_control_text(control: Dict[str, Any]) -> str:
        return str(control.get("text", "")).strip()

    async def _find_semantic_input(self, field: str) -> str | None:
        field_json = json.dumps(field)
        selector = await self.browser.evaluate_script(f"""
            (() => {{
                const field = {field_json};
                const visible = el => {{
                    const style = getComputedStyle(el);
                    const rect = el.getBoundingClientRect();
                    return style.display !== "none"
                        && style.visibility !== "hidden"
                        && Number(style.opacity) > 0
                        && rect.width > 0
                        && rect.height > 0
                        && !el.disabled
                        && !el.readOnly;
                }};
                const describe = el => {{
                    if (el.id) return `#${{CSS.escape(el.id)}}`;
                    if (el.name) return `${{el.tagName.toLowerCase()}}[name="${{CSS.escape(el.name)}}"]`;
                    const parts = [];
                    let current = el;
                    while (current && current !== document.documentElement) {{
                        let part = current.tagName.toLowerCase();
                        const parent = current.parentElement;
                        if (!parent) break;
                        const peers = Array.from(parent.children)
                            .filter(child => child.tagName === current.tagName);
                        if (peers.length > 1) {{
                            part += `:nth-of-type(${{peers.indexOf(current) + 1}})`;
                        }}
                        parts.unshift(part);
                        current = parent;
                    }}
                    return parts.join(" > ");
                }};
                const labels = Array.from(document.querySelectorAll("label"));
                const labelled = labels.find(label => {{
                    const text = `${{label.innerText || ""}} ${{label.htmlFor || ""}}`
                        .toLowerCase();
                    return field === "email" ? /email|e-mail/.test(text)
                        : field === "username" ? /user ?name|username/.test(text)
                        : /password/.test(text);
                }});
                if (labelled) {{
                    const target = labelled.control
                        || (labelled.htmlFor && document.getElementById(labelled.htmlFor))
                        || labelled.querySelector("input, textarea");
                    if (target && visible(target)) return describe(target);
                }}
                const patterns = {{
                    email: ["input[type='email']", "input[autocomplete*='email' i]",
                        "input[name*='email' i]", "input[id*='email' i]",
                        "input[placeholder*='email' i]", "input[aria-label*='email' i]"],
                    username: ["input[autocomplete*='username' i]",
                        "input[name*='user' i]", "input[id*='user' i]",
                        "input[placeholder*='user' i]", "input[aria-label*='user' i]"],
                    password: ["input[type='password']"]
                }};
                for (const candidate of patterns[field] || []) {{
                    const element = Array.from(document.querySelectorAll(candidate)).find(visible);
                    if (element) return describe(element);
                }}
                return null;
            }})()
        """)
        return selector if isinstance(selector, str) else None

    async def _find_password_inputs(self) -> List[str]:
        selectors = await self.browser.evaluate_script("""
            (() => {
                const visible = el => {
                    const style = getComputedStyle(el);
                    const rect = el.getBoundingClientRect();
                    return style.display !== "none"
                        && style.visibility !== "hidden"
                        && Number(style.opacity) > 0
                        && rect.width > 0
                        && rect.height > 0
                        && !el.disabled
                        && !el.readOnly;
                };
                const describe = el => {
                    if (el.id) return `#${CSS.escape(el.id)}`;
                    if (el.name) {
                        return `input[name="${CSS.escape(el.name)}"]`;
                    }
                    const parts = [];
                    let current = el;
                    while (current && current !== document.documentElement) {
                        let part = current.tagName.toLowerCase();
                        const parent = current.parentElement;
                        if (!parent) break;
                        const peers = Array.from(parent.children)
                            .filter(child => child.tagName === current.tagName);
                        if (peers.length > 1) {
                            part += `:nth-of-type(${peers.indexOf(current) + 1})`;
                        }
                        parts.unshift(part);
                        current = parent;
                    }
                    return parts.join(" > ");
                };
                return Array.from(document.querySelectorAll("input[type='password']"))
                    .filter(visible)
                    .map(describe);
            })()
        """)
        return selectors if isinstance(selectors, list) else []

    async def _find_submit_control(self) -> str | None:
        selector = await self.browser.evaluate_script("""
            (() => {
                const visible = el => {
                    const style = getComputedStyle(el);
                    const rect = el.getBoundingClientRect();
                    return style.display !== "none"
                        && style.visibility !== "hidden"
                        && Number(style.opacity) > 0
                        && rect.width > 0
                        && rect.height > 0
                        && !el.disabled;
                };
                const form = document.activeElement?.form
                    || document.querySelector("input[type='password']")?.form
                    || document.querySelector("form");
                const candidates = Array.from(document.querySelectorAll(
                    "button[type='submit'], input[type='submit'], button, [role='button']"
                )).filter(visible);
                const preferred = candidates.find(el => {
                    const text = `${el.innerText || ""} ${el.value || ""} ${
                        el.getAttribute("aria-label") || ""
                    }`.toLowerCase();
                    return /^(sign ?in|log ?in|register|sign ?up|create account|continue|submit)$/.test(
                        text.trim()
                    ) && (!form || el.form === form);
                });
                const element = preferred
                    || candidates.find(el => el.type === "submit" && (!form || el.form === form))
                    || candidates.find(el => !form || el.form === form);
                if (!element) return null;
                if (element.id) return `#${CSS.escape(element.id)}`;
                if (element.name) {
                    return `${element.tagName.toLowerCase()}[name="${CSS.escape(element.name)}"]`;
                }
                const parts = [];
                let current = element;
                while (current && current !== document.documentElement) {
                    let part = current.tagName.toLowerCase();
                    const parent = current.parentElement;
                    if (!parent) break;
                    const peers = Array.from(parent.children)
                        .filter(child => child.tagName === current.tagName);
                    if (peers.length > 1) {
                        part += `:nth-of-type(${peers.indexOf(current) + 1})`;
                    }
                    parts.unshift(part);
                    current = parent;
                }
                return parts.join(" > ");
            })()
        """)
        return selector if isinstance(selector, str) else None

    async def _find_text_control(
        self,
        patterns: List[str],
        controls: List[Dict[str, Any]],
    ) -> Dict[str, Any] | None:
        for control in controls:
            text = self._visible_control_text(control).lower()
            if any(re.search(pattern, text) for pattern in patterns):
                return control
        return None

    async def _auth_destination(
        self,
        *,
        current_url: str,
        controls: List[Dict[str, Any]],
        override: str | None,
        kind: Literal["login", "signup"],
    ) -> str:
        if override:
            destination = urljoin(current_url, override)
            parsed = urlparse(destination)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(f"{kind}_url must be an HTTP or HTTPS URL.")
            if not self._same_origin(current_url, destination):
                raise ValueError(f"{kind}_url must remain on the target origin.")
            return destination

        current_path = urlparse(current_url).path.lower()
        if (
            (kind == "login" and re.search(r"/(login|signin|sign-in)(/|$)", current_path))
            or (kind == "signup" and re.search(r"/(register|signup|sign-up)(/|$)", current_path))
        ):
            return current_url

        patterns = (
            [r"\b(sign ?in|log ?in)\b"]
            if kind == "login"
            else [r"\b(sign ?up|register|create account)\b"]
        )
        control = await self._find_text_control(patterns, controls)
        if control and control.get("href"):
            href = str(control["href"])
            if self._same_origin(current_url, href):
                return href
            raise RuntimeError(f"Discovered {kind} link is off the target origin.")
        if control and control.get("selector"):
            await self.browser.click_element(str(control["selector"]))
            await self.browser.wait_for_page_ready()
            destination = str(await self.browser.evaluate_script("window.location.href"))
            if not self._same_origin(current_url, destination):
                raise RuntimeError(f"Discovered {kind} control left the target origin.")
            return destination
        raise RuntimeError(f"Could not discover a same-origin {kind} flow.")

    async def _is_authenticated(self, auth_url: str) -> bool:
        result = await self.browser.evaluate_script("""
            (() => {
                const currentUrl = window.location.href;
                const authUrl = %s;
                const path = window.location.pathname.toLowerCase();
                if (/\\/(login|signin|sign-in|register|signup|sign-up)(\\/|$)/.test(path)) {
                    return false;
                }
                if (currentUrl !== authUrl) return true;
                const tokenKeys = Object.keys(localStorage)
                    .concat(Object.keys(sessionStorage))
                    .filter(key => /(access.?token|auth.?token|^token$|^session(_id)?$)/i.test(key));
                const hasToken = tokenKeys.some(key =>
                    Boolean(localStorage.getItem(key) || sessionStorage.getItem(key))
                );
                const hasAuthCookie = document.cookie
                    .split(";")
                    .some(cookie =>
                        /(access.?token|auth.?token|^token$|^session(_id)?$)/i.test(
                            cookie.split("=")[0].trim()
                        )
                    );
                const visible = el => {
                    const style = getComputedStyle(el);
                    const rect = el.getBoundingClientRect();
                    return style.display !== "none" && style.visibility !== "hidden"
                        && Number(style.opacity) > 0 && rect.width > 0 && rect.height > 0;
                };
                const authControl = Array.from(document.querySelectorAll(
                    "a, button, [role='button']"
                )).filter(visible).some(el =>
                    /log[\s-]*out|sign[\s-]*out|my profile|profile|my account|account menu/i.test(
                        `${el.innerText || ""} ${el.getAttribute("aria-label") || ""}`
                    )
                );
                return hasToken || hasAuthCookie || authControl;
            })()
        """ % json.dumps(auth_url))
        return bool(result)

    async def _run_auth_flow(
        self,
        *,
        url: str,
        auth_mode: Literal["none", "login", "register_and_login"],
        test_email: str | None,
        test_password: str | None,
        test_username: str | None,
        login_url: str | None,
        signup_url: str | None,
        evidence_dir: Path,
        screenshots: List[str],
        checks: List[Dict[str, Any]],
    ) -> tuple[str, str | None]:
        if auth_mode == "none":
            return "not_requested", None

        email = test_email
        password = test_password
        username = test_username
        if auth_mode == "register_and_login":
            suffix = secrets.token_hex(4)
            email = email or f"aspen_test_{int(time.time())}_{suffix}@example.com"
            username = username or f"aspen_test_{suffix}"
            password = password or f"AspenTest-{secrets.token_urlsafe(12)}9!"

        if not (email or (auth_mode == "login" and username)) or not password:
            checks.append({
                "name": "Authentication",
                "action_type": "auth",
                "target": "login",
                "status": "failed",
                "duration_ms": 0,
                "url_before": url,
                "url_after": url,
                "errors": ["Login requires test_email and test_password."],
                "screenshot": None,
            })
            return "failed", None

        async def submit_auth(
            kind: Literal["login", "signup"],
            destination: str,
            attempt_name: str,
        ) -> tuple[bool, Dict[str, Any]]:
            before_url = str(await self.browser.evaluate_script("window.location.href"))
            start = time.monotonic()
            before_event_index = self.browser.error_event_count()
            if destination != before_url:
                await self.browser.navigate(destination)
            await self.browser.wait_for_page_ready()
            auth_page_url = str(await self.browser.evaluate_script("window.location.href"))
            before_snapshot = await self.browser.get_interaction_snapshot()
            before_image = await self._capture_evidence(
                evidence_dir, screenshots, f"{attempt_name}-before.png"
            )
            input_errors: List[str] = []
            form_submitted = False
            email_selector = await self._find_semantic_input("email")
            password_selectors = await self._find_password_inputs()
            password_selector = await self._find_semantic_input("password")
            username_selector = await self._find_semantic_input("username")
            if not email_selector and not (kind == "login" and username_selector and username):
                input_errors.append("Could not locate a visible email field.")
            if not password_selector:
                input_errors.append("Could not locate a visible password field.")
            try:
                if email_selector and (email or (kind == "login" and username)):
                    await self.browser.fill_input(email_selector, email or username or "")
                elif kind == "login" and username_selector and username:
                    await self.browser.fill_input(username_selector, username)
                if kind == "signup" and username and username_selector:
                    await self.browser.fill_input(username_selector, username)
                for selector in password_selectors:
                    await self.browser.fill_input(selector, password)
                submit_selector = await self._find_submit_control()
                if not input_errors and submit_selector:
                    await self.browser.click_element(submit_selector)
                    await self.browser.wait_for_page_ready()
                    form_submitted = True
                elif not submit_selector:
                    input_errors.append("Could not locate a visible submit control.")
            except Exception as exc:
                input_errors.append(str(exc))

            after_url = str(await self.browser.evaluate_script("window.location.href"))
            stayed_on_origin = self._same_origin(url, after_url)
            if stayed_on_origin:
                after_snapshot = await self.browser.get_interaction_snapshot()
                authenticated = await self._is_authenticated(auth_page_url)
                after_image = await self._capture_evidence(
                    evidence_dir, screenshots, f"{attempt_name}-after.png"
                )
            else:
                after_snapshot = {}
                authenticated = False
                after_image = None
                input_errors.append(
                    "Authentication navigated off the target origin; inspection stopped."
                )
                await self.browser.navigate(url)
            browser_errors = self.browser.get_error_events(before_event_index)
            errors = input_errors + [
                event.get("message", "Browser error")
                for event in browser_errors
            ]
            changed = (
                before_snapshot.get("url") != after_snapshot.get("url")
                or before_snapshot.get("page_text") != after_snapshot.get("page_text")
            )
            registration_succeeded = (
                kind == "signup"
                and form_submitted
                and changed
                and stayed_on_origin
                and not browser_errors
                and not input_errors
            )
            status = (
                "passed"
                if (authenticated or registration_succeeded)
                and not browser_errors
                and not input_errors
                else "failed"
            )
            check = {
                "name": f"{attempt_name.title()} flow",
                "action_type": "auth",
                "target": kind,
                "status": status,
                "duration_ms": int((time.monotonic() - start) * 1000),
                "url_before": before_url,
                "url_after": after_url,
                "errors": errors,
                "screenshot": after_image,
                "screenshots": [before_image] + ([after_image] if after_image else []),
                "state_changed": changed,
                "auth_verified": authenticated,
                "registration_succeeded": registration_succeeded,
            }
            if status == "failed" and not errors:
                check["errors"].append(
                    "Authentication was not confirmed by the resulting URL, token, cookie, or profile control."
                    if kind == "login"
                    else "Registration did not produce a verified page change."
                )
            checks.append(check)
            return authenticated, check

        current_url = str(await self.browser.evaluate_script("window.location.href"))
        current_snapshot = await self.browser.get_interaction_snapshot()
        current_controls = current_snapshot.get("controls", [])
        start_url: str | None = None
        if auth_mode == "register_and_login":
            try:
                destination = await self._auth_destination(
                    current_url=current_url,
                    controls=current_controls,
                    override=signup_url,
                    kind="signup",
                )
                start_url = destination
                authenticated, signup_check = await submit_auth(
                    "signup", destination, "register"
                )
                if authenticated:
                    return "authenticated", str(
                        await self.browser.evaluate_script("window.location.href")
                    )
                if not signup_check["registration_succeeded"]:
                    return "failed", None
            except Exception as exc:
                checks.append({
                    "name": "Register flow",
                    "action_type": "auth",
                    "target": "signup",
                    "status": "failed",
                    "duration_ms": 0,
                    "url_before": current_url,
                    "url_after": str(await self.browser.evaluate_script("window.location.href")),
                    "errors": [str(exc)],
                    "screenshot": None,
                })
                return "failed", None

        try:
            now_url = str(await self.browser.evaluate_script("window.location.href"))
            now_snapshot = await self.browser.get_interaction_snapshot()
            destination = await self._auth_destination(
                current_url=now_url,
                controls=now_snapshot.get("controls", []),
                override=login_url,
                kind="login",
            )
            authenticated, _ = await submit_auth("login", destination, "login")
            if authenticated:
                return "authenticated", str(
                    await self.browser.evaluate_script("window.location.href")
                )
            return "failed", None
        except Exception as exc:
            checks.append({
                "name": "Login flow",
                "action_type": "auth",
                "target": "login",
                "status": "failed",
                "duration_ms": 0,
                "url_before": start_url or current_url,
                "url_after": str(await self.browser.evaluate_script("window.location.href")),
                "errors": [str(exc)],
                "screenshot": None,
            })
            return "failed", None

    async def _capture_evidence(
        self,
        evidence_dir: Path,
        screenshots: List[str],
        filename: str,
    ) -> str:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        path = evidence_dir / filename
        await self.browser.wait_for_page_ready()
        await self.browser.capture_screenshot(str(path))
        path_parts = path.as_posix().split("/")
        if "static" in path_parts:
            reference = "/".join(path_parts[path_parts.index("static"):])
        else:
            reference = f"static/functionality/{evidence_dir.name}/{filename}"
        screenshots.append(reference)
        return reference

    @staticmethod
    def _snapshot_signature(snapshot: Dict[str, Any]) -> tuple[str, str, str]:
        controls = snapshot.get("controls", [])
        control_text = "|".join(
            f"{item.get('tag')}:{item.get('text')}:{item.get('href')}:{item.get('form_submit')}"
            for item in controls
            if isinstance(item, dict)
        )
        return (
            str(snapshot.get("url", "")),
            str(snapshot.get("title", "")),
            f"{snapshot.get('page_text', '')}|{snapshot.get('visible_dialog_count', 0)}|{control_text}",
        )

    async def run_functional_test(
        self,
        url: str,
        *,
        auth_mode: Literal["none", "login", "register_and_login"] = "none",
        test_email: str | None = None,
        test_password: str | None = None,
        test_username: str | None = None,
        login_url: str | None = None,
        signup_url: str | None = None,
        max_actions: int = 8,
        evidence_dir: str | Path = "static/functionality",
    ) -> Dict[str, Any]:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("A valid HTTP or HTTPS URL is required.")
        if not 1 <= max_actions <= 12:
            raise ValueError("max_actions must be between 1 and 12.")

        evidence_path = Path(evidence_dir)
        screenshots: List[str] = []
        checks: List[Dict[str, Any]] = []
        initial_event_index = self.browser.error_event_count()
        initial_start = time.monotonic()
        await self.browser.navigate(url)
        initial_snapshot = await self.browser.get_interaction_snapshot()
        initial_url = str(initial_snapshot.get("url") or url)
        initial_screenshot = await self._capture_evidence(
            evidence_path, screenshots, "initial.png"
        )
        initial_errors = self.browser.get_error_events(initial_event_index)
        checks.append({
            "name": "Initial page rendered",
            "action_type": "render",
            "target": initial_url,
            "status": "failed" if initial_errors else "passed",
            "duration_ms": int((time.monotonic() - initial_start) * 1000),
            "url_before": url,
            "url_after": initial_url,
            "errors": [event.get("message", "Browser error") for event in initial_errors],
            "screenshot": initial_screenshot,
        })
        initial_page = {
            "url": initial_url,
            "snapshot": initial_snapshot,
        }

        auth_status, authenticated_url = await self._run_auth_flow(
            url=initial_url,
            auth_mode=auth_mode,
            test_email=test_email,
            test_password=test_password,
            test_username=test_username,
            login_url=login_url,
            signup_url=signup_url,
            evidence_dir=evidence_path,
            screenshots=screenshots,
            checks=checks,
        )
        pages = [initial_page]
        if authenticated_url and authenticated_url != initial_url:
            await self.browser.navigate(authenticated_url)
            pages.append({
                "url": authenticated_url,
                "snapshot": await self.browser.get_interaction_snapshot(),
            })
        elif authenticated_url and auth_status == "authenticated":
            pages.append({
                "url": authenticated_url,
                "snapshot": await self.browser.get_interaction_snapshot(),
            })

        actions_attempted = 0
        visited: set[str] = set()
        unsafe_terms = re.compile(
            r"\b(delete|remove|destroy|drop|reset|pay|purchase|checkout|logout|sign[\s-]*out|"
            r"submit|save|update|create|add|send|upload|invite|publish|confirm|apply|"
            r"subscribe|follow|comment|post|bookmark|favorite|like|join)\b",
            re.IGNORECASE,
        )
        for page in pages:
            source_url = page["url"]
            await self.browser.navigate(source_url)
            source_url = str(await self.browser.evaluate_script("window.location.href"))
            snapshot = await self.browser.get_interaction_snapshot()
            controls = snapshot.get("controls", [])
            candidates: List[Dict[str, Any]] = []
            for control in controls:
                if not isinstance(control, dict):
                    continue
                tag = str(control.get("tag", "")).lower()
                if control.get("disabled"):
                    continue
                text = self._visible_control_text(control)
                href = str(control.get("href") or "")
                selector = str(control.get("selector") or "")
                role = str(control.get("role") or "")
                if tag == "a":
                    if href.lower().startswith(("mailto:", "tel:")):
                        checks.append(self._skipped_check(
                            "Link", href, source_url, "mailto/tel links are not opened."
                        ))
                        continue
                    if href and not self._same_origin(source_url, href):
                        checks.append(self._skipped_check(
                            "Link", href, source_url, "Off-origin navigation is not tested."
                        ))
                        continue
                if unsafe_terms.search(text):
                    checks.append(self._skipped_check(
                        "Control", text or selector, source_url,
                        "Destructive, account-ending, or payment-related action.",
                    ))
                    continue
                if control.get("form_submit"):
                    checks.append(self._skipped_check(
                        "Form submit", text or selector, source_url,
                        "Form submissions are not triggered by the automatic crawl.",
                    ))
                    continue
                if tag in {"input", "textarea"} and control.get("fillable") and (
                    str(control.get("type", "")).lower() == "search"
                    or re.search(r"\bsearch\b", text, re.IGNORECASE)
                ):
                    action_type = "search"
                elif tag == "a" and href:
                    action_type = "link"
                elif tag == "button" or role == "button":
                    action_type = "button"
                else:
                    continue
                key = f"{action_type}|{href or selector}|{text.lower()}"
                if key in visited:
                    continue
                visited.add(key)
                control["action_type"] = action_type
                candidates.append(control)

            for control in candidates:
                if actions_attempted >= max_actions:
                    break
                actions_attempted += 1
                action_type = str(control["action_type"])
                selector = str(control.get("selector") or "")
                target = str(control.get("href") or control.get("text") or selector)
                before_url = str(await self.browser.evaluate_script("window.location.href"))
                event_start = self.browser.error_event_count()
                start = time.monotonic()
                before_snapshot = await self.browser.get_interaction_snapshot()
                errors: List[str] = []
                action_succeeded = False
                try:
                    if action_type == "search":
                        await self.browser.fill_input(selector, "Aspen test")
                    else:
                        await self.browser.click_element(selector)
                    await self.browser.wait_for_page_ready()
                    action_succeeded = True
                except Exception as exc:
                    errors.append(str(exc))

                after_url = str(await self.browser.evaluate_script("window.location.href"))
                stayed_on_origin = self._same_origin(source_url, after_url)
                if stayed_on_origin:
                    after_snapshot = await self.browser.get_interaction_snapshot()
                    changed = (
                        self._snapshot_signature(before_snapshot)
                        != self._snapshot_signature(after_snapshot)
                    )
                else:
                    after_snapshot = {}
                    changed = True
                    errors.append("Action navigated off the target origin; inspection stopped.")
                new_errors = self.browser.get_error_events(event_start)
                errors.extend(
                    event.get("message", "Browser error") for event in new_errors
                )
                status = (
                    "passed"
                    if action_succeeded and changed and stayed_on_origin and not new_errors
                    else "failed"
                )
                screenshot = None
                if stayed_on_origin and (changed or status == "failed"):
                    screenshot = await self._capture_evidence(
                        evidence_path,
                        screenshots,
                        f"action-{actions_attempted}-{status}.png",
                    )
                checks.append({
                    "name": f"{action_type.title()}: {str(control.get('text') or target)[:100]}",
                    "action_type": action_type,
                    "target": target,
                    "status": status,
                    "duration_ms": int((time.monotonic() - start) * 1000),
                    "url_before": before_url,
                    "url_after": after_url,
                    "errors": errors,
                    "screenshot": screenshot,
                    "state_changed": changed,
                })
                if after_url != source_url:
                    try:
                        await self.browser.navigate(source_url)
                    except Exception as exc:
                        checks.append({
                            "name": "Restore base page",
                            "action_type": "restore",
                            "target": source_url,
                            "status": "failed",
                            "duration_ms": 0,
                            "url_before": after_url,
                            "url_after": str(await self.browser.evaluate_script("window.location.href")),
                            "errors": [str(exc)],
                            "screenshot": None,
                        })
                else:
                    await self.browser.navigate(source_url)
            if actions_attempted >= max_actions:
                break

        passed = sum(check.get("status") == "passed" for check in checks)
        failed = sum(check.get("status") == "failed" for check in checks)
        skipped = sum(check.get("status") == "skipped" for check in checks)
        all_errors = self.browser.get_error_events()
        console_count = sum(
            event.get("type") in {"console", "pageerror"} for event in all_errors
        )
        network_count = sum(event.get("type") == "network" for event in all_errors)
        status = (
            "completed" if failed == 0
            else "partially_completed" if passed > 0
            else "failed"
        )
        results = [
            {
                "status": (
                    "success" if check["status"] == "passed"
                    else "error" if check["status"] == "failed"
                    else "skipped"
                ),
                "action": check["action_type"],
                "step_index": index,
                "message": "; ".join(check.get("errors", []))
                or check.get("target", check["name"]),
                "url": check.get("url_after"),
                "screenshot": check.get("screenshot"),
            }
            for index, check in enumerate(checks, start=1)
        ]
        return {
            "status": status,
            "agent": "functionality",
            "workflow_mode": "automated",
            "url": url,
            "page_title": initial_snapshot.get("title", ""),
            "summary": {
                "total_checks": len(checks),
                "passed": passed,
                "failed": failed,
                "skipped": skipped,
                "console_error_count": console_count,
                "network_error_count": network_count,
                "auth_status": auth_status,
            },
            "steps": checks,
            "checks": checks,
            "results": results,
            "screenshot": initial_screenshot,
            "screenshots": screenshots,
        }

    async def run_custom_workflow(
        self,
        url: str,
        steps: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("A valid HTTP or HTTPS URL is required.")
        if not steps:
            raise ValueError("Custom workflow requires at least one step.")

        await self.browser.navigate(url)
        results = await self.run_workflow(steps)
        checks = []
        for index, result in enumerate(results):
            action = str(result.get("action", steps[index].get("action", "custom")))
            errors = (
                [str(result["message"])]
                if result.get("status") == "error" and result.get("message")
                else []
            )
            current_url = str(
                result.get("url")
                or await self.browser.evaluate_script("window.location.href")
            )
            checks.append({
                "name": f"Custom {action.replace('_', ' ').title()}",
                "action_type": action,
                "target": (
                    result.get("target")
                    or result.get("selector")
                    or result.get("text")
                    or result.get("url")
                    or result.get("milliseconds")
                    or ""
                ),
                "status": "passed" if result.get("status") == "success" else "failed",
                "duration_ms": result.get("duration_ms", 0),
                "url_before": url if index == 0 else checks[index - 1]["url_after"],
                "url_after": current_url,
                "errors": errors,
                "screenshot": result.get("path"),
            })

        passed = sum(check["status"] == "passed" for check in checks)
        failed = len(checks) - passed
        errors = self.browser.get_error_events()
        return {
            "status": (
                "completed" if failed == 0
                else "partially_completed" if passed > 0
                else "failed"
            ),
            "agent": "functionality",
            "workflow_mode": "custom",
            "url": url,
            "summary": {
                "total_checks": len(checks),
                "passed": passed,
                "failed": failed,
                "skipped": 0,
                "console_error_count": sum(
                    event.get("type") in {"console", "pageerror"} for event in errors
                ),
                "network_error_count": sum(
                    event.get("type") == "network" for event in errors
                ),
                "auth_status": "not_requested",
            },
            "steps": checks,
            "checks": checks,
            "results": results,
            "screenshot": None,
            "screenshots": [
                result["path"] for result in results if result.get("path")
            ],
        }

    @staticmethod
    def _skipped_check(
        name: str,
        target: str,
        url: str,
        reason: str,
    ) -> Dict[str, Any]:
        return {
            "name": name,
            "action_type": "skipped",
            "target": target,
            "status": "skipped",
            "duration_ms": 0,
            "url_before": url,
            "url_after": url,
            "errors": [],
            "reason": reason,
            "screenshot": None,
        }

    async def generate_test_steps(
        self,
        url: str,
        objective: str,
        max_steps: int = 8
    ) -> Dict[str, Any]:

        parsed = urlparse(url)

        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("A valid HTTP or HTTPS URL is required.")

        if not objective.strip():
            raise ValueError("A testing objective is required.")

        if not 1 <= max_steps <= 12:
            raise ValueError("max_steps must be between 1 and 12.")

        await self.browser.navigate(url)

        snapshot = await self.browser.get_interaction_snapshot()

        if not isinstance(snapshot, dict):
            raise RuntimeError("Browser returned an invalid page snapshot.")

        page_context = {
            "url": snapshot.get("url", url),
            "title": snapshot.get("title", ""),
            "headings": snapshot.get("headings", []),
            "controls": snapshot.get("controls", [])[:40],
            "page_text": str(snapshot.get("page_text", ""))[:5000]
        }

        prompt = f"""
Generate a practical browser functionality test plan.

Target URL:
{url}

Testing objective:
{objective}

Current page information:
{json.dumps(page_context, ensure_ascii=False, default=str)}

Requirements:

- Generate at most {max_steps} steps.
- Use only these actions: navigate, click, fill, screenshot.
- Start with a navigate action using the target URL.
- Use selectors that exist in the supplied page controls.
- Only fill safe, ordinary text inputs with harmless sample data.
- Never submit forms, make purchases, perform payments,
  delete data, change account settings or enter sensitive information.
- Do not invent selectors or assume controls that are not present.
- Include screenshots when useful as evidence.
- Keep the tests relevant to the stated objective.
- Return executable steps with the required action parameters.
"""

        llm_service = GeminiLLMService()

        plan = await llm_service.generate_structured(
            prompt=prompt,
            output_schema=GeneratedTestPlan,
            system_instruction=(
                "You are a software QA engineer. "
                "Generate concise, safe, evidence-based browser test plans. "
                "Never invent page controls."
            )
        )

        steps = [step.model_dump() for step in plan.steps]

        return {
            "url": url,
            "objective": plan.objective,
            "steps": steps,
            "step_count": len(steps),
            "generated_by": "gemini"
        }

    async def run_workflow(
        self,
        steps: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:

        results = []

        for index, step in enumerate(steps, start=1):

            action_type = step.get("action")
            params = step.get("params", {})
            started_at = time.monotonic()

            print(
                f"Executing step {index}: "
                f"{action_type} with params {params}"
            )

            if action_type == "screenshot":
                await self.browser.wait_for_page_ready()

            result = await self.executor.execute_action(
                action_type,
                params
            )

            result["step_index"] = index
            result["duration_ms"] = int((time.monotonic() - started_at) * 1000)
            results.append(result)
            if result.get("status") == "success" and action_type in {"click", "fill"}:
                try:
                    await self.browser.wait_for_page_ready()
                except Exception as exc:
                    result["status"] = "error"
                    result["message"] = str(exc)

        return results

    async def analyze_failures(
        self,
        url: str,
        steps: List[Dict[str, Any]],
        results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:

        failures = [
            {
                "step_index": index,
                "step": steps[index - 1] if index <= len(steps) else {},
                "result": result
            }
            for index, result in enumerate(results, start=1)
            if result.get("status") == "error"
        ]

        if not failures:
            return {
                "status": "no_failures",
                "overall_assessment": "All functionality steps succeeded.",
                "failures": []
            }

        prompt = f"""
Analyze the following browser functionality test failures.

Website:
{url}

Failed steps and execution results:
{json.dumps(failures, ensure_ascii=False, indent=2, default=str)}

For each failure:

- Identify the most likely cause based on the available evidence.
- Explain why the action may have failed.
- Recommend a specific next debugging or corrective step.
- Refer to the original step index.
- Do not invent browser behaviour or claim certainty without evidence.

Provide an overall assessment and structured failure insights.
"""

        try:

            llm_service = GeminiLLMService()

            analysis = await llm_service.generate_structured(
                prompt=prompt,
                output_schema=FailureAnalysis,
                system_instruction=(
                    "You are an experienced software debugging engineer. "
                    "Analyze execution evidence carefully. "
                    "Distinguish confirmed errors from likely causes."
                )
            )

            return {
                "status": "completed",
                **analysis.model_dump()
            }

        except LLMServiceError as exc:

            return {
                "status": "unavailable",
                "overall_assessment": (
                    "Failure analysis could not be completed because "
                    "the LLM service was unavailable."
                ),
                "failures": [],
                "error": type(exc).__name__
            }
