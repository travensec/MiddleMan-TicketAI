"""Run MiddleMan with one command:  python run.py

First run: creates a private virtual environment (.venv) and installs the
requirements. Every run: starts the app and opens it in your browser.
Without an OpenAI key in .env the app runs in simulated mode, so no setup is needed.

Options:  --port 8000   --no-browser   --empty (start without the example tickets)
"""
import argparse
import hashlib
import os
import socket
import subprocess
import sys
import threading
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
VENV_PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
STAMP = VENV / ".requirements-hash"


def _check_python() -> None:
    if sys.version_info < (3, 12):  # noqa: UP036 (runs before the 3.12 requirement can be enforced)
        sys.exit(f"MiddleMan needs Python 3.12 or newer (this is {sys.version.split()[0]}). "
                 "Get it from https://www.python.org/downloads/")


def _port_free(port: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", port)) != 0


def _seed_default(seed: bool) -> None:
    """Example tickets on by default, unless .env decides or --empty was given."""
    env_file = ROOT / ".env"
    in_env_file = env_file.exists() and any(
        line.strip().startswith("SEED_DEMO_DATA=") for line in env_file.read_text(encoding="utf-8").splitlines())
    if not seed:
        os.environ["SEED_DEMO_DATA"] = "false"
    elif not in_env_file:
        os.environ.setdefault("SEED_DEMO_DATA", "true")


def _in_project_venv() -> bool:
    return Path(sys.prefix).resolve() == VENV.resolve()


def _prepare_venv() -> None:
    """Create .venv and install requirements, but only when they changed."""
    if not VENV_PYTHON.exists():
        print("First run: creating a virtual environment in .venv ...")
        if "onedrive" in str(ROOT).lower():
            print("  Tip: this folder syncs to OneDrive. If installing fails with 'Access is denied',\n"
                  "  pause OneDrive syncing for a minute and run this again.")
        venv.create(VENV, with_pip=True)
    wanted = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    if not STAMP.exists() or STAMP.read_text().strip() != wanted:
        print("Installing requirements (one time, about a minute) ...")
        subprocess.check_call([str(VENV_PYTHON), "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                               "-r", str(REQUIREMENTS)])
        STAMP.write_text(wanted)


def _serve(port: int, open_browser: bool, seed: bool) -> None:
    os.chdir(ROOT)
    _seed_default(seed)
    if not _port_free(port):
        sys.exit(f"Port {port} is already in use (is MiddleMan already running?). Try: python run.py --port 8001")
    import uvicorn  # installed in .venv by _prepare_venv

    from app import config  # reads .env

    url = f"http://127.0.0.1:{port}"
    print(f"\n  MiddleMan is running at {url}\n  Technician Portal: {url}/tickets\n  Press Ctrl+C to stop.\n")
    if config.AI_MODE != "live":
        print("  Note: without an OpenAI API key set in .env, the AI is simulated (simple rule-based replies).\n"
              "  To use the real AI, copy .env.example to .env and add your key. See the README.\n")
    if open_browser:
        threading.Timer(1.5, webbrowser.open, args=[url]).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=port, log_level="warning")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MiddleMan - TicketAI locally.")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--no-browser", action="store_true", help="don't open a browser tab")
    parser.add_argument("--empty", action="store_true", help="start without the example tickets")
    args = parser.parse_args()

    _check_python()
    try:
        _prepare_venv()  # also re-installs when requirements.txt changed (e.g. after a git pull)
        if _in_project_venv():
            _serve(args.port, not args.no_browser, seed=not args.empty)
        else:
            # Hand over to the .venv interpreter so the installed packages are used.
            sys.exit(subprocess.call([str(VENV_PYTHON), str(ROOT / "run.py"), *sys.argv[1:]]))
    except KeyboardInterrupt:  # Ctrl+C: stop quietly
        if _in_project_venv():
            print("Stopped.")


if __name__ == "__main__":
    main()
