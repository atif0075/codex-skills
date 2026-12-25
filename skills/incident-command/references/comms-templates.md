# Incident communication templates

Use UTC times. Replace every `<...>`. Keep sentences short; say what users experience,
not internal service names. Outward-facing posts need the incident commander's approval
of the exact text before publishing.

## Internal update (incident channel and announcements channel)

```text
[SEV<1|2|3>] <short name> - update <n> at <HH:MM> UTC
Impact: <who is affected and how; numbers if known, e.g. "~15% of checkout attempts in EU fail">
Since: <HH:MM> UTC
Current status: <investigating | mitigation in progress | monitoring | resolved>
What we are doing: <current mitigation or investigation, owner>
What we know: <confirmed facts only>
What we ruled out: <optional>
Decisions needed: <none | decision and from whom>
Next update: <HH:MM> UTC
IC: <name>  Ops: <name>  Comms: <name>
```

## Status page phases

Investigating (first post, within 15 minutes of confirmed customer impact):

```text
We are investigating reports of <symptom users see, e.g. "errors when completing
checkout"> affecting <scope, e.g. "some customers in Europe">. We will provide an
update by <HH:MM> UTC.
```

Identified:

```text
We have identified the cause of <symptom> and are working on a fix. <Workaround if
any.> <Unaffected parts, e.g. "Existing orders and the API are not affected.">
Next update by <HH:MM> UTC.
```

Monitoring:

```text
A fix has been applied and <metric users notice, e.g. "checkout success rates"> have
returned to normal. We are monitoring to make sure the issue does not return.
<Any action customers need to take, e.g. "Payments that failed between 13:52 and 14:31
UTC were not charged and can be retried.">
```

Resolved:

```text
This incident has been resolved. Between <start> and <end> UTC, <plain description of
impact and scope>. <Customer action if any.> We will share a summary of what happened
and what we are changing <timeframe, e.g. "within five business days">.
```

Do not: name individual employees, blame a vendor before they confirm, speculate about
causes, promise a time to resolution you cannot control, or include internal hostnames.

## Executive summary (stakeholder channel or email)

```text
Subject: [SEV<n>] <short name> - <status> as of <HH:MM> UTC

Customer impact: <one sentence, with scope and duration so far>
Business impact: <orders/revenue/contractual SLA exposure if known; "unknown yet" is fine>
Current state: <mitigated | ongoing | resolved>
Next steps: <one or two lines>
Next update: <HH:MM> UTC or on status change
Contact: <IC name>; please route questions through <stakeholder channel>, not the
incident channel.
```

## Customer account manager brief (SEV1 with named customers)

```text
Customers affected: <list or segment>
What they experienced: <symptom, start and end times>
What to tell them now: <approved wording, consistent with the status page>
What not to say yet: <unconfirmed cause, credits, timelines>
Where updates appear: <status page URL>
Owner for follow-up: <name>
```

## IC handover

```text
Handover from <outgoing IC> to <incoming IC> at <HH:MM> UTC
Impact now: <...>
Mitigations applied: <list, with times>
Current hypothesis and plan: <...>
Workstreams: <owner - task - expected report time>
Pending decisions: <...>
Comms: last update at <HH:MM>, next due <HH:MM>; status page phase <...>
Temporary changes to revert later: <flags, scaling, blocks>
Incoming IC confirms: "I am IC now."
```

## Stand-down message

```text
[SEV<n>] <short name> - RESOLVED at <HH:MM> UTC
Duration of impact: <start> to <end> UTC
Summary: <two sentences>
Temporary changes still in place: <list with owners and tickets, or none>
Postmortem: owner <name>, draft due <date>, review meeting <date>
Thanks to: <people and teams>
```
