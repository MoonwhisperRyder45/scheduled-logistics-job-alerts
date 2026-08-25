from logistics_monitor.infrai_client import InfraiClient
from logistics_monitor.job_visibility import ScheduledJobRequest, inspect_and_capture


sample = ScheduledJobRequest.model_validate(
    {
        "job_name": "nightly-pod-reconciliation",
        "run_id": "run-2026-08-19",
        "expected_shipments": ["SHP-1042", "SHP-1043"],
        "events": [
            {
                "shipment_id": "SHP-1042",
                "kind": "delivered",
                "occurred_at": "2026-08-19T01:10:00Z",
            },
            {
                "shipment_id": "SHP-1043",
                "kind": "delivered",
                "occurred_at": "2026-08-19T01:12:00Z",
            },
        ],
        "proofs": [
            {
                "shipment_id": "SHP-1042",
                "object_key": "pod/SHP-1042.pdf",
                "signed_at": "2026-08-19T01:11:00Z",
            }
        ],
        "exceptions": [],
    }
)


if __name__ == "__main__":
    outcome = inspect_and_capture(sample, InfraiClient())
    print(outcome.model_dump_json(indent=2))

