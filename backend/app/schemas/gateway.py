from pydantic import BaseModel
from typing import Literal

class Source(BaseModel):
    document_id: str
    filename: str
    page_number: int
    excerpt: str


class GatewayResponse(BaseModel):
    answer: str
    tier: Literal["TIER_0", "TIER_1", "TIER_2"]
    strategy: str
    model: str | None = None
    llm_calls: int = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    latency_ms: float
    estimated_cost: float | None = 0.0
    routing_reason: str
    sources: list[Source] = []
    requires_escalation: bool = False