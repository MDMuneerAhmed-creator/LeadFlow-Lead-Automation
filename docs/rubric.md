# Scoring rubric

The score measures readiness for a technology services consultation. The extractor supplies evidence categories; code assigns points. No user message can directly set the score.

| Signal | Points |
|---|---:|
| Specific service project / general interest / no service need | 40 / 15 / 0 |
| Explicit allocated budget / unknown | 20 / 0 |
| Start within 30 days / later / unknown | 25 / 5 / 0 |
| Decision maker / influencer / unknown | 15 / 5 / 0 |

Hot requires 75 points, a defined need and an urgent timeline. Warm requires 15 points and does not meet Hot criteria. Cold is below 15. A large budget alone cannot create a Hot lead. The need and timeline gates protect the sales team's time while retaining urgent opportunities even if budget needs clarification.

Confidence is a heuristic, not a calibrated probability: defined need starts at 0.70, general at 0.52 and none at 0.40; each known budget, timeline and authority adds 0.08, capped at 0.95. Explicit out of scope keywords set 0.80. Below 0.65 goes to a human. Sensitive, opt-out and instruction manipulation cases bypass scoring. A failed extraction receives conservative fallback fields and human review.

Ask at most two questions in one message when critical information is missing. After 48 hours without an answer, the scheduler hands the case to a human and downgrades Hot to Warm. An answered enquiry merges known facts with previous facts. A production system should explicitly support corrections and verify authority and budget with the lead.
