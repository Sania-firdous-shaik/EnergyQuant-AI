import math
from typing import Literal

from pydantic import BaseModel, ConfigDict


class Claim(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    evidence_id: str
    value: float
    unit: str
    timestamp: str


def validate(claims, evidence):
    failures = []
    for claim in claims:
        source = evidence.get(claim.evidence_id)
        if (not source or claim.unit != source["unit"] or claim.timestamp != source["timestamp"]
                or not math.isclose(claim.value, source["value"], rel_tol=1e-9, abs_tol=1e-9)):
            failures.append(claim.evidence_id)
    return failures


class RequestPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Literal["exploration", "forecast", "strategy"]
