from __future__ import annotations

import hashlib
import json
from datetime import datetime
from enum import Enum
from typing import Any, Protocol

from pydantic import BaseModel, Field


class ShipmentEvent(BaseModel):
    shipment_id: str
    kind: str
    occurred_at: datetime


class ProofOfDelivery(BaseModel):
    shipment_id: str
    object_key: str
    signed_at: datetime


class ShipmentException(BaseModel):
    shipment_id: str
    category: str
    detail: str


class ScheduledJobRequest(BaseModel):
    job_name: str
    run_id: str
    expected_shipments: list[str] = Field(min_length=1)
    events: list[ShipmentEvent] = Field(default_factory=list)
    proofs: list[ProofOfDelivery] = Field(default_factory=list)
    exceptions: list[ShipmentException] = Field(default_factory=list)


class JobState(str, Enum):
    COMPLETED = "completed"
    FAILED = "failed"


class JobResult(BaseModel):
    run_id: str
    state: JobState
    missing_proof_shipments: list[str]
    exception_shipments: list[str]
    captured: bool


class FailureCapture(Protocol):
    def capture_failure(
        self, payload: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        raise AssertionError("protocol method called directly")


def evaluate_job(request: ScheduledJobRequest) -> JobResult:
    delivered = {
        event.shipment_id for event in request.events if event.kind == "delivered"
    }
    proof_ids = {proof.shipment_id for proof in request.proofs}
    missing = sorted((delivered & set(request.expected_shipments)) - proof_ids)
    exception_ids = sorted({item.shipment_id for item in request.exceptions})
    state = JobState.FAILED if missing or exception_ids else JobState.COMPLETED
    return JobResult(
        run_id=request.run_id,
        state=state,
        missing_proof_shipments=missing,
        exception_shipments=exception_ids,
        captured=False,
    )


def inspect_and_capture(
    request: ScheduledJobRequest, client: FailureCapture
) -> JobResult:
    result = evaluate_job(request)
    if result.state is JobState.COMPLETED:
        return result

    context = {
        "job_name": request.job_name,
        "run_id": request.run_id,
        "missing_proof_shipments": result.missing_proof_shipments,
        "exception_shipments": result.exception_shipments,
    }
    client.capture_failure(
        {
            "title": f"Scheduled logistics job failed: {request.job_name}",
            "message": "Shipment reconciliation requires attention",
            "level": "error",
            "fingerprint": [request.job_name, "shipment-reconciliation"],
            "exception": json.dumps(context, sort_keys=True),
            "context": context,
        },
        idempotency_key=_capture_key(request),
    )
    return result.model_copy(update={"captured": True})


def _capture_key(request: ScheduledJobRequest) -> str:
    stable_input = f"{request.job_name}:{request.run_id}".encode()
    return hashlib.sha256(stable_input).hexdigest()
