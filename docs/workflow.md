# Workflow

~~~mermaid
flowchart TD
  IG[Instagram simulator] --> N[Normalize + identify]
  WEB[Website simulator] --> N
  N --> D{Event or message repeat?}
  D -->|Yes| END[Return duplicate]
  D -->|No| G{Opt-out / sensitive / injection?}
  G -->|Opt-out| O[Suppress and cancel pending messages]
  G -->|Sensitive or injection| H[Human owner]
  G -->|No| Q[Qualify: schema extraction, up to 3 attempts]
  Q -->|Failure| E[Error queue + human]
  Q --> C[(SQLite CRM + activity)]
  C --> S[Deterministic score and confidence]
  S --> R{Route}
  R -->|Low confidence| H
  R -->|Hot| B[Offer demo calendar slots]
  R -->|Warm| W[Clarify or follow up]
  R -->|Cold| P[Park]
  B --> X[Transactional outbox]
  W --> X
  X -->|Delivery success| F[Follow-up Sent]
  X -->|Retries exhausted| E
  F -->|Slot reply| M[Validate slot and simulate Meet booking]
  F -->|Clarification timeout| H
