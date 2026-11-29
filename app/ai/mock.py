"""Deterministic stand-in for the AI, used without an API key or past the daily budget.

Produces the same structured outputs as the real agents so every downstream code
path is exercised. Replies are flagged as simulated in the UI.
"""
import re

from app import rules
from app.ai.schemas import DetailsResult, SpecialistResult, TriageResult

_KEYWORDS = {
    "security": ["phish", "hack", "login from", "logged in", "suspicious", "malware", "virus",
                 "ransom", "stolen", "password", "compromis", "unauthorized"],
    "networking": ["wifi", "wi-fi", "internet", "network", "vpn", "dns", "ethernet", "ping",
                   "website", "connect"],
    "hardware": ["monitor", "screen", "printer", "keyboard", "mouse", "battery", "charg",
                 "usb", "dock", "overheat", "won't turn on", "fan", "display"],
    "software": ["crash", "outlook", "excel", "word", "teams", "install", "update", "error",
                 "app", "software", "browser", "freez"],
}

_FIRST_REPLY = {
    "networking": (
        "Let's narrow down where the connection breaks.\n\n"
        "1. Open **PowerShell** and run this. It shows your IP address and gateway:\n"
        "```\nipconfig\n```\n"
        "2. Then test raw internet access, without DNS:\n"
        "```\nping 8.8.8.8\n```\n"
        "Paste the results here and I'll interpret them.",
        ["Run ipconfig and report IPv4 address and default gateway",
         "Run ping 8.8.8.8 and report whether replies are received"],
        ["DNS resolution failure", "No valid IP address from DHCP"],
        ["Ping works but websites don't", "Ping says request timed out", "Here's my ipconfig output"]),
    "software": (
        "Let's gather a few details first:\n\n"
        "- Which application and version?\n"
        "- The exact error message or code, if any\n"
        "- Did anything change recently (update, new install)?\n\n"
        "Meanwhile, try fully closing the app and reopening it.",
        ["Fully close and reopen the application"],
        ["Corrupted application settings", "Recent update conflict"],
        ["Reopening it fixed it", "It still crashes", "I got an error code"]),
    "hardware": (
        "Let's start with the simplest checks:\n\n"
        "1. Make sure the cable is firmly connected at **both** ends.\n"
        "2. Try a different port or cable if you have one.\n\n"
        "Tell me what you see after each step.",
        ["Reseat the cable at both ends", "Try a different port or cable"],
        ["Loose or faulty cable", "Port or device failure"],
        ["Reseating the cable fixed it", "Still nothing on screen", "I don't have a spare cable"]),
    "security": (
        "Thanks for reporting this quickly. For now:\n\n"
        "- **Do not** click any links or open attachments related to this.\n"
        "- Do not share any codes or passwords with anyone, including IT.\n"
        "- If prompted, change your password only through the official company portal.\n\n"
        "I've flagged this for the security team.",
        ["Avoid interacting with the suspicious item", "Change password via the official portal"],
        ["Credential phishing", "Account compromise"],
        ["I already clicked the link", "I changed my password", "I got another alert"]),
}

_FOLLOW_UP = ("Thanks for the update. In demo mode I can't analyze results in detail, so tell me "
              "whether the issue is fixed now, or request a technician with the option below.")


def triage(text: str) -> TriageResult:
    lowered = text.lower()
    category = next((c for c, words in _KEYWORDS.items() if any(w in lowered for w in words)), "general")
    priority = {"security": "P2", "networking": "P3", "software": "P3", "hardware": "P3"}.get(category, "P4")
    if category == "networking" and "vpn" in lowered:
        priority = "P2"
    return TriageResult(
        category=category, priority=priority, summary=text[:60],
        missing_information=["Operating system", "When the problem started"],
        clarifying_question="" if category != "general" else
            "Could you describe what isn't working: a network, an application, a device, or an account?",
        security_incident=category == "security", affects_multiple_users=False,
        blocks_essential_work=priority == "P2",
        routing_explanation=f"[Simulated] keyword match for '{category}'.",
        requester_confirmed_fixed=rules.says_fixed(text),
        suggested_replies=["My internet isn't working", "An app keeps crashing", "My screen won't turn on"],
    )


def specialist(agent: str, latest_message: str, steps: list[dict]) -> SpecialistResult:
    reply, new_steps, causes, suggestions = _FIRST_REPLY[agent]
    if steps:  # follow-up message: acknowledge instead of repeating the first steps
        reply, new_steps = _FOLLOW_UP, []
        suggestions = ["That fixed it", "It's still not working", "I'm seeing a new error"]
    found = details([latest_message])
    return SpecialistResult(
        reply=reply, reroute_to="none",
        requester_confirmed_fixed=rules.says_fixed(latest_message),
        diagnostic_summary=f"[Simulated] {agent} issue under investigation.",
        potential_causes=causes, new_steps=new_steps, step_updates=[], symptoms=[],
        error_messages=found.error_messages, device_info=found.device_info, operating_system=found.operating_system,
        recommended_next_steps=["Review the conversation transcript"],
        suggested_priority="P3", escalation_recommended=False, escalation_reason="",
        suggested_replies=suggestions,
    )


_OS = re.compile(r"\b(windows\s?1[01]|windows\s?[78]|macos(?:\s\w+)?|mac\s?os|ubuntu|linux|chromeos|ios|android)\b",
                 re.IGNORECASE)
_DEVICE = re.compile(r"\b((?:dell|hp|lenovo|thinkpad|macbook|surface|asus|acer)(?:\s[\w-]+){0,2})", re.IGNORECASE)
_HEX_CODE = re.compile(r"\b(0x[0-9a-f]{6,8})\b", re.IGNORECASE)
_ERROR_CODE = re.compile(r"\berror\s(?:code\s)?([a-z]*\d[\w-]*)", re.IGNORECASE)


def details(requester_messages: list[str]) -> DetailsResult:
    """Pattern-based stand-in for the details extractor."""
    text = "\n".join(requester_messages)
    os_match, device_match = _OS.search(text), _DEVICE.search(text)
    return DetailsResult(
        operating_system=os_match.group(1) if os_match else "",
        device_info=device_match.group(1) if device_match else "",
        error_messages=sorted({m.group(1) for m in _HEX_CODE.finditer(text)}
                              or {m.group(1) for m in _ERROR_CODE.finditer(text)}),
        symptoms=[],
    )
