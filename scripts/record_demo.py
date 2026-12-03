"""Record the README demo (docs/demo.gif) and screenshots (docs/images/).

    python scripts/record_demo.py              # real AI if .env has a key (recommended)
    python scripts/record_demo.py --simulated  # simulated AI, no key needed

Needs the dev requirements (pip install -r requirements-dev.txt) and
`python -m playwright install chromium`. It starts its own server on a spare port with a
throwaway database, so your real tickets are never touched.

How it stays natural: Chromium's screencast sends a frame whenever the page changes, so typing,
scrolling, and the pointer are captured at real speed (up to FPS frames per second). Waiting for
the AI is shown at real speed for a moment, then cut, like an edit in a screen recording, so the
GIF has no dead time but nothing is ever sped up.
"""
import argparse
import asyncio
import base64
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

# The Technician Portal shows a one-time "demo access" notice; the recording skips it.
SKIP_DEMO_NOTICE = "localStorage.setItem('mm_demo_notice_seen', '1')"
# Each browser sees only its own tickets; the recorder uses the sample tickets' browser ID so they appear.
USE_SAMPLE_TICKETS = "localStorage.setItem('mm_visitor_id', 'seed-demo-browser')"

ROOT = Path(__file__).resolve().parent.parent
GIF = ROOT / "docs" / "demo.gif"
SHOTS = ROOT / "docs" / "images"
VIEWPORT = {"width": 1280, "height": 760}
GIF_WIDTH = 1000
FPS = 20                 # frames per second, at most
WAIT_SHOWN = 1.5         # seconds of any AI wait kept in the GIF (at real speed); the rest is cut
END_HOLD_MS = 3500       # rest on the last frame before the GIF loops

ISSUE = "My VPN keeps disconnecting on Windows 11 with error 809. I'm on my Dell Latitude 5440 at home."
REPLY = "Thanks, Jordan. I'm looking at your VPN now. Could you try connecting through your phone's hotspot?"


# ---------------------------------------------------------------- server

def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_server(port: int, simulated: bool) -> subprocess.Popen:
    env = {**os.environ, "DATABASE_PATH": str(Path(tempfile.mkdtemp()) / "demo.db"), "SEED_DEMO_DATA": "true",
           "DEMO_MESSAGE_LIMIT": "0"}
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


# ---------------------------------------------------------------- recording

