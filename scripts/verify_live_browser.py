"""Automated live-browser verification & screenshot capture via Chrome DevTools Protocol."""

from __future__ import annotations

import asyncio
import base64
import csv
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import websockets

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.config import DEFAULT_DATASET_PATH  # noqa: E402

SCREENSHOTS_DIR = PROJECT_ROOT / "assets" / "screenshots"
CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]


class CDPClient:
    """Minimal asyncio Chrome DevTools Protocol client over WebSocket."""

    def __init__(self, ws: Any) -> None:
        self.ws = ws
        self._msg_id = 0
        self._pending: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self.console_errors: list[str] = []
        self.exceptions: list[str] = []
        self.http_errors: list[str] = []
        self._reader_task = asyncio.create_task(self._read_loop())

    async def _read_loop(self) -> None:
        try:
            async for raw in self.ws:
                msg = json.loads(raw)
                if "id" in msg and msg["id"] in self._pending:
                    fut = self._pending.pop(msg["id"])
                    if not fut.done():
                        fut.set_result(msg)
                elif "method" in msg:
                    method = msg["method"]
                    params = msg.get("params", {})
                    if method == "Runtime.consoleAPICalled" and params.get("type") == "error":
                        args = [a.get("value", a.get("description", "")) for a in params.get("args", [])]
                        self.console_errors.append(" ".join(str(x) for x in args))
                    elif method == "Runtime.exceptionThrown":
                        details = params.get("exceptionDetails", {})
                        self.exceptions.append(details.get("text", str(details)))
                    elif method == "Network.responseReceived":
                        resp = params.get("response", {})
                        if resp.get("status", 200) >= 400:
                            self.http_errors.append(f"{resp.get('status')} {resp.get('url')}")
        except asyncio.CancelledError:
            return
        except Exception:  # noqa: BLE001
            return

    async def call(self, method: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        self._msg_id += 1
        cid = self._msg_id
        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending[cid] = fut
        await self.ws.send(json.dumps({"id": cid, "method": method, "params": params or {}}))
        res = await asyncio.wait_for(fut, timeout=20.0)
        if "error" in res:
            raise RuntimeError(f"CDP {method} failed: {res['error']}")
        return res.get("result", {})

    async def eval_js(self, expr: str) -> Any:
        res = await self.call(
            "Runtime.evaluate",
            {"expression": expr, "returnByValue": True, "awaitPromise": True},
        )
        return res.get("result", {}).get("value")

    async def close(self) -> None:
        self._reader_task.cancel()
        await asyncio.gather(self._reader_task, return_exceptions=True)


def _find_browser() -> Path:
    for path in CHROME_CANDIDATES:
        if path.exists():
            return path
    for binary in ("google-chrome", "chromium", "chromium-browser", "chrome", "msedge"):
        found = shutil.which(binary)
        if found:
            return Path(found)
    raise FileNotFoundError("No Chromium/Edge executable found for live browser verification.")


def _wait_http_ready(url: str, timeout: float = 25.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            r = requests.get(url, timeout=1.5)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.4)
    raise TimeoutError(f"Timed out waiting for {url}")


async def _wait_for_streamlit_idle(cdp: CDPClient, timeout: float = 45.0) -> None:
    deadline = time.time() + timeout
    last_state: Any = None
    while time.time() < deadline:
        last_state = await cdp.eval_js(
            """(() => {
                const metrics = document.querySelectorAll('div[data-testid="stMetric"]').length;
                const status = document.querySelector('div[data-testid="stStatusWidget"]');
                const statusText = status && status.innerText ? status.innerText.trim() : '';
                const bodyLen = document.body ? document.body.innerText.trim().length : 0;
                const exc = Array.from(document.querySelectorAll('div[data-testid="stException"]')).map(e => e.innerText.trim());
                return { metrics, statusText, bodyLen, exc };
            })()"""
        )
        if last_state and last_state.get("exc"):
            raise RuntimeError(f"Streamlit rendered an exception: {last_state['exc']}")
        if last_state and last_state.get("metrics", 0) >= 5 and not last_state.get("statusText"):
            await asyncio.sleep(1.5)
            return
        await asyncio.sleep(0.5)
    raise TimeoutError(
        f"Streamlit app did not finish rendering metrics within {timeout}s. "
        f"state={last_state}, console_errors={cdp.console_errors}, http_errors={cdp.http_errors}"
    )


async def _capture_png(cdp: CDPClient, out_path: Path, full_page: bool = False) -> None:
    if full_page:
        metrics = await cdp.call("Page.getLayoutMetrics")
        content = metrics.get("cssContentSize") or metrics.get("contentSize") or {}
        scroll_h = await cdp.eval_js(
            """(() => {
                const block = document.querySelector('div[data-testid="stMainBlockContainer"]');
                const blockH = block ? Math.ceil(block.getBoundingClientRect().height + 120) : 0;
                const candidates = [
                    document.documentElement.scrollHeight,
                    document.body.scrollHeight,
                    document.querySelector('section[data-testid="stMain"]')?.scrollHeight || 0,
                    document.querySelector('div[data-testid="stAppViewContainer"]')?.scrollHeight || 0,
                    blockH,
                ];
                return Math.max(...candidates);
            })()"""
        )
        width = 1440
        height = int(min(max(content.get("height", 960), scroll_h or 960, 960), 4200))
        await cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False},
        )
        await asyncio.sleep(0.7)
    shot = await cdp.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": full_page})
    out_path.write_bytes(base64.b64decode(shot["data"]))
    if full_page:
        await cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": 1440, "height": 960, "deviceScaleFactor": 1, "mobile": False},
        )
        await asyncio.sleep(0.3)


