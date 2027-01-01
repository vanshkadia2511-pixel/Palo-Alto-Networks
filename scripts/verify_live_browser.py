"""Automated live-browser verification & screenshot capture via Chrome DevTools Protocol."""

from __future__ import annotations

import asyncio
import base64
import contextlib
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
                const kpiCards = document.querySelectorAll('div[data-testid="pan-kpi-card"]').length;
                const legacyMetrics = document.querySelectorAll('div[data-testid="stMetric"]').length;
                const status = document.querySelector('div[data-testid="stStatusWidget"]');
                const statusText = status && status.innerText ? status.innerText.trim() : '';
                const bodyLen = document.body ? document.body.innerText.trim().length : 0;
                const exc = Array.from(document.querySelectorAll('div[data-testid="stException"]')).map(e => e.innerText.trim());
                return { kpiCards, legacyMetrics, statusText, bodyLen, exc };
            })()"""
        )
        if last_state and last_state.get("exc"):
            raise RuntimeError(f"Streamlit rendered an exception: {last_state['exc']}")
        if last_state and last_state.get("kpiCards", 0) >= 5 and not last_state.get("statusText"):
            await asyncio.sleep(1.5)
            return
        await asyncio.sleep(0.5)
    raise TimeoutError(
        f"Streamlit app did not finish rendering KPI cards within {timeout}s. "
        f"state={last_state}, console_errors={cdp.console_errors}, http_errors={cdp.http_errors}"
    )


async def _capture_png(
    cdp: CDPClient,
    out_path: Path,
    *,
    width: int = 1440,
    base_height: int = 960,
    mobile: bool = False,
    full_page: bool = False,
) -> None:
    device_scale = 2 if mobile else 1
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
        height = int(min(max(content.get("height", base_height), scroll_h or base_height, base_height), 4200))
        await cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": width, "height": height, "deviceScaleFactor": device_scale, "mobile": mobile},
        )
        await asyncio.sleep(0.7)
    shot = await cdp.call("Page.captureScreenshot", {"format": "png", "captureBeyondViewport": full_page})
    out_path.write_bytes(base64.b64decode(shot["data"]))
    if full_page:
        await cdp.call(
            "Emulation.setDeviceMetricsOverride",
            {"width": width, "height": base_height, "deviceScaleFactor": device_scale, "mobile": mobile},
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
                const kpis = Array.from(document.querySelectorAll('div[data-testid="pan-kpi-card"]')).map(
                    e => (e.getAttribute('data-kpi-value') || e.innerText).trim()
                );
                return {{
                    ready: !statusText && bodyText.includes({json.dumps(expected_caption_substr)}),
                    alerts,
                    kpis,
                }};
            }})()"""
        )
        if last and last.get("ready"):
            await asyncio.sleep(0.8)
            return last
        await asyncio.sleep(0.4)
    raise TimeoutError(f"Timed out waiting for state containing {expected_caption_substr!r}; last={last}")


async def _ensure_upload_expander_open(cdp: CDPClient) -> None:
    opened = await cdp.eval_js(
        """(() => {
            const existing = document.querySelector('section[data-testid="stSidebar"] input[type="file"]');
            if (existing && existing.offsetParent !== null) return true;
            const summaries = Array.from(
                document.querySelectorAll('section[data-testid="stSidebar"] [data-testid="stExpander"] summary')
            );
            const target = summaries.find(el => el.innerText.includes('Upload HR CSV'));
            if (!target) return false;
            const details = target.closest('details');
            if (!details || !details.open) {
                target.click();
            }
            return true;
        })()"""
    )
    if not opened:
        raise RuntimeError("Could not locate 'Upload HR CSV' expander in sidebar.")
    for _ in range(20):
        has_input = await cdp.eval_js(
            """Boolean(document.querySelector('section[data-testid="stSidebar"] input[type="file"]'))"""
        )
        if has_input:
            await asyncio.sleep(0.3)
            return
        await asyncio.sleep(0.25)
    raise RuntimeError("Timed out waiting for file input after expanding Upload HR CSV.")


async def _set_sidebar_upload(cdp: CDPClient, file_path: Path) -> None:
    await _ensure_upload_expander_open(cdp)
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


async def _click_tab(cdp: CDPClient, tab_name: str) -> bool:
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
    await asyncio.sleep(1.6)
    await cdp.eval_js(
        """(() => {
            window.scrollTo(0, 0);
            const m = document.querySelector('section[data-testid="stMain"]');
            if (m) m.scrollTop = 0;
        })()"""
    )
    await asyncio.sleep(0.4)
    return bool(clicked)