class Recorder:
    """Collects screencast frames on a playback clock that always runs at real speed.
    While `waiting` is set (the AI is thinking), only the first WAIT_SHOWN seconds are kept;
    later frames are dropped and the clock pauses, which plays back as a clean cut."""

    def __init__(self):
        self.frames: list[tuple[float, bytes]] = []  # (playback seconds, jpeg)
        self.clock = 0.0
        self.last_real = None
        self.waiting = False
        self.wait_started = None

    async def attach(self, page):
        self.cdp = await page.context.new_cdp_session(page)
        self.cdp.on("Page.screencastFrame", lambda f: asyncio.ensure_future(self._frame(f)))
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92, "everyNthFrame": 1,
                                                     "maxWidth": VIEWPORT["width"], "maxHeight": VIEWPORT["height"]})

    async def _frame(self, frame):
        await self.cdp.send("Page.screencastFrameAck", {"sessionId": frame["sessionId"]})
        now = frame["metadata"]["timestamp"]
        if self.waiting:
            self.wait_started = self.wait_started or now
            if now - self.wait_started > WAIT_SHOWN:  # cut: drop the frame and pause the clock
                self.last_real = now
                return
        else:
            self.wait_started = None
        if self.last_real is not None:
            self.clock += min(now - self.last_real, 4.0)  # never hold one frame longer than a few seconds
        self.last_real = now
        self.frames.append((self.clock, base64.b64decode(frame["data"])))

    async def stop(self):
        await self.cdp.send("Page.stopScreencast")

    def save_gif(self, path: Path) -> tuple[int, float]:
        # Keep at most FPS frames per second; each frame lasts until the next one.
        kept, next_time = [], -1.0
        for t, jpeg in self.frames:
            if t >= next_time:
                kept.append((t, jpeg))
                next_time = t + 1 / FPS
        images = []
        for _, jpeg in kept:
            img = Image.open(io.BytesIO(jpeg)).convert("RGB")
            images.append(img.resize((GIF_WIDTH, round(img.height * GIF_WIDTH / img.width)), Image.LANCZOS))
        durations = [max(20, round((b[0] - a[0]) * 1000)) for a, b in zip(kept, kept[1:], strict=False)]
        durations.append(END_HOLD_MS)
        # One shared palette for every frame, so still areas never shimmer between frames.
        step = max(1, len(images) // 6)
        sample = Image.new("RGB", (GIF_WIDTH, images[0].height * 6))
        for i, img in enumerate(images[::step][:6]):
            sample.paste(img, (0, i * images[0].height))
        palette = sample.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
        frames = [img.quantize(palette=palette, dither=Image.Dither.NONE) for img in images]
        frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
        return len(frames), sum(durations) / 1000


# ---------------------------------------------------------------- on-screen pointer and captions
# Styled through the DOM (element.style), which the app's Content-Security-Policy allows.

OVERLAY_JS = """() => {
  if (document.getElementById('demo-pointer')) return;
  // A standard arrow cursor (black with a white outline), tip at the pointer position.
  const ns = 'http://www.w3.org/2000/svg';
  const p = document.createElementNS(ns, 'svg'); p.id = 'demo-pointer';
  p.setAttribute('width', '22'); p.setAttribute('height', '28'); p.setAttribute('viewBox', '0 0 22 28');
  const arrow = document.createElementNS(ns, 'path');
  arrow.setAttribute('d', 'M2 2 L2 22 L7.5 16.8 L11.2 25.5 L14.6 24 L10.9 15.4 L18.5 15.4 Z');
  arrow.setAttribute('fill', '#111827'); arrow.setAttribute('stroke', '#ffffff');
  arrow.setAttribute('stroke-width', '1.6'); arrow.setAttribute('stroke-linejoin', 'round');
  p.appendChild(arrow);
  Object.assign(p.style, {position: 'fixed', left: '640px', top: '420px', margin: '-2px 0 0 -2px',
    zIndex: 10000, pointerEvents: 'none', transformOrigin: '2px 2px',
    filter: 'drop-shadow(0 1px 1.5px rgba(0,0,0,.35))',
    transition: 'left .85s ease-in-out, top .85s ease-in-out, transform .12s ease-out'});
  const c = document.createElement('div'); c.id = 'demo-caption';
  Object.assign(c.style, {position: 'fixed', left: '50%', bottom: '18px', transform: 'translateX(-50%)',
    background: 'rgba(15, 23, 42, .94)', color: '#fff', padding: '10px 20px', borderRadius: '999px',
    font: '600 15px system-ui, sans-serif', zIndex: 10001, pointerEvents: 'none', whiteSpace: 'nowrap',
    boxShadow: '0 6px 20px rgba(0,0,0,.25)', opacity: 0, transition: 'opacity .3s'});
  document.body.append(p, c);
}"""
MOVE_JS = ("([x, y]) => Object.assign(document.getElementById('demo-pointer').style, "
           "{left: x + 'px', top: y + 'px'})")


class Director:
    """Drives the browser like a person would, with a visible pointer and a caption for each step."""

    def __init__(self, page, recorder: Recorder, base: str):
        self.page, self.rec, self.base = page, recorder, base
        self.pointer = [640, 420]
        self.text = ""

    async def goto(self, path: str):
        await self.page.goto(self.base + path)
        await self.page.evaluate(OVERLAY_JS)
        await self.page.evaluate(MOVE_JS, self.pointer)
        if self.text:
            await self.caption(self.text)

    async def caption(self, text: str):
        self.text = text
        await self.page.evaluate("t => { const c = document.getElementById('demo-caption'); c.textContent = t; "
                                 "c.style.opacity = t ? 1 : 0; }", text)

    async def pause(self, seconds: float):
        await self.page.wait_for_timeout(int(seconds * 1000))

    async def point(self, locator):
        await locator.scroll_into_view_if_needed()
        box = await locator.bounding_box()
        self.pointer = [box["x"] + box["width"] / 2, box["y"] + box["height"] / 2]
        await self.page.evaluate(MOVE_JS, self.pointer)
        await self.pause(1.0)

    async def click(self, locator):
        await self.point(locator)
        await self.page.evaluate("() => document.getElementById('demo-pointer').style.transform = 'scale(.88)'")
        await locator.click()
        await self.pause(0.18)
        await self.page.evaluate("() => document.getElementById('demo-pointer').style.transform = ''")

    async def type(self, locator, text: str, delay: int = 45):
        await self.click(locator)
        await locator.press_sequentially(text, delay=delay)

    async def wait_for_ai(self, locator, timeout: int = 90_000):
        """Wait for the AI; only the start of the wait is kept in the recording."""
        self.rec.waiting = True
        try:
            await locator.wait_for(timeout=timeout)
        finally:
            self.rec.waiting = False

    async def scroll_drawer_to(self, panel: str | None):
        top = "0" if panel is None else f"el.querySelector('[data-panel=\"{panel}\"]').offsetTop - 12"
        await self.page.locator("#d-body").evaluate(f"el => el.scrollTo({{top: {top}, behavior: 'smooth'}})")


async def storyboard(d: Director) -> int:
    page = d.page
    await d.goto("/")
    await d.caption("A user submits an IT issue through the support chat")
    await d.pause(1.2)
    await d.type(page.locator("#input"), ISSUE)
    await d.pause(0.4)
    await page.keyboard.press("Enter")
    await d.caption("The triage agent routes it to a specialist, who responds with next steps")
    await d.wait_for_ai(page.locator(".msg.ai").first)
    await d.pause(4.5)
    code = (await page.inner_text("#ticket-code")).strip()
    ticket_id = await page.evaluate(
        "c => fetch('/api/tickets').then(r => r.json()).then(all => all.find(t => t.code === c).id)", code)

    await d.caption("The user requests a technician")
    await d.click(page.locator("#btn-escalate"))
    await d.wait_for_ai(page.locator("#chat-header", has_text="Escalated"))
    await d.pause(2.5)

    await d.caption("The ticket appears on the IT dashboard with its priority and wait time")
    await d.goto("/tickets#dashboard")
    await d.pause(2.8)
    row = page.locator(f'#ticket-rows tr[data-id="{ticket_id}"]')
    await d.caption("A technician claims the ticket")
    await d.click(row.locator("[data-claim]"))
    await d.pause(1.4)
    await d.caption("The ticket includes the extracted device details and the AI diagnosis")
    await d.click(row.locator(".cell-issue"))
    await d.pause(2.2)
    await d.scroll_drawer_to("details")
    await d.pause(3.0)
    await d.scroll_drawer_to("diagnosis")
    await d.pause(2.5)
    tried = page.locator('[data-step][data-mark="tried"]').first
    if await tried.count():
        await d.caption("Completed troubleshooting steps are recorded")
        await d.click(tried)
        await d.pause(1.4)
    await d.scroll_drawer_to(None)
    await d.pause(0.8)
    await d.caption("The technician responds in the user's conversation")
    await d.type(page.locator("#reply-text"), REPLY, delay=35)
    await d.click(page.locator("#a-reply"))
    await d.pause(1.5)
    d.rec.waiting = True   # let the "is typing" indicator expire (7s); cut from the recording
    await d.pause(7.5)
    d.rec.waiting = False

    await d.caption("The user receives the response in the same chat")
    await d.goto(f"/?ticket={ticket_id}")
    await page.locator(".msg.technician").last.wait_for(timeout=10_000)
    await d.pause(3.5)
    return ticket_id


# ---------------------------------------------------------------- screenshots

async def screenshots(browser, storage_state, base: str, ticket_id: int):
    SHOTS.mkdir(parents=True, exist_ok=True)
    for old in SHOTS.glob("*.png"):
        old.unlink()
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2,
                                    storage_state=storage_state)
    await ctx.add_init_script(SKIP_DEMO_NOTICE)
    page = await ctx.new_page()
    await page.goto(f"{base}/?ticket={ticket_id}")
    await page.locator(".msg.technician").last.wait_for()
    await page.wait_for_timeout(800)
    await page.screenshot(path=SHOTS / "support-chat.png")
    await page.goto(f"{base}/tickets#dashboard")
    await page.wait_for_timeout(1500)
    await page.screenshot(path=SHOTS / "technician-dashboard.png")
    await page.locator(f'#ticket-rows tr[data-id="{ticket_id}"] .cell-issue').click()
    await page.wait_for_timeout(1200)
    await page.locator("#d-body").evaluate(
        "el => el.scrollTo(0, el.querySelector('[data-panel=\"details\"]').offsetTop - 12)")
    await page.wait_for_timeout(400)
    await page.screenshot(path=SHOTS / "ticket-detail.png")
    await ctx.close()

    # Phone: the support chat and the IT dashboard side by side.
    phone = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                      is_mobile=True, has_touch=True, storage_state=storage_state)
    await phone.add_init_script(SKIP_DEMO_NOTICE)
    page = await phone.new_page()
    shots = []
    for path in (f"/?ticket={ticket_id}", "/tickets#dashboard"):
        await page.goto(base + path)
        await page.wait_for_timeout(1500)
        shots.append(Image.open(io.BytesIO(await page.screenshot())).convert("RGB"))
    await phone.close()
    # Same 16:10 shape as the desktop screenshots, so the README grid lines up.
    gap, pad = 80, 56
    w, h = shots[0].size
    height = h + pad * 2
    width = round(height * 1.6)
    canvas = Image.new("RGB", (width, height), "#e9edf3")
    left = (width - (w * 2 + gap)) // 2
    for i, shot in enumerate(shots):
        canvas.paste(shot, (left + i * (w + gap), pad))
    canvas.save(SHOTS / "mobile.png")
    for png in SHOTS.glob("*.png"):  # smaller files, same pixels
        Image.open(png).save(png, optimize=True)


