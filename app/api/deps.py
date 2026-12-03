"""Request dependencies shared by the API routers."""
import re

from fastapi import Depends, Header, HTTPException, Request

from app import config
from app import repository as repo
from app.services import limits

_VISITOR_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")


def client_ip(request: Request) -> str:
    if config.TRUST_PROXY_HEADERS:
        # The rightmost entry is added by our own proxy; earlier entries can be spoofed.
        forwarded = request.headers.get("x-forwarded-for", "")
        if forwarded:
            return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def ip_hash(request: Request) -> str:
    return limits.hash_ip(client_ip(request))


def visitor_id(x_visitor_id: str | None = Header(None)) -> str:
    """Anonymous per-browser ID: each visitor sees and acts on only their own chats."""
    if not x_visitor_id or not _VISITOR_ID.match(x_visitor_id):
        raise HTTPException(400, "Missing or invalid X-Visitor-Id header.")
    return x_visitor_id


def portal_scope(x_visitor_id: str | None = Header(None)) -> str:
    """The Technician Portal shows only this browser's tickets: every visitor gets a private demo."""
    return visitor_id(x_visitor_id)


def own_ticket(ticket_id: int, scope: str = Depends(portal_scope)) -> None:
    """Another browser's ticket looks like it doesn't exist."""
    if repo.ticket_visitor(ticket_id) != scope:
        raise HTTPException(status_code=404, detail="Ticket not found.")


def requester_rate_limit(request: Request) -> None:
    """Applied to every requester write (there are no logins in the demo)."""
    limits.check_rate("requester", ip_hash(request), config.REQUESTER_ACTIONS_PER_HOUR)


def technician_rate_limit(request: Request) -> None:
    """Applied to every technician write (the portal is open in the demo)."""
    limits.check_rate("technician", ip_hash(request), config.TECH_ACTIONS_PER_HOUR)
