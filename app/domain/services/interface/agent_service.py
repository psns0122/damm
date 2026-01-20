from typing import Protocol
from app.domain.services.interface.agent_service_impl import AgentServiceImpl

class AgentService(Protocol):
    async def ask(self, session_id, question): pass
    def list_sources(self): pass
    def rebuild(self): pass

service:AgentService = AgentServiceImpl()