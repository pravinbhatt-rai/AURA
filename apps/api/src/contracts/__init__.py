"""
Aura Agent OS Contracts
------------------------
Abstract interfaces for future Agent OS components.
These are contracts only — implementations are Phase B/C.

Design philosophy: Define the contract now so future implementations
are drop-in compatible. Nothing is implemented here.
"""
from .memory_contract import MemoryContract
from .communication_contract import CommunicationContract, Message, Task
from .agent_runtime_contract import AgentRuntimeContract

__all__ = [
    "MemoryContract",
    "CommunicationContract", "Message", "Task",
    "AgentRuntimeContract",
]