async def _click_segmented_control(cdp: CDPClient, option_label: str) -> bool:
    clicked = await cdp.eval_js(
        f"""(() => {{
            const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                .find(el => !el.hidden && el.offsetParent !== null);
            const root = activePanel || document;
            const candidates = Array.from(
                root.querySelectorAll('[data-testid="stSegmentedControl"] button, [data-baseweb="button-group"] button, button')
            );
            const btn = candidates.find(el => el.innerText && el.innerText.trim() === {json.dumps(option_label)});
            if (!btn) return false;
            btn.scrollIntoView({{block: 'nearest', inline: 'nearest'}});
            btn.click();
            return true;
        }})()"""
    )
    await asyncio.sleep(1.6)
    await _wait_for_streamlit_idle(cdp)
    await cdp.eval_js(
        """(() => {
            window.scrollTo(0, 0);
            const m = document.querySelector('section[data-testid="stMain"]');
            if (m) m.scrollTop = 0;
        })()"""
    )
    await asyncio.sleep(0.3)
    return bool(clicked)


async def _inspect_active_plots(cdp: CDPClient) -> dict[str, Any]:
    return await cdp.eval_js(
        """(() => {
            const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                .find(el => !el.hidden && el.offsetParent !== null);
            if (!activePanel) return { svg_count: 0, title_legend_overlaps: [], annotation_count: 0 };
            const svgs = Array.from(activePanel.querySelectorAll('div.js-plotly-plot svg.main-svg'));
            const overlaps = [];
            for (const svg of svgs) {
                const titleEl = svg.querySelector('.gtitle');
                const legendEl = svg.querySelector('.legend');
                if (titleEl && legendEl) {
                    const t = titleEl.getBoundingClientRect();
                    const l = legendEl.getBoundingClientRect();
                    if (t.width > 0 && l.width > 0) {
                        const vOverlap = Math.min(t.bottom, l.bottom) - Math.max(t.top, l.top);
                        const hOverlap = Math.min(t.right, l.right) - Math.max(t.left, l.left);
                        if (vOverlap > 4 && hOverlap > 4) {
                            overlaps.push({
                                title: titleEl.textContent?.trim(),
                                vOverlap: Math.round(vOverlap),
                                hOverlap: Math.round(hOverlap),
                            });
                        }
                    }
                }
            }
            const annotationCount = activePanel.querySelectorAll('div.js-plotly-plot .annotation-text').length;
            return {
                svg_count: svgs.length,
                title_legend_overlaps: overlaps,
                annotation_count: annotationCount,
            };
        })()"""
    )


async def _inspect_desktop_sidebar_above_fold(cdp: CDPClient) -> dict[str, Any]:
    return await cdp.eval_js(
        """(() => {
            const sb = document.querySelector('section[data-testid="stSidebar"]');
            if (!sb) return { found: false };
            const sbRect = sb.getBoundingClientRect();
            const findWidget = (text) => {
                const nodes = Array.from(sb.querySelectorAll('div[data-testid="stRadio"], div[data-testid="stSlider"], button'));
                return nodes.find(el => el.innerText && el.innerText.includes(text));
            };
            const targets = {
                overtime_filter: findWidget('Overtime Filter'),
                engagement_threshold: findWidget('Engagement Alert Threshold'),
                tenure_range: findWidget('Company Tenure Range'),
                reset_filters: findWidget('Reset Filters'),
            };
            const boxes = {};
            let allWithin960 = true;
            for (const [k, el] of Object.entries(targets)) {
                if (!el) {
                    boxes[k] = { found: false };
                    allWithin960 = false;
                    continue;
                }
                const r = el.getBoundingClientRect();
                const inFold = r.top >= 0 && r.bottom <= 960 && r.height > 0;
                if (!inFold) allWithin960 = false;
                boxes[k] = {
                    found: true,
                    top: Math.round(r.top),
                    bottom: Math.round(r.bottom),
                    in_fold_960: inFold,
                };
            }
            const expanders = Array.from(sb.querySelectorAll('div[data-testid="stExpander"] details')).map(d => ({
                summary: d.querySelector('summary')?.innerText?.trim() || '',
                open: Boolean(d.open),
            }));
            return {
                found: true,
                sidebar_width: Math.round(sbRect.width),
                all_primary_within_960: allWithin960,
                primary_controls: boxes,
                expanders,
            };
        })()"""
    )


