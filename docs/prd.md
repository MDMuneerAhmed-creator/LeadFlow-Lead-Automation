# Mini PRD: LeadFlow

## Problem and users

A small technology services team receives enquiries through Instagram and its website. Manual copying and inconsistent qualification delay responses and can lose urgent work. Sales representatives need a prioritized queue with evidence; operations staff need visibility into failed deliveries and sensitive cases. Prospects need a prompt, relevant response and a way to stop contact.

## Scope

Capture simulated events from two channels, normalize contacts, extract six fields, maintain one CRM record per matched identity, and route by a transparent rubric. Hot leads receive a simulated Google Meet slot offer and can select an offered slot. Warm leads receive a constrained follow-up or up to two clarifying questions. Cold leads are parked. Complaints, requests for a human, suspicious instructions and low confidence go to a human. Opt-outs suppress future messages.

The first release uses SQLite, a local calendar and simulated delivery. Real channel authentication, calendar OAuth, delivery providers, a production scheduler and a staffed review interface are outside this release. The console demonstrates the flow with synthetic cases.

## Success measures

* Speed to lead: time from receipt to successful delivery; target under 60 seconds at the 95th percentile in a pilot.
* Hot capture: recall against reviewer labels; target at least 90% on a held out sample.
* Handover acceptance: share of handed over cases acknowledged within one business hour; target 90%.
* Duplicate delivery: target zero repeat messages for the same event.
* Opt-out violations: target zero.

The included evaluation measures local processing latency and synthetic routing, not real sales outcomes. Instrument timestamps and reviewer dispositions before a pilot.

## Risks and rollout

Model extraction may miss negation or invent facts. Require schema validation, evidence review and conservative routing. Shared email addresses can merge distinct people; use verified identity and a reconciliation queue before expanding beyond a pilot. Provider timeouts may occur after delivery; use provider idempotency keys. Restrict CRM access and set retention rules. Start with synthetic replay, then a human reviewed pilot, then enable automated delivery only after auditing opt-outs and errors.
