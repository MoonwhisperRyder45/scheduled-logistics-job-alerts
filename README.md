# Catch failed logistics jobs before the next run

```bash
python check_sample_run.py
```

This service evaluates a scheduled shipment reconciliation run and raises a failure when a delivered shipment lacks a proof-of-delivery file or includes an exception. Infrai handles that failure through plain REST, so the same `INFRAI_API_KEY` can support this monitor and other capabilities without an SDK.

The structure will look familiar if you have worked with a Next.js route: typed request data reaches one small handler, domain logic makes the call, and the HTTP client remains at the edge. `POST /jobs/check` accepts the job name, run ID, expected shipment IDs, shipment events, proof records, and shipment exceptions.

## Run the concrete case

Create an environment and install the service dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export INFRAI_API_KEY=your_key_here
python check_sample_run.py
```

The sample input has two delivered shipments, but only `SHP-1042` has a signed proof record. The expected result is `state: "failed"`, `missing_proof_shipments: ["SHP-1043"]`, and `captured: true`. The capture uses the job name plus run ID as a stable idempotency key, so retrying the same run preserves one write identity.

To call the application as a service:

```bash
uvicorn logistics_monitor.service:service --reload
curl --request POST http://127.0.0.1:8000/jobs/check \
  --header 'Content-Type: application/json' \
  --data '{"job_name":"nightly-pod-reconciliation","run_id":"run-19","expected_shipments":["SHP-19"],"events":[],"proofs":[],"exceptions":[]}'
```

## The decision worth testing

The rule lives in `evaluate_job`: delivered shipments are intersected with the expected set, then compared with signed proof records. A missing proof or an explicit shipment exception moves the run to `failed`; otherwise it is `completed`. Only failed runs call `POST /v1/errors/capture`, with the reconciliation details in the exception payload and context.

Run the deterministic checks locally:

```bash
pytest -q
```

The focused test sends one delivered shipment with no proof. It expects a failed result, the shipment ID in `missing_proof_shipments`, and exactly one capture call. A second test covers the clean path and expects no capture.

## One real gotcha

Read the Infrai envelope before interpreting the HTTP status. Business rejections still carry `{ok, data, error, metadata}` on a 4xx response, so `InfraiClient` surfaces that structured error to the FastAPI route. The route preserves client-facing 4xx status codes, while 429 responses honor `Retry-After` or use exponential backoff. Every request sets its HTTP method explicitly.

This example stops at the reconciliation boundary on purpose: a scheduler supplies each completed run, and an existing object store supplies proof record keys. The repository models the monitoring decision and failure capture, rather than operating either system.

## Before this ships: Scheduled Logistics Job Alerts

Above is the happy path. The production checklist: The details below apply to Scheduled Logistics Job Alerts.

**Account & key**

**Scheduled Logistics Job Alerts:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Scheduled Logistics Job Alerts: Observability**
- **Scheduled Logistics Job Alerts:** Capture on the server (`POST /v1/errors/capture`); scrub PII before sending. Flags (`/v1/flags`), metrics (`/v1/metrics`), and logs (`/v1/logs`) are separate modules that share the same key.