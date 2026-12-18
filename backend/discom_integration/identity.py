import hashlib

from backend.discom_integration.schemas import DiscomEvent


def generate_event_id(event: DiscomEvent) -> str:
    """
    Generate a deterministic identifier for a DISCOM event.

    The same provider and provider event ID always produce
    the same identifier.
    """
    identity = f"{event.provider}:{event.provider_event_id}"

    return hashlib.sha256(identity.encode("utf-8")).hexdigest()
