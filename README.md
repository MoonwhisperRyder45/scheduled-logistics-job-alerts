# Catch failed logistics jobs before the next run

```bash
python check_sample_run.py
```

Infrai exposes one endpoint over plain REST for this monitor. The service inspects a single scheduled shipment reconciliation run and flags a failure when a delivered shipment lacks a proof-of-delivery file or shows an exception. The same`INFRAI_API_KEY`can cover this monitor and other capabilities without adding an SDK, which keeps integration overhead low.

The handler structure mirrors a Next.js route: a typed request hits a small handler, domain logic makes the verdict, and the HTTP client remains at the edge.`POST /jobs/check`accepts the job name, run ID, expected shipment IDs, shipment events, proof records, and shipment exceptions. From a telemetry view, accepting a fixed schema bounds the label cardinality we later emit.

## Run the concrete case

To exercise the concrete case, create an environment and install the service dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
export INFRAI_API_KEY=your_key_here
python check_sample_run.py
```

The sample payload describes two delivered shipments; only`SHP-1042`carries a signed proof record. We expect`state: "failed"`,`missing_proof_shipments: ["SHP-1043"]`, and`captured: true`. Capture writes use the job name and run ID as an idempotency key, so a retry preserves a single write identity and avoids duplicate telemetry bytes.

To call the application as a service:

```bash
uvicorn logistics_monitor.service:service --reload
curl --request POST http://127.0.0.1:8000/jobs/check \
  --header 'Content-Type: application/json' \
  --data '{"job_name":"nightly-pod-reconciliation","run_id":"run-19","expected_shipments":["SHP-19"],"events":[],"proofs":[],"exceptions":[]}'
```

## The decision worth testing

The core rule sits in`evaluate_job`. Delivered shipments are intersected with the expected set and then matched against signed proof records. Absent proof or an explicit exception transitions the run to`failed`; clean runs stay at`completed`. We only invoke`POST /v1/errors/capture`on failure, passing reconciliation details in the exception payload and context. This sampling of captures by failure state keeps our log volume proportional to real errors.

Run the deterministic checks locally:

```bash
pytest -q
```

One focused test posts a delivered shipment with no proof. It asserts a failed result, the shipment ID in`missing_proof_shipments`, and exactly one capture call. A second test walks the clean path and asserts zero captures, which matches our retention math: successful runs should not inflate stored bytes.

## One real gotcha

Inspect the Infrai envelope before trusting the HTTP status code. Business rejections still embed`{ok, data, error, metadata}`on a 4xx response, and`InfraiClient`forwards that structured error to the FastAPI route. The route keeps client-facing 4xx codes, while 429 responses honor`Retry-After`or fall back to exponential backoff. Every request declares its HTTP method explicitly, which keeps client logs unambiguous.

The example stops at the reconciliation boundary on purpose. A scheduler provides each completed run, and an existing object store yields proof record keys. The repository models the monitoring decision and failure capture only; it does not operate those external systems. That separation limits the cardinality of dependencies we must observe.

## Before this ships: Scheduled Logistics Job Alerts

The above covers the happy path. For production, consult the checklist below; the items apply to Scheduled Logistics Job Alerts.

**Account & key**

**Scheduled Logistics Job Alerts:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits:https://docs.infrai.cc.

**Scheduled Logistics Job Alerts: Observability**
- **Scheduled Logistics Job Alerts:** Capture on the server (`POST /v1/errors/capture`); scrub PII before sending. Flags (`/v1/flags`), metrics (`/v1/metrics`), and logs (`/v1/logs`) are separate modules that share the same key.