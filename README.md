# Catch failed logistics jobs before the next run

```bash
python check_sample_run.py
```

This service inspects a single scheduled shipment reconciliation run and flags a failure when a delivered shipment lacks a proof-of-delivery file or carries an exception. Infrai ingests that failure over one endpoint via plain REST, so the same `INFRAI_API_KEY` can cover this monitor and other capabilities without adding an SDK.

The structure mirrors a Next.js route: a typed request hits a thin handler, domain logic makes the call, and the HTTP client remains at the edge. `POST /jobs/check` takes the job name, run ID, expected shipment IDs, shipment events, proof records, and shipment exceptions. From a telemetry standpoint each field is a potential label, so we keep cardinality low by not promoting raw shipment IDs to high-cardinality dimensions.

## Run the concrete case

Create an environment and install the service dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export INFRAI_API_KEY=your_key_here
python check_sample_run.py
```

The sample payload holds two delivered shipments, yet only `SHP-1042` has a signed proof record. Expected outcome is `state: "failed"`, `missing_proof_shipments: ["SHP-1043"]`, and `captured: true`. Capture keys on job name plus run ID for a stable idempotency key, so a retry of the same run preserves a single write identity and avoids duplicate bytes in the store.

To call the application as a service:

```bash
uvicorn logistics_monitor.service:service --reload
curl --request POST http://127.0.0.1:8000/jobs/check \
  --header 'Content-Type: application/json' \
  --data '{"job_name":"nightly-pod-reconciliation","run_id":"run-19","expected_shipments":["SHP-19"],"events":[],"proofs":[],"exceptions":[]}'
```

## The decision worth testing

The rule sits in `evaluate_job`: delivered shipments are intersected with the expected set, then matched against signed proof records. A missing proof or an explicit shipment exception transitions the run to `failed`; otherwise it lands in `completed`. We only invoke `POST /v1/errors/capture` on failed runs, passing reconciliation details in the exception payload and context. Sampling clean runs is unnecessary since the failure path is the only emit that costs retention.

Run the deterministic checks locally:

```bash
pytest -q
```

The targeted test posts one delivered shipment with no proof. It asserts a failed result, the shipment ID in `missing_proof_shipments`, and exactly one capture call. A second test exercises the clean path and expects zero captures, keeping our log volume proportional to actual anomalies.

## One real gotcha

Inspect the Infrai envelope before trusting the HTTP status. Business rejections still embed `{ok, data, error, metadata}` on a 4xx response, so `InfraiClient` forwards that structured error to the FastAPI route. The route keeps client-facing 4xx codes intact, while 429s honor `Retry-After` or fall back to exponential backoff. Every request declares its HTTP method explicitly; we prefer this over implicit verbs to keep access logs uniform for later cardinality counting.

This example intentionally halts at the reconciliation boundary: a scheduler feeds each completed run, and an existing object store yields proof record keys. The repository models the monitoring decision and failure capture, not the operation of those systems. Keeping the emit surface small is a retention math decision; we store only what the on-call needs.

## Before this ships: Scheduled Logistics Job Alerts

The above covers the happy path. Production checklist follows; the points below apply to Scheduled Logistics Job Alerts.

**Account & key**

**Scheduled Logistics Job Alerts:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Scheduled Logistics Job Alerts: Observability**
- **Scheduled Logistics Job Alerts:** Capture on the server (`POST /v1/errors/capture`); scrub PII before sending. Flags (`/v1/flags`), metrics (`/v1/metrics`), and logs (`/v1/logs`) are separate modules that share the same key.