"""
Agent Communication Contract — Part 9
---------------------------------------
Abstract interfaces for agent-to-agent communication.
NOT a swarm intelligence system. Only the message/task contracts.

Future: When agent orchestration is built, all communication uses these schemas.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Message:
    """Schema for agent-to-agent messages."""
    message_type: str        # "task", "response", "broadcast", "event"
    payload: dict
    from_agent_id: str | None = None
    to_agent_id: str | None = None
    correlation_id: str | None = None  # links request to response
    project_id: str | None = None
    extra: dict = field(default_factory=dict)


@dataclass
class Task:
    """Schema for agent work items."""
    task_type: str
    payload: dict
    priority: int = 5       # 1-10
    timeout_seconds: int = 300
    installation_id: str | None = None
    project_id: str | None = None


class CommunicationContract(ABC):
    """
    Contract for agent communication operations.

    Future usage:
        comm = AgentBusImpl(project_id)
        await comm.send_message(Message(type="task", payload={...}, to_agent_id="xyz"))
        await comm.submit_task(Task(task_type="research", payload={"query": "..."}))
        await comm.broadcast(Message(type="event", payload={"event": "repo_updated"}))
    """

    @abstractmethod
    async def send_message(self, message: Message) -> str:
        """Send a message to a specific agent. Returns message_id."""
        ...

    @abstractmethod
    async def broadcast(self, message: Message) -> int:
        """Broadcast to all agents in scope. Returns delivery count."""
        ...

    @abstractmethod
    async def submit_task(self, task: Task) -> str:
        """Submit a task to an agent's work queue. Returns task_id."""
        ...

    @abstractmethod
    async def call_agent(
        self,
        agent_id: str,
        task_type: str,
        payload: dict,
        timeout_seconds: int = 30,
    ) -> Any:
        """
        Synchronous call to an agent — submit task and await result.
        Returns task result.
        """
        ...
