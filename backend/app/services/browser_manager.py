import asyncio
import json
import subprocess
import urllib.request
from typing import Optional, Dict, Any

import websockets
import os
import shutil
import base64
import time
import tempfile


class BrowserManager:

    def __init__(self, headless: bool = False, debugging_port: int = 9222):
        self.headless = headless
        self.debugging_port = debugging_port
        self.browser_process: Optional[subprocess.Popen] = None
        self.websocket = None
        self._message_id = 0
        self._cdp_events: list[Dict[str, Any]] = []
        self._inflight_requests: Dict[str, str] = {}
        self._dom_content_loaded = False
        self._lifecycle_events_enabled = False
        self._current_frame_url = ""
        self.profile_dir = tempfile.mkdtemp(prefix="aspen_chrome_")

    def _get_next_id(self) -> int:
        self._message_id += 1
        return self._message_id

    async def start(self):
        chrome_path = (
            os.getenv("CHROME_PATH")
            or shutil.which("chromium")
            or shutil.which("chromium-browser")
            or shutil.which("google-chrome")
            or shutil.which("chrome")
        )

        if not chrome_path or not os.path.isfile(chrome_path):
            raise FileNotFoundError(
                f"Chrome/Chromium executable not found: {chrome_path}. "
                "Set CHROME_PATH to the browser executable."
            )

        args = [
            chrome_path,
            f"--remote-debugging-port={self.debugging_port}",
            "--no-first-run",
            "--no-default-browser-check",
            f"--user-data-dir={self.profile_dir}",
            "--disable-dev-shm-usage",
            "about:blank",
        ]

        if self.headless:
            args.append("--headless=new")

        if os.name != "nt":
            args.extend([
                "--no-sandbox",
                "--disable-setuid-sandbox",
            ])

        self.browser_process = subprocess.Popen(
            args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        await asyncio.sleep(3)

        ws_url = self._get_websocket_target_url()

        if not ws_url:
            await self.stop()
            raise RuntimeError(
                "Could not retrieve Chrome DevTools Protocol WebSocket URL."
            )

        self.websocket = await websockets.connect(ws_url)

    def _get_websocket_target_url(self) -> Optional[str]:
        try:
            url = f"http://127.0.0.1:{self.debugging_port}/json"

            with urllib.request.urlopen(url, timeout=3) as response:
                data = json.loads(response.read().decode())

                for target in data:
                    if target.get("type") == "page":
                        return target.get("webSocketDebuggerUrl")

        except Exception as e:
            print(f"Error fetching browser targets: {e}")

        return None

    async def send_command(
        self,
        method: str,
        params: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:

        if not self.websocket:
            raise RuntimeError(
                "Browser session is not active. Call start() first."
            )

        msg_id = self._get_next_id()

        payload = {
            "id": msg_id,
            "method": method,
            "params": params or {}
        }

        await self.websocket.send(json.dumps(payload))

        while True:
            response_str = await self.websocket.recv()
            response = json.loads(response_str)

            if "method" in response:
                self._record_cdp_event(response)

            if response.get("id") == msg_id:
                if "error" in response:
                    raise RuntimeError(
                        f"CDP Error for {method}: {response['error']}"
                    )

                return response.get("result", {})

    def _record_cdp_event(self, event: Dict[str, Any]) -> None:
        method = event.get("method")
        params = event.get("params", {})

        if method == "Network.requestWillBeSent":
            request_id = params.get("requestId")
            request = params.get("request", {})
            if request_id:
                self._inflight_requests[request_id] = request.get("url", "")
        elif method == "Network.loadingFinished":
            self._inflight_requests.pop(params.get("requestId"), None)
        elif method == "Page.frameNavigated":
            frame = params.get("frame", {})
            if not frame.get("parentId"):
                frame_url = frame.get("url", "")
                if frame_url != self._current_frame_url:
                    self._dom_content_loaded = False
                    self._current_frame_url = frame_url
        elif method == "Page.navigatedWithinDocument":
            self._dom_content_loaded = True
        elif method == "Page.lifecycleEvent" and params.get("name") == "DOMContentLoaded":
            self._dom_content_loaded = True

        entry = None
        if method == "Runtime.consoleAPICalled" and params.get("type") == "error":
            details = params.get("args", [])
            message = " ".join(
                str(item.get("value", item.get("description", "")))
                for item in details
                if isinstance(item, dict)
            ).strip()
            entry = {"type": "console", "message": message or "console.error"}
        elif method == "Runtime.exceptionThrown":
            details = params.get("exceptionDetails", {})
            exception = details.get("exception", {})
            entry = {
                "type": "pageerror",
                "message": exception.get("description")
                or details.get("text")
                or "Uncaught page exception",
            }
        elif method == "Network.responseReceived":
            response = params.get("response", {})
            status = response.get("status", 0)
            if isinstance(status, (int, float)) and status >= 400:
                entry = {
                    "type": "network",
                    "status": int(status),
                    "url": response.get("url", ""),
                    "message": f"HTTP {int(status)} response",
                }
        elif method == "Network.loadingFailed":
            error_text = params.get("errorText", "Network request failed")
            if error_text != "net::ERR_ABORTED":
                entry = {
                    "type": "network",
                    "url": self._inflight_requests.get(params.get("requestId"), ""),
                    "message": error_text,
                }
            self._inflight_requests.pop(params.get("requestId"), None)

        if entry:
            self._cdp_events.append(entry)
            if len(self._cdp_events) > 500:
                del self._cdp_events[:-500]

    def get_error_events(self, start: int = 0) -> list[Dict[str, Any]]:
        return [dict(event) for event in self._cdp_events[start:]]

    def error_event_count(self) -> int:
        return len(self._cdp_events)

    async def stop(self):
        if self.websocket:
            await self.websocket.close()
            self.websocket = None

        if self.browser_process:
            self.browser_process.terminate()
            self.browser_process.wait()
            self.browser_process = None

        shutil.rmtree(self.profile_dir, ignore_errors=True)

    async def navigate(self, url: str):
        await self.send_command("Page.enable")
        self._dom_content_loaded = False
        result = await self.send_command(
            "Page.navigate",
            {"url": url}
        )
        if result.get("errorText"):
            raise RuntimeError(f"Navigation failed: {result['errorText']}")
        await self.wait_for_page_ready()

    async def wait_for_page_ready(self) -> None:
        ready_deadline = time.monotonic() + 15
        while time.monotonic() < ready_deadline:
            ready_state = await self.evaluate_script("document.readyState")
            if (
                self._dom_content_loaded
                or ready_state == "complete"
                or (
                    not self._lifecycle_events_enabled
                    and ready_state == "interactive"
                )
            ):
                break
            await asyncio.sleep(0.1)
        else:
            raise TimeoutError("Page did not reach DOMContentLoaded readiness.")

        network_idle_deadline = time.monotonic() + 4
        idle_since = None
        while time.monotonic() < network_idle_deadline:
            if not self._inflight_requests:
                idle_since = idle_since or time.monotonic()
                if time.monotonic() - idle_since >= 0.5:
                    break
            else:
                idle_since = None
            await asyncio.sleep(0.1)

        await self.evaluate_script("""
            Promise.race([
                (async () => {
                    const selectors = [
                        '[aria-busy="true"]',
                        '.spinner',
                        '.skeleton',
                        '[data-loading="true"]'
                    ];
                    const isLoading = () => selectors.some(selector =>
                        Array.from(document.querySelectorAll(selector)).some(el => {
                            const style = getComputedStyle(el);
                            const rect = el.getBoundingClientRect();
                            return style.display !== "none"
                                && style.visibility !== "hidden"
                                && Number(style.opacity) > 0
                                && rect.width > 0
                                && rect.height > 0;
                        })
                    );
                    while (isLoading()) {
                        await new Promise(resolve => setTimeout(resolve, 100));
                    }
                })(),
                new Promise(resolve => setTimeout(resolve, 4000))
            ]).then(() => true);
        """)
        await self.evaluate_script("""
            Promise.race([
                Promise.race([
                    document.fonts ? document.fonts.ready.catch(() => true) : Promise.resolve(),
                    new Promise(resolve => setTimeout(resolve, 3000))
                ]).then(() => new Promise(resolve =>
                    requestAnimationFrame(() => requestAnimationFrame(resolve))
                )).then(() => new Promise(resolve => setTimeout(resolve, 150))),
                new Promise(resolve => setTimeout(resolve, 4000))
            ]);
        """)

    async def evaluate_script(self, expression: str) -> Any:
        result = await self.send_command(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": True
            }
        )

        if result.get("exceptionDetails"):
            raise RuntimeError(
                f"JavaScript execution failed: {result['exceptionDetails']}"
            )

        remote_result = result.get("result", {})

        if remote_result.get("type") == "undefined":
            return None

        return remote_result.get("value")

    async def get_page_title(self) -> str:
        title = await self.evaluate_script("document.title")
        return title or ""

    async def capture_screenshot(self, filepath: str):
        result = await self.send_command(
            "Page.captureScreenshot",
            {"format": "png"}
        )

        data = result.get("data")

        if not data:
            raise RuntimeError("Browser did not return screenshot image data.")

        binary_data = base64.b64decode(data)

        directory = os.path.dirname(
            os.path.abspath(filepath)
        )

        os.makedirs(directory, exist_ok=True)

        with open(filepath, "wb") as f:
            f.write(binary_data)

    async def inspect_dom(self) -> Dict[str, Any]:

        script = """
        (() => {
            const getElements = (selector, mapper) =>
                Array.from(document.querySelectorAll(selector)).map(mapper);

            return {
                title: document.title,
                url: window.location.href,

                buttons: getElements(
                    'button, input[type="submit"], input[type="button"]',
                    (el, idx) => ({
                        tag: el.tagName.toLowerCase(),
                        text: el.innerText || el.value || '',
                        selector: `button:nth-of-type(${idx + 1})`,
                        enabled: !el.disabled
                    })
                ),

                inputs: getElements(
                    'input:not([type="submit"]):not([type="button"]), textarea',
                    el => ({
                        type: el.type || 'text',
                        name: el.name || '',
                        placeholder: el.placeholder || ''
                    })
                ),

                links: getElements(
                    'a[href]',
                    el => ({
                        text: el.innerText.trim(),
                        href: el.href
                    })
                )
            };
        })();
        """

        result = await self.evaluate_script(script)

        return result or {
            "title": "",
            "url": "",
            "buttons": [],
            "inputs": [],
            "links": []
        }

    async def get_interaction_snapshot(self) -> Dict[str, Any]:

        script = """
        (() => {
            const isVisible = (el) => {
                const style = getComputedStyle(el);
                const rect = el.getBoundingClientRect();

                return style.display !== "none"
                    && style.visibility !== "hidden"
                    && Number(style.opacity) > 0
                    && rect.width > 0
                    && rect.height > 0;
            };

            const getSelector = (el) => {
                if (el.id) {
                    return `#${CSS.escape(el.id)}`;
                }

                const parts = [];
                let current = el;

                while (
                    current &&
                    current.nodeType === Node.ELEMENT_NODE &&
                    current !== document.documentElement
                ) {
                    let part = current.tagName.toLowerCase();
                    const parent = current.parentElement;

                    if (!parent) break;

                    const siblings = Array.from(parent.children)
                        .filter(child => child.tagName === current.tagName);

                    if (siblings.length > 1) {
                        part += `:nth-of-type(${
                            siblings.indexOf(current) + 1
                        })`;
                    }

                    parts.unshift(part);
                    current = parent;
                }

                return parts.join(" > ");
            };

            const controls = Array.from(
                document.querySelectorAll(
                    "button, a, input, textarea, select, " +
                    "[role='button'], summary"
                )
            )
            .filter(isVisible)
            .slice(0, 60)
            .map(el => {
                const type = (el.type || "").toLowerCase();

                const text = (
                    el.innerText ||
                    el.textContent ||
                    el.getAttribute("aria-label") ||
                    el.getAttribute("title") ||
                    el.placeholder ||
                    el.value ||
                    ""
                ).replace(/\\s+/g, " ").trim().slice(0, 150);

                const sensitiveName =
                    /password|email|phone|address|card|payment|token|secret|otp/i
                    .test(
                        `${el.name || ""} ${el.id || ""} ${el.placeholder || ""}`
                    );

                const fillable = (
                    (
                        (el.tagName === "INPUT" &&
                            ["text", "search"].includes(type)) ||
                        el.tagName === "TEXTAREA"
                    ) &&
                    !el.disabled &&
                    !el.readOnly &&
                    !sensitiveName
                );

                return {
                    selector: getSelector(el),
                    tag: el.tagName.toLowerCase(),
                    role: el.getAttribute("role") || "",
                    type,
                    text,
                    href: el.href || null,
                    disabled: Boolean(el.disabled),
                    form_submit: Boolean(
                        (el.tagName === "BUTTON" && el.type === "submit") ||
                        (el.tagName === "INPUT" && ["submit", "image"].includes(type))
                    ),
                    fillable
                };
            });

            return {
                title: document.title,
                url: window.location.href,

                viewport: {
                    width: window.innerWidth,
                    height: window.innerHeight
                },

                scroll: {
                    x: window.scrollX,
                    y: window.scrollY,
                    height: document.documentElement.scrollHeight
                },

                headings: Array.from(
                    document.querySelectorAll("h1, h2, h3")
                )
                .filter(isVisible)
                .map(el => ({
                    level: el.tagName.toLowerCase(),
                    text: el.innerText.trim().slice(0, 200)
                }))
                .slice(0, 30),

                page_text: (document.body.innerText || "")
                    .replace(/\\s+/g, " ")
                    .slice(0, 5000),
                visible_dialog_count: Array.from(
                    document.querySelectorAll("dialog, [role='dialog'], [aria-modal='true']")
                ).filter(isVisible).length,

                controls
            };
        })();
        """

        result = await self.evaluate_script(script)

        if not isinstance(result, dict):
            raise RuntimeError(
                "Could not retrieve the browser interaction snapshot."
            )

        return result

    async def click_element(self, selector: str) -> Dict[str, Any]:

        selector_json = json.dumps(selector)

        element = await self.evaluate_script(f"""
            (() => {{
                const el = document.querySelector({selector_json});

                if (!el) {{
                    return {{ error: "Element not found" }};
                }}

                if (el.disabled) {{
                    return {{ error: "Element is disabled" }};
                }}

                el.scrollIntoView({{
                    behavior: "instant",
                    block: "center"
                }});

                const rect = el.getBoundingClientRect();

                return {{
                    x: rect.left + rect.width / 2,
                    y: rect.top + rect.height / 2
                }};
            }})()
        """)

        if not element or "error" in element:
            raise RuntimeError(
                element.get("error", "Unable to locate element")
            )

        x = element["x"]
        y = element["y"]

        await self.send_command(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseMoved",
                "x": x,
                "y": y
            }
        )

        await self.send_command(
            "Input.dispatchMouseEvent",
            {
                "type": "mousePressed",
                "x": x,
                "y": y,
                "button": "left",
                "clickCount": 1
            }
        )

        await self.send_command(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseReleased",
                "x": x,
                "y": y,
                "button": "left",
                "clickCount": 1
            }
        )

        return {
            "success": True,
            "selector": selector
        }

    async def fill_input(
        self,
        selector: str,
        value: str
    ) -> Dict[str, Any]:

        selector_json = json.dumps(selector)
        value_json = json.dumps(value)

        result = await self.evaluate_script(f"""
            (() => {{
                const el = document.querySelector({selector_json});

                if (!el) {{
                    return {{ error: "Input not found" }};
                }}

                if (
                    !el.matches("input, textarea") ||
                    el.disabled ||
                    el.readOnly
                ) {{
                    return {{ error: "Element cannot be filled" }};
                }}

                const prototype = el instanceof HTMLTextAreaElement
                    ? HTMLTextAreaElement.prototype
                    : HTMLInputElement.prototype;

                const setter = Object.getOwnPropertyDescriptor(
                    prototype,
                    "value"
                )?.set;

                if (!setter) {{
                    return {{ error: "Native value setter unavailable" }};
                }}

                el.focus();
                setter.call(el, {value_json});

                el.dispatchEvent(
                    new Event("input", {{ bubbles: true }})
                );

                el.dispatchEvent(
                    new Event("change", {{ bubbles: true }})
                );

                return {{
                    success: true,
                    value: el.value
                }};
            }})()
        """)

        if not result or not result.get("success"):
            raise RuntimeError(
                result.get("error", "Unable to fill input")
            )

        return {
            "success": True,
            "selector": selector
        }

    async def scroll_page(
        self,
        direction: str = "down",
        amount: int = 500
    ) -> Dict[str, Any]:

        if direction not in {"up", "down"}:
            raise ValueError("Direction must be 'up' or 'down'.")

        if amount <= 0:
            raise ValueError("Scroll amount must be positive.")

        distance = amount if direction == "down" else -amount

        return await self.evaluate_script(f"""
            (() => {{
                window.scrollBy({{
                    top: {distance},
                    behavior: "instant"
                }});

                return {{
                    scrollY: window.scrollY,
                    scrollHeight: document.documentElement.scrollHeight
                }};
            }})()
        """)

    async def enable_monitoring(self):
        await self.send_command("Network.enable")
        await self.send_command("Log.enable")
        await self.send_command("Runtime.enable")
        await self.send_command("Page.enable")
        await self.send_command(
            "Page.setLifecycleEventsEnabled",
            {"enabled": True}
        )
        self._lifecycle_events_enabled = True

    async def get_console_errors(self) -> list:
        return [
            event for event in self._cdp_events
            if event.get("type") in {"console", "pageerror"}
        ]

    async def check_broken_links(self) -> list:

        script = """
        Array.from(document.querySelectorAll('a[href]')).map(a => a.href)
        """

        links = await self.evaluate_script(script) or []

        broken = []

        return broken
