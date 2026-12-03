"""Optional example tickets so a fresh demo's Technician Portal isn't empty.

Run manually:  python -m app.seed
Or set SEED_DEMO_DATA=true to seed on startup (only when there are no tickets).
"""
import json

from app.db import connect, init_db, now

# Not a valid browser ID (the API rejects ':'), so nobody can act as these requesters.
SEED_VISITOR_ID = "seed-demo-browser"  # the demo recorder uses this ID to see the sample tickets

EXAMPLES = [
    {
        "employee_id": 4, "technician_id": None, "agent": "security", "priority": "P1", "status": "Escalated",
        "summary": "Files renamed with unknown extension and ransom note on desktop",
        "description": "All my files on the shared drive suddenly have a weird extension and there's a "
                       "text file on my desktop asking for payment.",
        "diagnosis": "Indicators consistent with ransomware: mass file renaming and a ransom note.",
        "causes": ["Ransomware infection"],
        "impact": "Possible spread to shared drives",
        "warning": "Critical (P1) security issue: possible security incident.",
        "escalation": "Critical (P1) issue: immediate technician response required.",
        "steps": [],
        "messages": [
            ("requester", "Elena Novak", "All my files on the shared drive suddenly have a weird extension and "
                                        "there's a text file on my desktop asking for payment."),
            ("ai", "Security Specialist", "This looks serious, so please do these two things now:\n\n"
                                          "1. **Disconnect from the network**: unplug the Ethernet cable and turn off Wi-Fi.\n"
                                          "2. **Do not** pay, open the note again, or restart the computer.\n\n"
                                          "I've notified the IT security team. A technician will contact you here."),
            ("ai", "Security Specialist", "I've passed this ticket to the IT team. A technician has been notified "
                                          "and will respond here shortly."),
        ],
    },
    {
        "employee_id": 3, "technician_id": 1, "agent": "networking", "priority": "P2", "status": "In Progress",
        "summary": "Cannot connect to corporate VPN while working remotely",
        "description": "I cannot connect to the corporate VPN and I can't access any systems I need for work.",
        "diagnosis": "VPN client fails at authentication; home internet works.",
        "causes": ["Expired VPN certificate", "VPN client configuration"],
        "impact": "Requester cannot do essential work",
        "warning": "High (P2) networking issue: requester cannot do essential work.",
        "escalation": "Requester asked for a human technician.",
        "steps": [("Run ping 8.8.8.8 to confirm internet access", "Replies received", "not_resolved")],
        "messages": [
            ("requester", "Marcus Lee", "I cannot connect to the corporate VPN and I can't access any systems "
                                       "I need for work."),
            ("ai", "Networking Specialist", "Let's confirm your home internet works first. Run:\n"
                                            "```\nping 8.8.8.8\n```\nand tell me if you get replies."),
            ("requester", "Marcus Lee", "Ping works fine. VPN says authentication failed."),
            ("requester", "Marcus Lee", "thanks"),
            ("technician", "Alex Carter", "Thanks Marcus. Your VPN certificate expired yesterday. I'm issuing "
                                          "a new one now and will message you when it's ready."),
        ],
    },
    {
        "employee_id": 2, "technician_id": None, "agent": "hardware", "priority": "P3", "status": "Resolved",
        "summary": "External monitor stopped displaying",
        "description": "My external monitor suddenly stopped displaying anything.",
        "diagnosis": "Monitor input source had switched; resolved by selecting HDMI.",
        "causes": ["Wrong monitor input source"],
        "impact": None, "warning": None, "escalation": None,
        "steps": [("Select HDMI with the monitor's Input/Source button",
                   "Input was on DisplayPort; switching to HDMI fixed it", "resolved")],
        "messages": [
            ("requester", "Priya Shah", "My external monitor suddenly stopped displaying anything."),
            ("ai", "Hardware Specialist", "Let's check the simple things first:\n\n"
                                          "1. Press the monitor's **Input/Source** button and select HDMI.\n"
                                          "2. Make sure the cable is firmly connected at both ends."),
            ("requester", "Priya Shah", "The input was set to DisplayPort. Switching to HDMI fixed it!"),
            ("system", "System", "Thanks for confirming. This ticket is marked **Resolved**."),
        ],
    },
]


def seed_demo_data() -> bool:
    """Insert the examples if the database has no tickets. Returns True if inserted."""
    with connect() as conn:
        if conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]:
            return False
        ts = now()
        for ex in EXAMPLES:
            resolved = ex["status"] == "Resolved"
            cur = conn.execute(
                "INSERT INTO tickets (visitor_id, employee_id, technician_id, category, assigned_agent, priority, "
                "status, summary, original_description, diagnostic_summary, potential_causes, business_impact, "
                "early_warning, early_warning_reason, early_warning_at, escalation_reason, escalated_at, "
                "resolution_summary, resolved_at, routing_explanation, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (SEED_VISITOR_ID, ex["employee_id"], ex["technician_id"], ex["agent"], ex["agent"],
                 ex["priority"], ex["status"], ex["summary"], ex["description"], ex["diagnosis"],
                 json.dumps(ex["causes"]), ex["impact"], int(bool(ex["warning"])), ex["warning"],
                 ts if ex["warning"] else None, ex["escalation"], ts if ex["escalation"] else None,
                 "Requester confirmed the issue is resolved." if resolved else None, ts if resolved else None,
                 "Example ticket (demo seed data).", ts, ts))
            ticket_id = cur.lastrowid
            conn.executemany(
                "INSERT INTO troubleshooting_steps (ticket_id, description, agent, requester_result, outcome, "
                "created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(ticket_id, desc, ex["agent"], result, outcome, ts, ts) for desc, result, outcome in ex["steps"]])
            conn.executemany(
                "INSERT INTO messages (ticket_id, sender_type, sender_name, content, created_at) VALUES (?, ?, ?, ?, ?)",
                [(ticket_id, kind, name, content, ts) for kind, name, content in ex["messages"]])
            conn.executemany(
                "INSERT INTO ticket_events (ticket_id, event_type, description, actor, created_at) VALUES (?, ?, ?, ?, ?)",
                [(ticket_id, kind, text, actor, ts) for kind, text, actor in _milestones(ex, conn)])
        return True


def _milestones(ex: dict, conn) -> list[tuple]:
    """The events a real ticket in this state would have, so Recent activity isn't empty."""
    events = [("created", "Example ticket created (demo seed data).", None)]
    if ex["warning"]:
        events.append(("early_warning", f"Early warning raised: {ex['warning']}", None))
    if ex["escalation"]:
        events.append(("escalated", f"Escalated to the IT queue: {ex['escalation']}", None))
    if ex["technician_id"]:
        name = conn.execute("SELECT name FROM technicians WHERE id = ?", (ex["technician_id"],)).fetchone()[0]
        events.append(("technician_assigned", f"Claimed by {name}.", name))
    if ex["status"] == "Resolved":
        events.append(("resolution_confirmed", "Requester confirmed the issue is resolved.", None))
    return events


if __name__ == "__main__":
    init_db()
    print("Demo tickets added." if seed_demo_data() else "Tickets already exist; seed skipped.")
