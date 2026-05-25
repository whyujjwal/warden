"""Agent identity, scopes, and RBAC."""

from uuid import UUID


class IdentityService:
    """Placeholder — full implementation in Phase 2."""

    async def get_agent_status(self, agent_id: UUID) -> str:
        return "active"

    async def is_action_permitted(self, agent_id: UUID, action_type: str) -> bool:
        return True