async def _inspect_active_dataframes(cdp: CDPClient) -> dict[str, Any]:
    return await cdp.eval_js(
        """(() => {
            const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                .find(el => !el.hidden && el.offsetParent !== null);
            if (!activePanel) return { count: 0, frames: [], any_horizontal_clipping: true, page_horizontal_overflow: false };
            const frames = Array.from(activePanel.querySelectorAll('div[data-testid="stDataFrame"]'))
                .filter(el => el.offsetParent !== null);
            const items = frames.map((frame, idx) => {
                const rect = frame.getBoundingClientRect();
                const headers = Array.from(frame.querySelectorAll('th, [role="columnheader"]'))
                    .map(el => el.innerText.trim())
                    .filter(Boolean);
                const scroller = frame.querySelector('.dvn-scroller');
                const scrollWidth = scroller ? scroller.scrollWidth : frame.scrollWidth;
                const clientWidth = scroller ? scroller.clientWidth : frame.clientWidth;
                const clipping = clientWidth > 0 ? scrollWidth > clientWidth + 16 : false;
                return {
                    index: idx,
                    frame_left: Math.round(rect.left),
                    frame_right: Math.round(rect.right),
                    frame_width: Math.round(rect.width),
                    fits_1440: rect.right <= 1440,
                    headers,
                    grid_scroll_width: scrollWidth,
                    grid_client_width: clientWidth,
                    grid_horizontal_clipping: clipping,
                };
            });
            return {
                count: items.length,
                frames: items,
                any_horizontal_clipping: items.some(i => i.grid_horizontal_clipping || !i.fits_1440),
                page_horizontal_overflow: document.documentElement.scrollWidth > window.innerWidth + 2,
            };
        })()"""
    )


async def _inspect_role_scatter_labels(cdp: CDPClient) -> dict[str, Any]:
    return await cdp.eval_js(
        """(() => {
            const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                .find(el => !el.hidden && el.offsetParent !== null);
            if (!activePanel) return { found_lab: false, found_sales: false, overlap: true };
            const textNodes = Array.from(activePanel.querySelectorAll('div.js-plotly-plot svg.main-svg text'));
            const findBox = (label) => {
                const match = textNodes.find(el => (el.textContent || '').trim() === label);
                if (!match) return null;
                const r = match.getBoundingClientRect();
                return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height };
            };
            const lab = findBox('Laboratory Technician');
            const sales = findBox('Sales Executive');
            if (!lab || !sales) {
                return { found_lab: Boolean(lab), found_sales: Boolean(sales), lab, sales, overlap: true };
            }
            const hOverlap = Math.min(lab.right, sales.right) - Math.max(lab.left, sales.left);
            const vOverlap = Math.min(lab.bottom, sales.bottom) - Math.max(lab.top, sales.top);
            return {
                found_lab: true,
                found_sales: true,
                lab: { left: Math.round(lab.left), right: Math.round(lab.right), top: Math.round(lab.top), bottom: Math.round(lab.bottom) },
                sales: { left: Math.round(sales.left), right: Math.round(sales.right), top: Math.round(sales.top), bottom: Math.round(sales.bottom) },
                h_overlap: Math.round(hOverlap),
                v_overlap: Math.round(vOverlap),
                overlap: hOverlap > 0 && vOverlap > 0,
            };
        })()"""
    )


async def _inspect_tab4_table_layout(cdp: CDPClient) -> dict[str, Any]:
    return await cdp.eval_js(
        """(() => {
            const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                .find(el => !el.hidden && el.offsetParent !== null);
            if (!activePanel) return { found: false };
            const frames = Array.from(activePanel.querySelectorAll('div[data-testid="stDataFrame"]'));
            if (!frames.length) return { found: false };
            const first = frames[0];
            const rect = first.getBoundingClientRect();
            const headers = Array.from(first.querySelectorAll('th, [role="columnheader"]'))
                .map(el => el.innerText.trim())
                .filter(Boolean);
            const scroller = first.querySelector('.dvn-scroller');
            const scrollWidth = scroller ? scroller.scrollWidth : first.scrollWidth;
            const clientWidth = scroller ? scroller.clientWidth : first.clientWidth;
            const pageOverflow = document.documentElement.scrollWidth > window.innerWidth + 2;
            return {
                found: true,
                frame_left: Math.round(rect.left),
                frame_right: Math.round(rect.right),
                frame_width: Math.round(rect.width),
                viewport_width: window.innerWidth,
                fits_1440: rect.right <= 1440,
                has_recommended_hr_focus: headers.some(h => h.includes('Recommended HR Focus')),
                headers,
                grid_scroll_width: scrollWidth,
                grid_client_width: clientWidth,
                grid_horizontal_clipping: clientWidth > 0 ? scrollWidth > clientWidth + 12 : false,
                page_horizontal_overflow: pageOverflow,
            };
        })()"""
    )


