from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List

PRIORITY_ORDER: Dict[str, int] = {
    "POUCO_URGENTE": 1,
    "URGENTE": 2,
    "MUITO_URGENTE": 3,
    "EMERGENCIA": 4,
}

PRIORITY_LABELS: Dict[str, str] = {
    "EMERGENCIA": "Emergência (Vermelho — 0 min)",
    "MUITO_URGENTE": "Muito Urgente (Laranja — até 10 min)",
    "URGENTE": "Urgente (Amarelo — até 60 min)",
    "POUCO_URGENTE": "Pouco Urgente (Verde — até 120 min)",
}

VALID_PRIORITIES = tuple(PRIORITY_ORDER.keys())


@dataclass
class AgentResult:
    agent_id: str
    agent_name: str
    paradigm: str
    decision: str
    confidence: float
    explanation: str
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
