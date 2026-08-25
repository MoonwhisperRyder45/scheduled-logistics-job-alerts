from typing import Any

from logistics_monitor.job_visibility import (
    JobState,
    ScheduledJobRequest,
    inspect_and_capture,
)


class RecordingClient:
    def __init__(self) -> None:
        self.calls: list[tuple[dict[str, Any], str]] = []

    def capture_failure(
        self, payload: dict[str, Any], idempotency_key: str
    ) -> dict[str, Any]:
        self.calls.append((payload, idempotency_key))
        return {"event_id": "evt-test"}


def test_delivered_shipment_without_proof_is_captured() -> None:
    request = ScheduledJobRequest.model_validate(
        {
            "job_name": "nightly-pod-reconciliation",
            "run_id": "run-17",
            "expected_shipments": ["SHP-17"],
            "events": [
                {
                    "shipment_id": "SHP-17",
                    "kind": "delivered",
                    "occurred_at": "2026-08-19T01:00:00Z",
                }
            ],
            "proofs": [],
            "exceptions": [],
        }
    )
    client = RecordingClient()

    result = inspect_and_capture(request, client)

    assert result.state is JobState.FAILED
    assert result.missing_proof_shipments == ["SHP-17"]
    assert result.captured is True
    assert len(client.calls) == 1
    assert client.calls[0][0]["fingerprint"] == [
        "nightly-pod-reconciliation",
        "shipment-reconciliation",
    ]


def test_complete_delivery_does_not_capture() -> None:
    request = ScheduledJobRequest.model_validate(
        {
            "job_name": "nightly-pod-reconciliation",
            "run_id": "run-18",
            "expected_shipments": ["SHP-18"],
            "events": [
                {
                    "shipment_id": "SHP-18",
                    "kind": "delivered",
                    "occurred_at": "2026-08-19T01:00:00Z",
                }
            ],
            "proofs": [
                {
                    "shipment_id": "SHP-18",
                    "object_key": "pod/SHP-18.pdf",
                    "signed_at": "2026-08-19T01:02:00Z",
                }
            ],
            "exceptions": [],
        }
    )
    client = RecordingClient()

    result = inspect_and_capture(request, client)

    assert result.state is JobState.COMPLETED
    assert result.captured is False
    assert client.calls == []