# ---------------------------------------------------------------- main

async def main(simulated: bool, skip_screenshots: bool):
    port = free_port()
    server = start_server(port, simulated)
    base = f"http://127.0.0.1:{port}"
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch()
            ctx = await browser.new_context(viewport=VIEWPORT, device_scale_factor=1)
            await ctx.add_init_script(SKIP_DEMO_NOTICE)
            await ctx.add_init_script(USE_SAMPLE_TICKETS)
            page = await ctx.new_page()
            recorder = Recorder()
            await recorder.attach(page)
            ticket_id = await storyboard(Director(page, recorder, base))
            await recorder.stop()
            state = await ctx.storage_state()
            await ctx.close()
            GIF.parent.mkdir(exist_ok=True)
            frames, seconds = recorder.save_gif(GIF)
            print(f"Saved docs/demo.gif: {frames} frames, {seconds:.0f}s, {GIF.stat().st_size / 1e6:.1f} MB")
            if not skip_screenshots:
                await screenshots(browser, state, base, ticket_id)
                print("Saved docs/images/: support-chat, technician-dashboard, ticket-detail, mobile")
            await browser.close()
    finally:
        server.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Record docs/demo.gif and the README screenshots")
    parser.add_argument("--simulated", action="store_true", help="use simulated AI replies (no API key needed)")
    parser.add_argument("--no-screenshots", action="store_true", help="only record the GIF")
    args = parser.parse_args()
    asyncio.run(main(args.simulated, args.no_screenshots))
