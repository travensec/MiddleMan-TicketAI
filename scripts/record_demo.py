"""Record the README demo GIF (docs/demo.gif).

    python scripts/record_demo.py              # uses the real AI if .env has a key
    python scripts/record_demo.py --simulated  # simulated AI, no key needed

Needs the dev requirements (pip install -r requirements-dev.txt) and
`python -m playwright install chromium`. Runs its own server on a spare port with a
throwaway database, so your real tickets are never touched.
"""
import argparse
import asyncio
import hashlib
import io
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "docs" / "demo.gif"
VIEWPORT = {"width": 1280, "height": 760}
GIF_WIDTH = 960
FRAME_EVERY = 0.2       # seconds between captures
MAX_HOLD = 1.6          # an unchanged screen (like waiting on the AI) is shown at most this long


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(port: int, simulated: bool) -> subprocess.Popen:
    env = {**os.environ, "DATABASE_PATH": str(Path(tempfile.mkdtemp()) / "demo.db"), "SEED_DEMO_DATA": "true",
           "DEMO_MESSAGE_LIMIT": "0", "AUTO_CLOSE_SECONDS": "30"}
    if simulated:
        env.update(AI_MODE="mock", OPENAI_API_KEY="")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)], cwd=ROOT,
                              env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            return server
        except OSError:
            time.sleep(0.1)
    server.kill()
    raise SystemExit("The server did not start.")


class Recorder:
    """Screenshots the page on a timer; identical frames are merged into one longer frame."""

    def __init__(self, page):
        self.page, self.frames, self.running = page, [], True  # frames: [png_bytes, seconds, digest]

    async def loop(self):
        last = time.monotonic()
        while self.running:
            png = await self.page.screenshot()
            now = time.monotonic()
            digest = hashlib.md5(png).digest()
            if self.frames and self.frames[-1][2] == digest:
                self.frames[-1][1] = min(self.frames[-1][1] + (now - last), MAX_HOLD)
            else:
                self.frames.append([png, now - last, digest])
            last = now
            await asyncio.sleep(FRAME_EVERY)

    def save(self, path: Path):
        images, durations = [], []
        for png, seconds, _ in self.frames[1:]:
            img = Image.open(io.BytesIO(png)).convert("RGB")
            img = img.resize((GIF_WIDTH, round(img.height * GIF_WIDTH / img.width)), Image.LANCZOS)
            images.append(img.quantize(colors=128, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE))
            durations.append(max(60, int(seconds * 1000)))
        durations[-1] = 3000  # rest on the final frame before looping
        images[0].save(path, save_all=True, append_images=images[1:], duration=durations, loop=0, optimize=True)


async def caption(page, text: str):
    """A small step label at the bottom of the screen (styled through the DOM so the page's CSP allows it)."""
    await page.evaluate("""text => {
      let el = document.getElementById('demo-caption');
      if (!el) {
        el = document.createElement('div'); el.id = 'demo-caption';
        Object.assign(el.style, {position: 'fixed', left: '16px', bottom: '16px', pointerEvents: 'none',
          background: 'rgba(15, 23, 42, .92)', color: '#fff', padding: '10px 18px', borderRadius: '999px',
          font: '600 15px system-ui, sans-serif', zIndex: 9999, boxShadow: '0 6px 20px rgba(0,0,0,.25)'});
        document.body.appendChild(el);
      }
      el.textContent = text;
    }""", text)


async def pause(page, seconds: float):
    await page.wait_for_timeout(int(seconds * 1000))


async def storyboard(page, base: str):
    await page.goto(base + "/")
    await caption(page, "1 · An employee describes the problem")
    await pause(page, 1.2)
    await page.locator("#input").press_sequentially(
        "My VPN keeps disconnecting on Windows 11, error 809, on my Dell Latitude", delay=28)
    await pause(page, 0.4)
    await page.keyboard.press("Enter")
    await caption(page, "2 · A specialist AI agent troubleshoots with them")
    await page.locator(".msg.ai").first.wait_for(timeout=90_000)
    await pause(page, 3.5)
    code = (await page.inner_text("#ticket-code")).strip()
    ticket_id = await page.evaluate("code => fetch('/api/tickets').then(r => r.json())"
                                    ".then(all => all.find(t => t.code === code).id)", code)

    await caption(page, "3 · One click hands it to a human technician")
    await pause(page, 1.0)
    await page.click("#btn-escalate")
    await page.locator("#chat-header", has_text="Escalated").wait_for(timeout=60_000)
    await pause(page, 2.5)

    await page.goto(base + "/tickets#dashboard")
    await caption(page, "4 · IT sees it in the Technician Portal, already triaged")
    await pause(page, 2.5)
    await page.locator(f'#ticket-rows tr[data-id="{ticket_id}"]').click()
    await caption(page, "5 · A full handoff: details, AI diagnosis, steps tried")
    await pause(page, 2.0)
    await page.evaluate("document.querySelector('#d-body').scrollTo({top: 520, behavior: 'smooth'})")
    await pause(page, 2.5)
    await page.evaluate("document.querySelector('#d-body').scrollTo({top: 0, behavior: 'smooth'})")
    await pause(page, 1.0)
    await page.click("#a-claim")
    await caption(page, "6 · The technician claims it and replies")
    await pause(page, 1.0)
    await page.locator("#reply-text").press_sequentially(
        "Hi Jordan, I'm on it. Can you try connecting from your phone's hotspot?", delay=22)
    await page.click("#a-reply")
    await pause(page, 1.5)

    await page.goto(f"{base}/?ticket={ticket_id}")
    await caption(page, "7 · The employee gets the reply in the same chat")
    await page.locator(".msg.technician").last.wait_for(timeout=10_000)
    await pause(page, 3.0)


async def main(simulated: bool):
    port = free_port()
    server = start_server(port, simulated)
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            page = await browser.new_page(viewport=VIEWPORT, device_scale_factor=1)
            recorder = Recorder(page)
            task = asyncio.create_task(recorder.loop())
            try:
                await storyboard(page, f"http://127.0.0.1:{port}")
            finally:
                recorder.running = False
                await task
                await browser.close()
        OUTPUT.parent.mkdir(exist_ok=True)
        recorder.save(OUTPUT)
        print(f"Saved {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size / 1e6:.1f} MB, {len(recorder.frames)} frames)")
    finally:
        server.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Record docs/demo.gif")
    parser.add_argument("--simulated", action="store_true", help="use simulated AI replies (no API key needed)")
    asyncio.run(main(parser.parse_args().simulated))
