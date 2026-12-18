# LeadFlow

[Try the public demo](https://mdmuneerahmed-creator.github.io/LeadFlow-Lead-Automation/) · [Watch the silent demo video](https://github.com/MDMuneerAhmed-creator/LeadFlow-Lead-Automation/blob/main/docs/demo.mp4)

I built LeadFlow for a technology services team that receives enquiries through Instagram and its website. It captures each enquiry, extracts qualification details, saves the lead in SQLite, scores its readiness and routes the next action.

I used synthetic leads and simulated messages and meetings for this assignment. The public demo lets you explore four recorded runs. You can run the Python workflow locally to execute them against SQLite.

## Run locally

I used Python 3.11 or newer. The workflow and dashboard use the standard library.

~~~sh
python3 -m leadflow.cli demo hot
python3 -m leadflow.cli demo warm
python3 -m leadflow.cli demo cold
python3 -m leadflow.cli demo adversarial
python3 -m leadflow.dashboard
~~~

Open http://127.0.0.1:8765 for the dashboard. Each run starts with a fresh in-memory database. In the Hot example, the lead selects an offered slot and the workflow records a simulated Google Meet booking.

## Try the webhook

Start the local simulator.

~~~sh
python3 -m leadflow.cli serve --db leadflow.sqlite
~~~

Send a synthetic website enquiry from another terminal.

~~~sh
curl -X POST http://127.0.0.1:8080/webhook \
  -H 'Content-Type: application/json' \
  -d '{"source":"website","event_id":"web-001","data":{"email":"alex@example.test","message":"Build a CRM. Budget approved; urgent; I approve."}}'
~~~

For Instagram, use source instagram and the data keys email, username and text. An Instagram username can serve as the contact channel when email is missing. Repeating the event demonstrates duplicate suppression.

After the Hot lead receives a slot offer, POST lead_id and slot to /booking. The simulator checks the offered slot and returns a simulated booking.

## How I designed the workflow

I kept extraction separate from scoring. The extractor returns structured fields and Python applies the scoring rules, status transitions and routing decisions. This makes the decision easier to review and limits the influence of instructions inside a lead message.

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

I chose SQLite because it supports transactions and unique keys and is easy to run during a walkthrough. The outbox and CRM changes commit together. Delivery retries up to three times and sends failures to the review queue.

I match leads by normalized email or Instagram handle. Cross-channel matching requires a shared email. A source and event ID identify a webhook replay, and identical messages from the same lead are also suppressed. Shared addresses can merge different people, so I would add verified identity and reconciliation before a production rollout.

I use fixed message templates and limit automation to two messages per lead. Missing budget or timing can trigger up to two questions. After 48 hours, a scheduler can call expire_clarifications() to hand unanswered cases to a human and downgrade Hot to Warm. The simulator has no automatic timer.

Sensitive messages, suspected instruction manipulation and low confidence go to a human. Opt-outs suppress contact and cancel pending messages. The confidence value is a heuristic based on evidence completeness. Keyword checks can miss unfamiliar wording.

The audit log contains a message hash, an allowlisted excerpt, masked contact information, the decision and model or extractor version. The CRM stores contact details and extracted company and location. A production deployment would need access controls and retention rules.

## Extraction and evaluation

I made the offline extractor the default so the demo runs without credentials. It uses deterministic rules. The optional OpenAI adapter requests structured output with a strict JSON schema and retries up to three times.

Set OPENAI_API_KEY in the environment to use the live adapter. LEADFLOW_MODEL can override the default model, gpt-4.1-mini. I recommend using synthetic data for these runs.

~~~sh
python3 -m leadflow.evaluate
python3 -m leadflow.reliability
python3 -m leadflow.evaluate --backend openai --out results-live
python3 -m leadflow.cli serve --backend openai
~~~

I compared two variants on the same 31 labelled cases. The included report uses the offline rules, which emulate the prompt differences. A live run is needed to measure the prompts themselves. The harness reports accuracy, per-class precision and recall, routing, duplicates, latency and cost. Offline API cost is zero.

For a live cost estimate, set LEADFLOW_INPUT_USD_PER_M and LEADFLOW_OUTPUT_USD_PER_M to the model's current rates. The adapter records token usage in decision events.

I chose v2 because its negation handling corrected the “not urgent” example in the offline run. Both variants achieved 100% Hot recall on the scored synthetic cases. These examples are small and were developed alongside the rules, so I would validate recall on independently labelled data before using the workflow with real leads.

## Project documents

- [Full workflow](docs/workflow.md)
- [Scoring rubric](docs/rubric.md)
- [Prompt pack](prompts/README.md)
- [Evaluation report](results/evaluation.md) and [fault injection results](results/reliability.json)
- [Failure analysis](docs/failure-analysis.md)
- [Mini PRD](docs/prd.md)
- [Reflection](docs/reflection.md)
- [Silent walkthrough](docs/demo.mp4) and [written notes](docs/demo-transcript.md)

## AI assistance

I used OpenAI Codex to assist with implementation, documentation and synthetic evaluation. The included results come from the local harness. Scoring and routing use code so I can inspect the rules behind each decision.

## Deployment scope

GitHub Pages serves the interactive case replay. The full Python workflow runs locally. Before exposing the simulator publicly, I would add authenticated webhooks, a durable delivery worker, verified identity handling and a staffed review queue. Real calendar and messaging integrations would also need provider credentials and idempotency support.
