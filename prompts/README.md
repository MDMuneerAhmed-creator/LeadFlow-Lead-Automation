# Prompt pack

v1.txt is the baseline extraction instruction. v2.txt defines the categories and explicitly handles missing evidence and attempts to change scoring. Both are sent as system instructions; the lead message is serialized separately as untrusted user data. qualification.schema.json defines the strict response format. The adapter retries invalid or timed out outputs up to three attempts, then records an error and routes to a human.

Scoring, transitions and delivery templates are code, not prompts. Templates are in core.py: template() and the booking offer. No generated free text is sent to a lead. The offline backend is a deterministic surrogate, not an LLM; v2 adds a negation check. Use --backend openai to compare the actual prompt variants on the same fixtures.