async def _wait_for_upload_state(cdp: CDPClient, expected_caption_substr: str, timeout: float = 30.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    last: Any = None
    while time.time() < deadline:
        last = await cdp.eval_js(
            f"""(() => {{
                const status = document.querySelector('div[data-testid="stStatusWidget"]');
                const statusText = status && status.innerText ? status.innerText.trim() : '';
                const bodyText = document.body ? document.body.innerText : '';
                const alerts = Array.from(document.querySelectorAll('div[data-testid="stAlert"]')).map(e => e.innerText.trim());
                const metrics = Array.from(document.querySelectorAll('div[data-testid="stMetricValue"]')).map(e => e.innerText.trim());
                return {{
                    ready: !statusText && bodyText.includes({json.dumps(expected_caption_substr)}),
                    alerts,
                    metrics,
                }};
            }})()"""
        )
        if last and last.get("ready"):
            await asyncio.sleep(0.8)
            return last
        await asyncio.sleep(0.4)
    raise TimeoutError(f"Timed out waiting for state containing {expected_caption_substr!r}; last={last}")


async def _set_sidebar_upload(cdp: CDPClient, file_path: Path) -> None:
    doc = await cdp.call("DOM.getDocument", {"depth": -1})
    root_id = doc["root"]["nodeId"]
    node = await cdp.call(
        "DOM.querySelector",
        {"nodeId": root_id, "selector": 'section[data-testid="stSidebar"] input[type="file"]'},
    )
    node_id = node.get("nodeId", 0)
    if not node_id:
        raise RuntimeError("Could not locate st.file_uploader input element in sidebar DOM.")
    await cdp.call("DOM.setFileInputFiles", {"nodeId": node_id, "files": [str(file_path)]})


async def _clear_sidebar_upload(cdp: CDPClient) -> None:
    cleared = await cdp.eval_js(
        """(() => {
            const btn = document.querySelector(
                'section[data-testid="stSidebar"] [data-testid="stFileChipDeleteBtn"] button, ' +
                'section[data-testid="stSidebar"] div[data-testid="stFileUploaderFile"] button, ' +
                'section[data-testid="stSidebar"] [data-testid="stFileUploader"] button[aria-label^="Remove "]'
            );
            if (!btn) return false;
            btn.click();
            return true;
        })()"""
    )
    if not cleared:
        raise RuntimeError("Could not find file clear button inside sidebar stFileUploader.")


async def run_browser_audit(app_url: str, debug_port: int, download_dir: Path, temp_dir: Path) -> dict[str, Any]:
    SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    targets = requests.get(f"http://127.0.0.1:{debug_port}/json", timeout=5).json()
    page_target = next(t for t in targets if t.get("type") == "page")
    ws_url = page_target["webSocketDebuggerUrl"]

    async with websockets.connect(ws_url, max_size=20 * 1024 * 1024) as ws:
        cdp = CDPClient(ws)
        try:
            await cdp.call("Page.enable")
            await cdp.call("DOM.enable")
            await cdp.call("Runtime.enable")
            await cdp.call("Network.enable")
            await cdp.call(
                "Browser.setDownloadBehavior",
                {"behavior": "allow", "downloadPath": str(download_dir), "eventsEnabled": False},
            )
            await cdp.call(
                "Emulation.setDeviceMetricsOverride",
                {"width": 1440, "height": 960, "deviceScaleFactor": 1, "mobile": False},
            )
            await cdp.call("Page.navigate", {"url": app_url})
            await _wait_for_streamlit_idle(cdp)

            # Verify no Streamlit deprecation notices or exception boxes in DOM
            dom_info = await cdp.eval_js(
                """(() => {
                    const metricValues = Array.from(document.querySelectorAll('div[data-testid="stMetricValue"]')).map(e => e.innerText.trim());
                    const exceptions = Array.from(document.querySelectorAll('div[data-testid="stException"]')).map(e => e.innerText.trim());
                    const tabCandidates = Array.from(document.querySelectorAll('[role="tab"], [data-baseweb="tab"]'));
                    const tabs = [...new Set(tabCandidates.map(e => e.innerText.trim()).filter(Boolean))];
                    const plots = document.querySelectorAll('div.js-plotly-plot').length;
                    return { metricValues, exceptions, tabs, plots };
                })()"""
            )

            tab_screenshots = [
                ("Engagement Health Overview", "01_engagement_overview.png"),
                ("Burnout Risk Dashboard", "02_burnout_workload_dashboard.png"),
                ("Role & Career Stage Analysis", "03_career_stage_and_context.png"),
                ("Manager Action Panel", "04_manager_action_panel.png"),
                ("Contextual Attrition & Data Audit", "05_contextual_audit.png"),
            ]
            tab_results: dict[str, Any] = {}
            expander_verified = False
            download_verified: dict[str, Any] = {}

            for tab_name, file_name in tab_screenshots:
                clicked = await cdp.eval_js(
                    f"""(() => {{
                        const exact = Array.from(document.querySelectorAll('[role="tab"], [data-baseweb="tab"], button, p, div, span'))
                            .filter(el => el.innerText && el.innerText.trim() === {json.dumps(tab_name)});
                        const btn = exact.find(el => el.closest('[role="tab"], [data-baseweb="tab"], button')) || exact[exact.length - 1];
                        if (!btn) return false;
                        const target = btn.closest('[role="tab"], [data-baseweb="tab"], button') || btn;
                        target.scrollIntoView({{block: 'nearest', inline: 'nearest'}});
                        target.click();
                        return true;
                    }})()"""
                )
                await asyncio.sleep(1.8)
                await cdp.eval_js(
                    """(() => {
                        window.scrollTo(0, 0);
                        const m = document.querySelector('section[data-testid="stMain"]');
                        if (m) m.scrollTop = 0;
                    })()"""
                )
                await asyncio.sleep(0.5)
                plot_count = await cdp.eval_js(
                    """(() => {
                        const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                            .find(el => !el.hidden && el.offsetParent !== null);
                        if (!activePanel) return 0;
                        return activePanel.querySelectorAll('div.js-plotly-plot svg.main-svg').length;
                    })()"""
                )
                await _capture_png(cdp, SCREENSHOTS_DIR / file_name, full_page=(file_name != "01_engagement_overview.png"))
                tab_results[tab_name] = {"clicked": clicked, "rendered_plotly_svgs": plot_count}

                if tab_name == "Role & Career Stage Analysis":
                    opened = await cdp.eval_js(
                        """(() => {
                            const sum = Array.from(document.querySelectorAll('div[data-testid="stExpander"] summary'))
                                .find(el => el.innerText.includes('Demographic, Education & Performance Rating Context Tables'));
                            if (!sum) return false;
                            sum.click();
                            return true;
                        })()"""
                    )
                    await asyncio.sleep(0.6)
                    exp_text = await cdp.eval_js(
                        """(() => {
                            const exp = document.querySelector('div[data-testid="stExpander"]');
                            return exp ? exp.innerText : '';
                        })()"""
                    )
                    expander_verified = bool(
                        opened
                        and "Gender" in exp_text
                        and "Performance Rating" in exp_text
                        and "Education Level" in exp_text
                    )

                if tab_name == "Manager Action Panel":
                    dl_clicked = await cdp.eval_js(
                        """(() => {
                            const btns = Array.from(document.querySelectorAll('button'));
                            const dl = btns.find(el => el.innerText.includes('Download Action Roster (CSV)'));
                            if (!dl) return false;
                            dl.click();
                            return true;
                        })()"""
                    )
                    dl_path = download_dir / "palo_alto_burnout_engagement_alerts.csv"
                    deadline = time.time() + 15.0
                    while time.time() < deadline and not dl_path.exists():
                        await asyncio.sleep(0.3)
                    if dl_path.exists():
                        with dl_path.open("r", encoding="utf-8") as f:
                            rows = list(csv.DictReader(f))
                        download_verified = {
                            "clicked": dl_clicked,
                            "file_saved": True,
                            "row_count": len(rows),
                            "columns": list(rows[0].keys()) if rows else [],
                            "first_employee_id": rows[0]["Employee_ID"] if rows else None,
                            "all_deidentified": all(r["Employee_ID"].startswith("PAN-") for r in rows),
                        }
                    else:
                        download_verified = {"clicked": dl_clicked, "file_saved": False}

            # Switch back to Tab 1 so 06 screenshot displays Engagement Overview + sidebar response
            await cdp.eval_js(
                """(() => {
                    const exact = Array.from(document.querySelectorAll('[role="tab"], [data-baseweb="tab"]'))
                        .find(el => el.innerText && el.innerText.trim() === 'Engagement Health Overview');
                    if (exact) exact.click();
                })()"""
            )
            await asyncio.sleep(0.8)

            # Interactive filter verification: click OverTime = Yes in sidebar, verify KPI updates, then Reset
            await cdp.eval_js(
                """(() => {
                    const labels = Array.from(document.querySelectorAll('section[data-testid="stSidebar"] label'));
                    const target = labels.find(el => el.innerText.includes('Yes (Overtime Only)'));
                    if (target) target.click();
                })()"""
            )
            await asyncio.sleep(1.5)
            await _wait_for_streamlit_idle(cdp)
            ot_metrics = await cdp.eval_js(
                """Array.from(document.querySelectorAll('div[data-testid="stMetricValue"]')).map(e => e.innerText.trim())"""
            )
            await _capture_png(cdp, SCREENSHOTS_DIR / "06_overtime_filter_active.png", full_page=False)

            await cdp.eval_js(
                """(() => {
                    const btns = Array.from(document.querySelectorAll('section[data-testid="stSidebar"] button'));
                    const reset = btns.find(el => el.innerText.includes('Reset Filters'));
                    if (reset) reset.click();
                })()"""
            )
            await asyncio.sleep(1.5)
            await _wait_for_streamlit_idle(cdp)
            reset_metrics = await cdp.eval_js(
                """Array.from(document.querySelectorAll('div[data-testid="stMetricValue"]')).map(e => e.innerText.trim())"""
            )

            # Live CSV Upload Verification: (A) Edge-case valid schema CSV with missing/invalid/0 values
            sample_df = pd.read_csv(DEFAULT_DATASET_PATH, encoding="utf-8-sig").head(10).copy()
            sample_df.loc[0, "JobSatisfaction"] = None
            sample_df.loc[1, "Department"] = ""
            sample_df.loc[2, "OverTime"] = "Maybe"
            sample_df.loc[3, "DistanceFromHome"] = 0
            edge_csv = temp_dir / "edge_case_upload.csv"
            sample_df.to_csv(edge_csv, index=False)

            await _set_sidebar_upload(cdp, edge_csv)
            edge_state = await _wait_for_upload_state(cdp, "Filtered Cohort: 10 employees")
            await _clear_sidebar_upload(cdp)
            cleared_edge_state = await _wait_for_upload_state(cdp, "Filtered Cohort: 1,470 employees")

            # Live CSV Upload Verification: (B) Invalid-schema CSV triggers graceful st.error banner
            bad_csv = temp_dir / "invalid_schema.csv"
            pd.DataFrame({"Age": [30], "Department": ["Sales"]}).to_csv(bad_csv, index=False)
            await _set_sidebar_upload(cdp, bad_csv)
            bad_state = await _wait_for_upload_state(cdp, "Unable to load dataset: Dataset is missing required columns")
            await _clear_sidebar_upload(cdp)
            restored_state = await _wait_for_upload_state(cdp, "Filtered Cohort: 1,470 employees")

            return {
                "initial_dom": dom_info,
                "tabs": tab_results,
                "tab3_expander_verified": expander_verified,
                "tab4_csv_download": download_verified,
                "overtime_yes_metrics": ot_metrics,
                "after_reset_metrics": reset_metrics,
                "upload_edge_case_csv": {
                    "alerts": edge_state["alerts"],
                    "headcount_metrics": edge_state["metrics"][:5],
                    "restored_1470": cleared_edge_state["metrics"][:5],
                },
                "upload_invalid_schema_csv": {
                    "alerts": bad_state["alerts"],
                    "restored_1470": restored_state["metrics"][:5],
                },
                "console_errors": cdp.console_errors,
                "js_exceptions": cdp.exceptions,
                "http_errors": cdp.http_errors,
            }
        finally:
            await cdp.close()


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def main() -> None:
    browser_bin = _find_browser()
    st_port = _find_free_port()
    cdp_port = _find_free_port()
    user_data_dir = tempfile.mkdtemp(prefix="pan_cdp_")
    download_dir = Path(tempfile.mkdtemp(prefix="pan_dl_"))
    upload_tmp_dir = Path(tempfile.mkdtemp(prefix="pan_ul_"))
    env = os.environ.copy()
    env["STREAMLIT_SERVER_HEADLESS"] = "true"
    env["STREAMLIT_BROWSER_GATHER_USAGE_STATS"] = "false"

    st_log_fd, st_log_name = tempfile.mkstemp(prefix="st_verify_log_", suffix=".txt")
    os.close(st_log_fd)
    st_log_path = Path(st_log_name)
    st_log_fh = st_log_path.open("w", encoding="utf-8")
    st_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "streamlit",
            "run",
            str(PROJECT_ROOT / "app.py"),
            "--server.port",
            str(st_port),
            "--server.address",
            "127.0.0.1",
            "--server.headless",
            "true",
        ],
        cwd=str(PROJECT_ROOT),
        stdout=st_log_fh,
        stderr=subprocess.STDOUT,
        text=True,
        env=env,
    )
    chrome_proc: subprocess.Popen[str] | None = None
    try:
        _wait_http_ready(f"http://127.0.0.1:{st_port}", timeout=30.0)
        chrome_proc = subprocess.Popen(
            [
                str(browser_bin),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--remote-debugging-port={cdp_port}",
                f"--user-data-dir={user_data_dir}",
                "--window-size=1440,960",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        _wait_http_ready(f"http://127.0.0.1:{cdp_port}/json", timeout=15.0)
        summary = asyncio.run(run_browser_audit(f"http://127.0.0.1:{st_port}", cdp_port, download_dir, upload_tmp_dir))
        print(json.dumps(summary, indent=2))
        failures: list[str] = []
        if summary["initial_dom"]["exceptions"]:
            failures.append(f"Initial DOM exceptions: {summary['initial_dom']['exceptions']}")
        if summary["console_errors"]:
            failures.append(f"Browser console errors: {summary['console_errors']}")
        if summary["js_exceptions"]:
            failures.append(f"Browser JS exceptions: {summary['js_exceptions']}")
        if summary["http_errors"]:
            failures.append(f"HTTP >=400 errors: {summary['http_errors']}")
        for tab_name, info in summary["tabs"].items():
            if not info.get("clicked") or info.get("rendered_plotly_svgs", 0) < 1:
                failures.append(f"Tab verification failed for {tab_name}: {info}")
        if not summary["tab3_expander_verified"]:
            failures.append("Tab 3 demographic/education/performance expander did not verify cleanly.")
        dl = summary["tab4_csv_download"]
        if not dl.get("file_saved") or not dl.get("all_deidentified") or dl.get("row_count") != 552:
            failures.append(f"Tab 4 CSV download verification failed: {dl}")
        if summary["after_reset_metrics"][:5] != summary["initial_dom"]["metricValues"][:5]:
            failures.append(
                f"Reset metrics mismatch: {summary['after_reset_metrics'][:5]} != {summary['initial_dom']['metricValues'][:5]}"
            )
        edge_upload = summary["upload_edge_case_csv"]
        if not edge_upload["alerts"]:
            failures.append("Edge-case CSV upload did not surface any audit alerts.")
        if edge_upload["restored_1470"] != summary["initial_dom"]["metricValues"][:5]:
            failures.append(
                f"Edge-case CSV clear did not restore 1,470 baseline metrics: {edge_upload['restored_1470']}"
            )
        bad_upload = summary["upload_invalid_schema_csv"]
        if not any("Unable to load dataset" in a for a in bad_upload["alerts"]):
            failures.append(f"Invalid-schema CSV did not show error banner: {bad_upload['alerts']}")
        if bad_upload["restored_1470"] != summary["initial_dom"]["metricValues"][:5]:
            failures.append(
                f"Invalid-schema CSV clear did not restore 1,470 baseline metrics: {bad_upload['restored_1470']}"
            )
        if failures:
            raise SystemExit("Live browser audit failed:\n- " + "\n- ".join(failures))
    finally:
        if chrome_proc is not None:
            chrome_proc.terminate()
            try:
                chrome_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                chrome_proc.kill()
        st_proc.terminate()
        try:
            st_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            st_proc.kill()
            st_proc.wait()
        st_log_fh.close()
        st_out = st_log_path.read_text(encoding="utf-8", errors="replace") if st_log_path.exists() else ""
        st_log_path.unlink(missing_ok=True)
        shutil.rmtree(user_data_dir, ignore_errors=True)
        shutil.rmtree(download_dir, ignore_errors=True)
        shutil.rmtree(upload_tmp_dir, ignore_errors=True)
        if st_out:
            print("\n=== STREAMLIT SERVER LOG ===")
            print(st_out.strip())


if __name__ == "__main__":
    main()
