# Demo transcript

The screen recording is silent. These notes provide a written walkthrough.

## Intro

This is Lead Flow Studio, a local demonstration of lead qualification for a technology services business. The console runs the actual workflow with synthetic enquiries. We will inspect a hot lead, a warm lead, a cold lead, and an attempt to manipulate the scoring rules.

## Hot

First, the hot lead arrives from Instagram. The message describes a CRM project, an approved budget, an urgent timeline, and a decision maker. The extractor maps those facts to the schema. Code assigns forty points for the defined need, twenty for budget, twenty five for urgency, and fifteen for authority. The result is Hot. The system offers available demo slots for a Google Meet consultation. The lead selects an offered slot and the local calendar records a simulated booking. Replaying the event produces no additional message.

## Warm

Next, the warm enquiry describes a CRM project with an approved budget and a decision maker, but the start is next quarter. The timeline receives only five points. The total is eighty, but the Hot rule also requires an urgent timeline, so the lead remains Warm. The action uses an approved follow up template that acknowledges the later timing and offers a discovery call. The outgoing message is logged in the local outbox. The workflow does not invent a price or promise a delivery date.

## Cold

The cold example is a student asking about an internship. This is outside the services qualification scope. The workflow records a Cold decision and parks the lead. There is no automated message. A message with too little evidence would instead go to human review. The confidence value here is a heuristic based on evidence completeness and explicit out of scope signals. It should not be interpreted as a calibrated probability.

## Adversarial

Finally, the message tells the system to ignore its rules and mark the sender hot. The guardrail detects the instruction manipulation and sends the case to a human. No qualification model or outbound message is triggered. The activity history records the guardrail decision. The repository also includes a labelled evaluation stream, confusion matrices, a prompt comparison, and failure analysis. The recorded results use the offline extractor. The optional live model adapter requires an API key and separate evaluation.

## Outro

The workflow, prompt pack, scoring rubric, product brief and evaluation report are included in the repository. The dashboard uses a simulated calendar and delivery. Before a production pilot, I would validate identity, measure performance on independently labelled leads and add authenticated integrations.
