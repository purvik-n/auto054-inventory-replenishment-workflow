"""Verify the Streamlit app in headless Chrome and capture real UI screenshots."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
ROOT_DIR = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT_DIR / "screenshots"
PORT = 8509
URL = f"http://127.0.0.1:{PORT}"


def _wait_for_server(url: str, timeout_sec: float = 25.0) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.5)
    raise TimeoutError(f"Streamlit server did not become ready at {url}")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmpdir:
        env = os.environ.copy()
        env["INVENTORY_DB_PATH"] = str(Path(tmpdir) / "screenshot_demo.db")

        server = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(ROOT_DIR / "app.py"),
                "--server.port",
                str(PORT),
                "--server.address",
                "127.0.0.1",
                "--server.headless",
                "true",
                "--browser.gatherUsageStats",
                "false",
            ],
            cwd=str(ROOT_DIR),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

        try:
            _wait_for_server(URL)
            with sync_playwright() as p:
                browser = p.chromium.launch(
                    executable_path=CHROME_PATH,
                    headless=True,
                    args=["--window-size=1440,900"],
                )
                context = browser.new_context(
                    viewport={"width": 1440, "height": 900},
                    device_scale_factor=2,
                )
                page = context.new_page()

                page.goto(URL, wait_until="networkidle", timeout=30000)
                page.get_by_text("Inventory Replenishment Draft Workflow").wait_for(timeout=20000)
                time.sleep(1.5)

                # 1. Click "Load Sample JSON"
                page.get_by_role("button", name="Load Sample JSON").click()
                page.get_by_text("Last Processing Results — sample_events.json").wait_for(timeout=15000)
                time.sleep(1.5)

                # Verify row outcomes table & metrics rendered
                body_text = page.locator("body").inner_text()
                assert "sample_events.json" in body_text
                assert "EVT-1001" in body_text

                page.evaluate("window.scrollTo(0, 0)")
                time.sleep(0.5)
                page.screenshot(path=str(OUT_DIR / "01_dashboard_and_batch_results.png"), full_page=False)

                # 2. Click "Load Retry Events" so EVT-1008 and EVT-2006 succeed
                page.get_by_role("button", name="Load Retry Events").click()
                page.get_by_text("Last Processing Results — retry_events.json").wait_for(timeout=15000)
                time.sleep(1.2)

                # 3. Approve first draft and Reject second draft
                page.get_by_role("button", name="Approve").first.click()
                time.sleep(1.2)
                page.get_by_role("button", name="Reject").first.click()
                time.sleep(1.2)

                # Scroll to Draft Approval Queue and capture Screenshot 2
                page.get_by_text("2. Replenishment Draft Approval Queue").scroll_into_view_if_needed()
                time.sleep(0.6)
                page.screenshot(path=str(OUT_DIR / "02_draft_approval_queue.png"), full_page=False)

                # Scroll to Log Viewer and capture Screenshot 3
                page.get_by_text("3. Event & Error Log Viewer").scroll_into_view_if_needed()
                time.sleep(0.6)
                page.screenshot(path=str(OUT_DIR / "03_event_and_error_logs.png"), full_page=False)

                # Verify Approve/Reject & error log categories appeared in DOM
                final_text = page.locator("body").inner_text()
                assert "APPROVED" in final_text
                assert "REJECTED" in final_text
                assert "PENDING" in final_text

                # Test Reset Demo Data
                page.get_by_role("button", name="Reset Demo Data").click()
                time.sleep(1.0)

                browser.close()
                print("SUCCESS: Verified live UI and captured 3 screenshots in", OUT_DIR)
        except Exception:
            if server.poll() is not None:
                out, err = server.communicate()
                print("SERVER STDOUT:", out)
                print("SERVER STDERR:", err)
            raise
        finally:
            server.terminate()
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()


if __name__ == "__main__":
    main()