async def _run_mobile_audit(app_url: str, browser_bin: Path) -> dict[str, Any]:
    """Launch a fresh isolated browser instance at 390x844 to test initial_sidebar_state='auto'."""
    mobile_cdp_port = _find_free_port()
    mobile_user_data_dir = tempfile.mkdtemp(prefix="pan_cdp_mob_")
    mobile_chrome = subprocess.Popen(
        [
            str(browser_bin),
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            f"--remote-debugging-port={mobile_cdp_port}",
            f"--user-data-dir={mobile_user_data_dir}",
            "--window-size=390,844",
            "about:blank",
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    try:
        _wait_http_ready(f"http://127.0.0.1:{mobile_cdp_port}/json", timeout=15.0)
        targets = requests.get(f"http://127.0.0.1:{mobile_cdp_port}/json", timeout=5).json()
        mobile_target = next(t for t in targets if t.get("type") == "page")
        async with websockets.connect(mobile_target["webSocketDebuggerUrl"], max_size=20 * 1024 * 1024) as ws:
            cdp = CDPClient(ws)
            try:
                await cdp.call("Page.enable")
                await cdp.call("DOM.enable")
                await cdp.call("Runtime.enable")
                await cdp.call("Network.enable")
                await cdp.call(
                    "Emulation.setDeviceMetricsOverride",
                    {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True},
                )
                await cdp.call("Page.navigate", {"url": app_url})
                await _wait_for_streamlit_idle(cdp)

                initial_mobile = await cdp.eval_js(
                    """(() => {
                        const sb = document.querySelector('section[data-testid="stSidebar"]');
                        const sbRect = sb ? sb.getBoundingClientRect() : null;
                        const sbExpanded = sb ? sb.getAttribute('aria-expanded') : null;
                        const sidebarBlocking = Boolean(
                            sb && sbRect && sbExpanded === 'true' && sbRect.right > 40 && sbRect.width > 40
                        );
                        const cards = Array.from(document.querySelectorAll('div[data-testid="pan-kpi-card"]'));
                        const cardBoxes = cards.slice(0, 5).map(c => {
                            const r = c.getBoundingClientRect();
                            return {
                                label: c.getAttribute('data-kpi-label') || '',
                                value: c.getAttribute('data-kpi-value') || '',
                                left: Math.round(r.left),
                                right: Math.round(r.right),
                                top: Math.round(r.top),
                                width: Math.round(r.width),
                            };
                        });
                        const stacked = cardBoxes.length === 5 && cardBoxes.every((b, idx) =>
                            b.width >= 280 && b.right <= 392 && (idx === 0 || b.top > cardBoxes[idx - 1].top)
                        );
                        const arrowsInKpis = cards.some(c => {
                            const txt = (c.innerText || '') + (c.getAttribute('data-kpi-value') || '') + (c.getAttribute('data-kpi-sublabel') || '');
                            return txt.includes('↑') || txt.includes('↓');
                        });
                        return {
                            inner_width: window.innerWidth,
                            scroll_width: document.documentElement.scrollWidth,
                            horizontal_overflow: document.documentElement.scrollWidth > window.innerWidth + 2,
                            sidebar_expanded_attr: sbExpanded,
                            sidebar_rect: sbRect ? {
                                left: Math.round(sbRect.left),
                                right: Math.round(sbRect.right),
                                width: Math.round(sbRect.width),
                            } : null,
                            sidebar_blocking_main: sidebarBlocking,
                            legacy_st_metric_count: document.querySelectorAll('div[data-testid="stMetric"]').length,
                            arrows_in_kpis: arrowsInKpis,
                            stacked_kpi_cards: stacked,
                            top_kpi_boxes: cardBoxes,
                        };
                    })()"""
                )
                await _capture_png(
                    cdp,
                    SCREENSHOTS_DIR / "mobile_01_overview.png",
                    width=390,
                    base_height=844,
                    mobile=True,
                    full_page=False,
                )

                mobile_tabs = [
                    ("Burnout Risk Dashboard", "mobile_02_burnout.png"),
                    ("Role & Career Stage Analysis", "mobile_03_career.png"),
                    ("Manager Action Panel", "mobile_04_action.png"),
                    ("Contextual Attrition & Data Audit", "mobile_05_audit.png"),
                ]
                mobile_tab_results: dict[str, Any] = {}
                for tab_name, file_name in mobile_tabs:
                    clicked = await _click_tab(cdp, tab_name)
                    overflow = await cdp.eval_js(
                        "document.documentElement.scrollWidth > window.innerWidth + 2"
                    )
                    await _capture_png(
                        cdp,
                        SCREENSHOTS_DIR / file_name,
                        width=390,
                        base_height=844,
                        mobile=True,
                        full_page=False,
                    )
                    mobile_tab_results[tab_name] = {
                        "clicked": clicked,
                        "horizontal_overflow": bool(overflow),
                    }

                return {
                    "initial_mobile": initial_mobile,
                    "tabs": mobile_tab_results,
                    "console_errors": cdp.console_errors,
                    "js_exceptions": cdp.exceptions,
                    "http_errors": cdp.http_errors,
                }
            finally:
                await cdp.close()
    finally:
        mobile_chrome.terminate()
        try:
            mobile_chrome.wait(timeout=5)
        except subprocess.TimeoutExpired:
            mobile_chrome.kill()
        shutil.rmtree(mobile_user_data_dir, ignore_errors=True)


async def run_browser_audit(
    app_url: str,
    debug_port: int,
    download_dir: Path,
    temp_dir: Path,
    browser_bin: Path,
) -> dict[str, Any]:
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

            dom_info = await cdp.eval_js(
                """(() => {
                    const cards = Array.from(document.querySelectorAll('div[data-testid="pan-kpi-card"]'));
                    const kpiValues = cards.map(e => (e.getAttribute('data-kpi-value') || e.innerText).trim());
                    const arrowsInKpis = cards.some(c => {
                        const txt = (c.innerText || '') + (c.getAttribute('data-kpi-value') || '') + (c.getAttribute('data-kpi-sublabel') || '');
                        return txt.includes('↑') || txt.includes('↓');
                    });
                    const legacyStMetrics = document.querySelectorAll('div[data-testid="stMetric"]').length;
                    const exceptions = Array.from(document.querySelectorAll('div[data-testid="stException"]')).map(e => e.innerText.trim());
                    const tabCandidates = Array.from(document.querySelectorAll('[role="tab"], [data-baseweb="tab"]'));
                    const tabs = [...new Set(tabCandidates.map(e => e.innerText.trim()).filter(Boolean))];
                    const plots = document.querySelectorAll('div.js-plotly-plot').length;
                    return { kpiValues, arrowsInKpis, legacyStMetrics, exceptions, tabs, plots };
                })()"""
            )
            sidebar_above_fold = await _inspect_desktop_sidebar_above_fold(cdp)

            tab_results: dict[str, Any] = {}
            subview_results: dict[str, Any] = {}
            dataframe_clipping_checks: dict[str, Any] = {}
            expander_verified = False
            download_verified: dict[str, Any] = {}
            tab4_table_check: dict[str, Any] = {}

            # Tab 1
            clicked = await _click_tab(cdp, "Engagement Health Overview")
            plot_info = await _inspect_active_plots(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "01_engagement_overview.png", full_page=False)
            tab_results["Engagement Health Overview"] = {"clicked": clicked, **plot_info}

            # Tab 2 + segmented_control sub-views
            clicked = await _click_tab(cdp, "Burnout Risk Dashboard")
            plot_info_t2a = await _inspect_active_plots(cdp)
            dataframe_clipping_checks["Tab 2: Overtime & Stress"] = await _inspect_active_dataframes(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "02_burnout_overtime_stress.png", full_page=True)
            tab_results["Burnout Risk Dashboard"] = {"clicked": clicked, **plot_info_t2a}
            subview_results["Tab 2: Overtime & Stress"] = {"clicked": True, **plot_info_t2a}

            t2b_clicked = await _click_segmented_control(cdp, "Travel & Commute")
            plot_info_t2b = await _inspect_active_plots(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "02b_burnout_travel_commute.png", full_page=True)
            subview_results["Tab 2: Travel & Commute"] = {"clicked": t2b_clicked, **plot_info_t2b}
            await _click_segmented_control(cdp, "Overtime & Stress")

            # Tab 3 + segmented_control sub-views
            clicked = await _click_tab(cdp, "Role & Career Stage Analysis")
            plot_info_t3a = await _inspect_active_plots(cdp)
            role_scatter_labels = await _inspect_role_scatter_labels(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "03_career_roles_seniority.png", full_page=True)
            tab_results["Role & Career Stage Analysis"] = {"clicked": clicked, **plot_info_t3a}
            subview_results["Tab 3: Roles & Seniority"] = {"clicked": True, **plot_info_t3a}

            t3b_clicked = await _click_segmented_control(cdp, "Promotion & Stagnation")
            plot_info_t3b = await _inspect_active_plots(cdp)
            dataframe_clipping_checks["Tab 3: Promotion & Stagnation"] = await _inspect_active_dataframes(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "03b_career_promotion_stagnation.png", full_page=True)
            subview_results["Tab 3: Promotion & Stagnation"] = {"clicked": t3b_clicked, **plot_info_t3b}

            t3c_clicked = await _click_segmented_control(cdp, "Manager, Training & Pay")
            plot_info_t3c = await _inspect_active_plots(cdp)
            opened = await cdp.eval_js(
                """(() => {
                    const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                        .find(el => !el.hidden && el.offsetParent !== null);
                    const root = activePanel || document;
                    const sum = Array.from(root.querySelectorAll('div[data-testid="stExpander"] summary'))
                        .find(el => el.innerText.includes('Demographic, Education & Performance Rating Context Tables'));
                    if (!sum) return false;
                    sum.click();
                    return true;
                })()"""
            )
            await asyncio.sleep(0.6)
            exp_text = await cdp.eval_js(
                """(() => {
                    const activePanel = Array.from(document.querySelectorAll('div[data-baseweb="tab-panel"], div[role="tabpanel"]'))
                        .find(el => !el.hidden && el.offsetParent !== null);
                    const root = activePanel || document;
                    const exp = Array.from(root.querySelectorAll('div[data-testid="stExpander"]'))
                        .find(el => el.innerText.includes('Demographic, Education & Performance Rating Context Tables'));
                    return exp ? exp.innerText : '';
                })()"""
            )
            expander_verified = bool(
                opened
                and "Gender" in exp_text
                and "Performance Rating" in exp_text
                and "Education Level" in exp_text
            )
            dataframe_clipping_checks["Tab 3: Manager, Training & Pay"] = await _inspect_active_dataframes(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "03c_career_manager_training_pay.png", full_page=True)
            subview_results["Tab 3: Manager, Training & Pay"] = {"clicked": t3c_clicked, **plot_info_t3c}

            # Tab 4
            clicked = await _click_tab(cdp, "Manager Action Panel")
            plot_info_t4 = await _inspect_active_plots(cdp)
            tab4_table_check = await _inspect_tab4_table_layout(cdp)
            dataframe_clipping_checks["Tab 4: Manager Action Panel"] = await _inspect_active_dataframes(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "04_manager_action_panel.png", full_page=True)
            tab_results["Manager Action Panel"] = {"clicked": clicked, **plot_info_t4}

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

            # Tab 5
            clicked = await _click_tab(cdp, "Contextual Attrition & Data Audit")
            plot_info_t5 = await _inspect_active_plots(cdp)
            dataframe_clipping_checks["Tab 5: Contextual Attrition & Data Audit"] = await _inspect_active_dataframes(cdp)
            await _capture_png(cdp, SCREENSHOTS_DIR / "05_contextual_audit.png", full_page=True)
            tab_results["Contextual Attrition & Data Audit"] = {"clicked": clicked, **plot_info_t5}

            # Switch back to Tab 1 so 06 screenshot displays Engagement Overview + sidebar response
            await _click_tab(cdp, "Engagement Health Overview")

            await cdp.eval_js(
                """(() => {
                    const labels = Array.from(document.querySelectorAll('section[data-testid="stSidebar"] label'));
                    const target = labels.find(el => el.innerText.includes('Yes (Overtime Only)'));
                    if (target) target.click();
                })()"""
            )
            await asyncio.sleep(1.5)
            await _wait_for_streamlit_idle(cdp)
            ot_kpis = await cdp.eval_js(
                """Array.from(document.querySelectorAll('div[data-testid="pan-kpi-card"]')).map(
                    e => (e.getAttribute('data-kpi-value') || e.innerText).trim()
                )"""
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
            reset_kpis = await cdp.eval_js(
                """Array.from(document.querySelectorAll('div[data-testid="pan-kpi-card"]')).map(
                    e => (e.getAttribute('data-kpi-value') || e.innerText).trim()
                )"""
            )

            # Live CSV Upload Verification: (A) Edge-case valid schema CSV
            sample_df = pd.read_csv(DEFAULT_DATASET_PATH, encoding="utf-8-sig").head(10).copy()
            sample_df.loc[0, "JobSatisfaction"] = None
            sample_df.loc[1, "Department"] = ""
            sample_df.loc[2, "OverTime"] = "Maybe"
            sample_df.loc[3, "DistanceFromHome"] = 0
            edge_csv = temp_dir / "edge_case_upload.csv"
            sample_df.to_csv(edge_csv, index=False)

            await _set_sidebar_upload(cdp, edge_csv)
            edge_state = await _wait_for_upload_state(cdp, "Cohort: 10")
            await _clear_sidebar_upload(cdp)
            cleared_edge_state = await _wait_for_upload_state(cdp, "Cohort: 1,470")

            # Live CSV Upload Verification: (B) Invalid-schema CSV triggers graceful st.error banner
            bad_csv = temp_dir / "invalid_schema.csv"
            pd.DataFrame({"Age": [30], "Department": ["Sales"]}).to_csv(bad_csv, index=False)
            await _set_sidebar_upload(cdp, bad_csv)
            bad_state = await _wait_for_upload_state(cdp, "Unable to load dataset: Dataset is missing required columns")
            await _clear_sidebar_upload(cdp)
            restored_state = await _wait_for_upload_state(cdp, "Cohort: 1,470")

            # Fresh isolated mobile 390x844 context audit
            mobile_audit = await _run_mobile_audit(app_url, browser_bin)

            return {
                "initial_dom": dom_info,
                "sidebar_above_fold": sidebar_above_fold,
                "tabs": tab_results,
                "subviews": subview_results,
                "role_scatter_labels": role_scatter_labels,
                "dataframe_clipping_checks": dataframe_clipping_checks,
                "tab3_expander_verified": expander_verified,
                "tab4_table_check": tab4_table_check,
                "tab4_csv_download": download_verified,
                "overtime_yes_kpis": ot_kpis,
                "after_reset_kpis": reset_kpis,
                "upload_edge_case_csv": {
                    "alerts": edge_state["alerts"],
                    "headcount_kpis": edge_state["kpis"][:5],
                    "restored_1470": cleared_edge_state["kpis"][:5],
                },
                "upload_invalid_schema_csv": {
                    "alerts": bad_state["alerts"],
                    "restored_1470": restored_state["kpis"][:5],
                },
                "mobile_audit": mobile_audit,
                "console_errors": cdp.console_errors + mobile_audit["console_errors"],
                "js_exceptions": cdp.exceptions + mobile_audit["js_exceptions"],
                "http_errors": cdp.http_errors + mobile_audit["http_errors"],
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
        summary = asyncio.run(
            run_browser_audit(f"http://127.0.0.1:{st_port}", cdp_port, download_dir, upload_tmp_dir, browser_bin)
        )
        print(json.dumps(summary, indent=2))
        failures: list[str] = []
        if summary["initial_dom"]["exceptions"]:
            failures.append(f"Initial DOM exceptions: {summary['initial_dom']['exceptions']}")
        if summary["initial_dom"]["legacyStMetrics"] != 0:
            failures.append(f"Legacy stMetric elements still present: {summary['initial_dom']['legacyStMetrics']}")
        if summary["initial_dom"]["arrowsInKpis"]:
            failures.append("Up/down arrows found inside KPI cards on desktop.")
        if not summary["sidebar_above_fold"].get("all_primary_within_960"):
            failures.append(f"Sidebar primary controls clipped below 960px fold: {summary['sidebar_above_fold']}")
        if summary["console_errors"]:
            failures.append(f"Browser console errors: {summary['console_errors']}")
        if summary["js_exceptions"]:
            failures.append(f"Browser JS exceptions: {summary['js_exceptions']}")
        if summary["http_errors"]:
            failures.append(f"HTTP >=400 errors: {summary['http_errors']}")
        for tab_name, info in summary["tabs"].items():
            if not info.get("clicked") or info.get("svg_count", 0) < 1:
                failures.append(f"Tab verification failed for {tab_name}: {info}")
            if info.get("title_legend_overlaps"):
                failures.append(f"Title/legend overlap on {tab_name}: {info['title_legend_overlaps']}")
        for sub_name, info in summary["subviews"].items():
            if not info.get("clicked") or info.get("svg_count", 0) < 1:
                failures.append(f"Sub-view verification failed for {sub_name}: {info}")
            if info.get("title_legend_overlaps"):
                failures.append(f"Title/legend overlap on {sub_name}: {info['title_legend_overlaps']}")
        if summary["subviews"].get("Tab 2: Overtime & Stress", {}).get("annotation_count", 0) < 8:
            failures.append("Tab 2 Overtime & Stress heatmap did not render 8 cell annotations.")
        if not summary["tab3_expander_verified"]:
            failures.append("Tab 3 demographic/education/performance expander did not verify cleanly.")
        role_lbl = summary["role_scatter_labels"]
        if not role_lbl.get("found_lab") or not role_lbl.get("found_sales") or role_lbl.get("overlap"):
            failures.append(f"Tab 3 role scatter label overlap detected: {role_lbl}")
        for scope_name, df_chk in summary["dataframe_clipping_checks"].items():
            if df_chk.get("count", 0) < 1 or df_chk.get("any_horizontal_clipping") or df_chk.get("page_horizontal_overflow"):
                failures.append(f"DataFrame horizontal clipping detected in {scope_name}: {df_chk}")
        t4_tbl = summary["tab4_table_check"]
        if not t4_tbl.get("found") or not t4_tbl.get("has_recommended_hr_focus") or not t4_tbl.get("fits_1440"):
            failures.append(f"Tab 4 Priority Hotspots layout check failed: {t4_tbl}")
        if t4_tbl.get("grid_horizontal_clipping"):
            failures.append(f"Tab 4 Priority Hotspots horizontal clipping detected: {t4_tbl}")
        dl = summary["tab4_csv_download"]
        if not dl.get("file_saved") or not dl.get("all_deidentified") or dl.get("row_count") != 552:
            failures.append(f"Tab 4 CSV download verification failed: {dl}")
        if summary["after_reset_kpis"][:5] != summary["initial_dom"]["kpiValues"][:5]:
            failures.append(
                f"Reset KPIs mismatch: {summary['after_reset_kpis'][:5]} != {summary['initial_dom']['kpiValues'][:5]}"
            )
        edge_upload = summary["upload_edge_case_csv"]
        if not edge_upload["alerts"]:
            failures.append("Edge-case CSV upload did not surface any audit alerts.")
        if edge_upload["restored_1470"] != summary["initial_dom"]["kpiValues"][:5]:
            failures.append(
                f"Edge-case CSV clear did not restore 1,470 baseline KPIs: {edge_upload['restored_1470']}"
            )
        bad_upload = summary["upload_invalid_schema_csv"]
        if not any("Unable to load dataset" in a for a in bad_upload["alerts"]):
            failures.append(f"Invalid-schema CSV did not show error banner: {bad_upload['alerts']}")
        if bad_upload["restored_1470"] != summary["initial_dom"]["kpiValues"][:5]:
            failures.append(
                f"Invalid-schema CSV clear did not restore 1,470 baseline KPIs: {bad_upload['restored_1470']}"
            )

        mob = summary["mobile_audit"]["initial_mobile"]
        if mob["sidebar_blocking_main"]:
            failures.append(f"Mobile 390x844 sidebar blocked main viewport: {mob}")
        if not mob["stacked_kpi_cards"]:
            failures.append(f"Mobile 390x844 KPI cards did not stack cleanly: {mob}")
        if mob["horizontal_overflow"]:
            failures.append(f"Mobile 390x844 initial horizontal overflow: {mob}")
        if mob["arrows_in_kpis"] or mob["legacy_st_metric_count"] != 0:
            failures.append(f"Mobile 390x844 KPI arrow/stMetric check failed: {mob}")
        for m_tab, m_info in summary["mobile_audit"]["tabs"].items():
            if not m_info.get("clicked") or m_info.get("horizontal_overflow"):
                failures.append(f"Mobile 390x844 tab check failed for {m_tab}: {m_info}")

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
        with contextlib.suppress(OSError):
            st_log_path.unlink(missing_ok=True)
        shutil.rmtree(user_data_dir, ignore_errors=True)
        shutil.rmtree(download_dir, ignore_errors=True)
        shutil.rmtree(upload_tmp_dir, ignore_errors=True)
        if st_out:
            print("\n=== STREAMLIT SERVER LOG ===")
            print(st_out.strip())


if __name__ == "__main__":
    main()
