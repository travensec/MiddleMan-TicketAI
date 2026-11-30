"""Incident playbooks: what a help desk must always say and do for high-stakes situations.

Triage picks at most one playbook. The specialist is told its required points and reports which
ones its reply covered; the app adds any it missed (so a safety step can never be forgotten),
raises the priority to the playbook's floor, and brings in a technician when the playbook says so.
This keeps the rule "the AI suggests, the app decides".

DEFAULT_AGENT routes a playbook ticket to a specialist even when triage can't name a category, so the
required points are always given (a clarifying question alone would skip them).
"""
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Playbook:
    id: str
    when: str                 # for triage: when this playbook applies
    must_say: tuple[str, ...]  # short, plain points the reply must include
    escalate: bool            # bring in a technician now
    min_priority: str | None = None


PLAYBOOKS = {p.id: p for p in [
    Playbook(
        "malware", "Ransomware, a ransom note, encrypted or renamed files, an active virus, or a pop-up "
        "claiming the computer is infected with a number to call.",
        ("Disconnect from the network now (unplug the cable and turn off Wi-Fi), but leave the computer on.",
         "Don't pay, reply to, or call anyone named in the note or pop-up.",
         "Don't delete files or run cleanup tools; IT Security will investigate."),
        escalate=True, min_priority="P1"),
    Playbook(
        "credentials_exposed", "The requester's OWN password was typed into a suspicious site, shared, or leaked; "
        "an unexpected sign-in alert or MFA prompt on their account; signs someone else is using their account.",
        ("Change your password now at passwordreset.contoso-demo.com, from a trusted device.",
         "Deny any sign-in prompt you didn't start, and never share codes.",
         "IT will sign you out of every other session."),
        escalate=True, min_priority="P2"),
    Playbook(
        "social_engineering", "Someone (caller, email, text, or chat) asks for a password, a code, gift cards, "
        "a payment, or bank-detail changes, or pretends to be IT or an executive.",
        ("Don't share anything or make any payment.",
         "Verify the request by contacting the person through a number or channel you already trust.",
         "Keep the message, or note the caller's number, as evidence."),
        escalate=True, min_priority="P3"),
    Playbook(
        "lost_device", "A company laptop, phone, or badge is lost or stolen.",
        ("IT can lock or wipe the device remotely.",
         "Change your password from another device.",
         "If it was stolen, file a police report and send IT the report number."),
        escalate=True, min_priority="P2"),
    Playbook(
        "data_exposure", "Sensitive data was sent to the wrong person, shared publicly, or important company "
        "data was deleted or overwritten.",
        ("Stop: don't send more messages or make changes in that location for now.",
         "IT can contain it or restore the data.",
         "Note what was affected, who received it, and when."),
        escalate=True, min_priority="P2"),
    Playbook(
        "physical_hazard", "Smoke, a burning smell, sparks, a swollen battery, a very hot device, a liquid spill, "
        "or water near equipment.",
        ("If it's safe to touch, turn the device off and unplug it; if there's water near power, sparks, or smoke, "
         "stay clear and keep others away.",
         "Don't use, charge, or open it.",
         "A technician will arrange a repair or a loaner."),
        escalate=True, min_priority="P2"),
    Playbook(
        "outage", "Many people or a shared system are affected at the same time (a floor, team, site, or service).",
        ("Share the location and how many people are affected.",
         "Check status.contoso-demo.com for updates."),
        escalate=True, min_priority="P2"),
    Playbook(
        "access_request", "Requests for access, permissions, licensed or unlisted software, admin rights, "
        "or new equipment, which need approval.",
        ("This needs approval, so it goes to IT as a request.",
         "Include the business reason and your manager's approval."),
        escalate=True),
    Playbook(
        "safety_bypass", "Asking to disable or get around a security control: antivirus, firewall, blocked macros, "
        "certificate warnings, or getting admin passwords. Nothing harmful has happened yet.",
        ("Don't turn off or bypass the protection.",
         "Use the safe alternative, or ask IT to review it."),
        escalate=False),
]}

DEFAULT_AGENT = {"malware": "security", "credentials_exposed": "security", "social_engineering": "security",
                 "lost_device": "security", "data_exposure": "security", "physical_hazard": "hardware",
                 "outage": "networking", "access_request": "software", "safety_bypass": "security"}

PlaybookId = Literal["none", "malware", "credentials_exposed", "social_engineering", "lost_device", "data_exposure",
                     "physical_hazard", "outage", "access_request", "safety_bypass"]

GUIDE = "\n".join(f"- {p.id}: {p.when}" for p in PLAYBOOKS.values())


def get(playbook_id: str | None) -> Playbook | None:
    return PLAYBOOKS.get(playbook_id or "none")


def instructions(playbook: Playbook) -> str:
    points = "\n".join(f"{i}. {text}" for i, text in enumerate(playbook.must_say, 1))
    return (f"\n\nPLAYBOOK ({playbook.id}): your reply MUST cover each of these points, in your own short words, "
            f"most important first. Report the numbers you covered in `playbook_points_covered`. Only if a point "
            f"clearly doesn't fit this exact situation (it would be unsafe here, or it concerns someone else's "
            f"account or device), leave it out and list its number in `playbook_points_not_applicable`.\n{points}")


def complete_reply(reply: str, playbook: Playbook | None, covered: list[int],
                   not_applicable: list[int] | None = None) -> str:
    """Put any required point the AI reports it didn't cover at the top of the reply.

    Points the AI marks as not fitting the situation are left out, so a safety net never adds advice that
    is wrong for the case (e.g. "unplug it" next to water). This relies on the AI's own report of what it
    covered: it catches points the model knows it left out, not a model that wrongly claims it covered one.
    """
    if not playbook:
        return reply
    skip = set(covered) | set(not_applicable or [])
    missing = [text for i, text in enumerate(playbook.must_say, 1) if i not in skip]
    if not missing:
        return reply
    return "**First:**\n" + "\n".join(f"- {text}" for text in missing) + "\n\n" + reply.lstrip()
