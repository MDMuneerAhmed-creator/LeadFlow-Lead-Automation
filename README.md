# LeadFlow

An auditable lead qualification workflow for a technology services team. Capture Instagram and website enquiries, extract structured facts, store them in SQLite, score readiness and route the next action. The included dashboard and calendar use synthetic data only.

## Quick start

Python 3.11+; no dependencies for the workflow or dashboard. From the repository root:

~~~sh
python3 -m leadflow.cli demo hot
python3 -m leadflow.cli demo warm
python3 -m leadflow.cli demo cold
python3 -m leadflow.cli demo adversarial
python3 -m leadflow.dashboard
~~~

Open http://127.0.0.1:8765 to explore the four cases. Each dashboard run uses a fresh in-memory database. The hot case offers a demo slot, accepts the lead's selection and creates a simulated Google Meet booking.

## Webhook simulator

~~~sh
python3 -m leadflow.cli serve --db leadflow.sqlite
~~~

In another terminal:

~~~sh
curl -X POST http://127.0.0.1:8080/webhook \
  -H 'Content-Type: application/json' \
  -d '{"source":"website","event_id":"web-001","data":{"email":"alex@example.test","message":"Build a CRM. Budget approved; urgent; I approve."}}'
~~~

For a Hot lead after the slot offer is sent, POST a JSON object with lead_id and slot to /booking. The simulator validates the offered slot and returns a simulated booking.

Instagram payloads use source instagram and data keys email, username and text. Email is optional if an Instagram username is present. Repeat the same event to see duplicate suppression. Use synthetic contacts only. The server binds to localhost and is a simulator, not a production endpoint.

## Architecture

~~~mermaid
flowchart LR
  I[Instagram] --> N[Normalize and deduplicate]
  W[Website] --> N
  N --> G[Safety and opt-out checks]
  G --> Q[Schema extraction]
  G --> H[Human queue]
  Q --> C[(SQLite CRM and audit)]
  C --> S[Code scoring]
  S --> R[Routing]
  R --> O[Transactional outbox]
  R --> H
  R --> P[Park]
  O --> B[Simulated delivery and booking]
  Q --> E[Error queue]
  O --> E
  E --> H
~~~

See [fault injection results](results/reliability.json), [full workflow](docs/workflow.md), [scoring rubric](docs/rubric.md), [prompt pack](prompts/README.md), [evaluation](results/evaluation.md), [failure analysis](docs/failure-analysis.md), [PRD](docs/prd.md) and [reflection](docs/reflection.md).

## Extraction and evaluation

The default backend is a deterministic offline surrogate. It makes the demo reproducible and costs no API fees. It does not measure an LLM's performance. The optional OpenAI adapter sends the message to the API with a strict JSON schema and up to three attempts. Set OPENAI_API_KEY in your environment and optionally LEADFLOW_MODEL (default gpt-4.1-mini). Use synthetic data when calling the API.

~~~sh
python3 -m leadflow.evaluate
python3 -m leadflow.reliability
python3 -m leadflow.evaluate --backend openai --out results-live
python3 -m leadflow.cli serve --backend openai
~~~

The harness runs both prompt versions on the same labelled stream of 31 cases. It writes JSON and Markdown results. Offline v1/v2 emulate the prompt distinction with rules; only the live backend measures the actual prompts. Live API usage is logged in decision events. Set LEADFLOW_INPUT_USD_PER_M and LEADFLOW_OUTPUT_USD_PER_M to the chosen model’s current rates to estimate cost per lead; provider billing may differ. The included report is offline.

## Decisions and assumptions

* Python keeps orchestration visible; SQLite provides transactions, uniqueness and an outbox without credentials. A real deployment should use a managed database and durable workers.
* Matching uses normalized email or Instagram handle. Cross-channel matches require a shared email; no fuzzy name matching. Identity conflicts require manual reconciliation. Shared addresses can cause false merges.
* A source plus event ID is the idempotency key. Identical normalized message text for the same lead is also suppressed across channels. A lead receives at most two automated messages, including clarifications.
* Confidence is a heuristic evidence completeness score. Sensitive or injection flagged messages bypass extraction and go to a human; opt-outs suppress contact. Regex checks are incomplete and are not a security boundary by themselves.
* Ask at most two questions when budget or timing is missing. After 48 hours, call expire_clarifications() from a scheduler to hand unanswered cases to a human and downgrade Hot to Warm. No automatic timer runs in the simulator.
* The local calendar has two fixed, synthetic slots. Booking accepts only an offered, unclaimed slot. No actual meeting or message is sent. A production adapter needs authenticated calendar access, confirmation delivery and provider idempotency.
* Status transitions are enforced in code. The outbox is written with the CRM transaction; delivery retries three times and queues failures for review. SQLite write errors retry three times; persistent storage failure is returned to the caller for replay because the database may be unavailable.
* Audit entries retain a message hash, an allowlisted excerpt and masked contact information, not raw messages. The CRM stores contact details and extracted company/location; restrict access and apply retention in production. Model output categories are logged; company/location are masked in the decision log.
* Fixed templates prevent invented prices or commitments. Human review is required for sensitive cases, exhausted delivery retries and low confidence. A staffed review interface and real delivery are future work.

## AI assistance

OpenAI Codex assisted with implementation, documentation and the synthetic evaluation. The design uses deterministic code for scoring and routing, and the included results were generated by the local harness. Review the code and limitations before the walkthrough.

## Demo

Run the dashboard above for the interactive walkthrough. The [screen recording](docs/demo.mp4) shows the four cases, without audio, with optional [walkthrough notes](docs/demo-transcript.md). The recording uses the offline backend and simulated delivery.

## Operational limits

This is a single process prototype. Do not expose the simulator to the public internet. Production requires webhook authentication, authorization, encryption and retention controls, verified identity reconciliation, concurrency tests, a durable outbox worker and a human review SLA. Regex extraction and a small synthetic dataset cannot establish real world accuracy.
