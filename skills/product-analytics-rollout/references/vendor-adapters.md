# Vendor transports

Each transport implements the generated `Transport` interface:
`send(event: string, properties: Record<string, unknown>): void | Promise<void>`.
Keep vendor imports inside transport files so swapping vendors touches nothing else.
Check the SDK version in the project and its docs before copying; the calls below are
the long-standing public APIs of each SDK.

## Browser

### Segment (analytics-next)

```ts
import { AnalyticsBrowser } from '@segment/analytics-next';
import type { Transport } from '../events.gen';
export const segment = AnalyticsBrowser.load({ writeKey: import.meta.env.VITE_SEGMENT_WRITE_KEY });
export const segmentTransport = (): Transport => ({
  send: (event, properties) => { segment.track(event, properties); },
});
```

Identity: `segment.identify(userId, traits)`, `segment.group(workspaceId, traits)`.
If the workspace's Segment convention is Title Case ("Project Created"), map names in
this transport rather than renaming the plan, and document the mapping.

### PostHog (posthog-js)

```ts
import posthog from 'posthog-js';
import type { Transport } from '../events.gen';
export const posthogTransport = (): Transport => ({
  send: (event, properties) => { posthog.capture(event, properties); },
});
```

Identity: `posthog.identify(userId)`, groups via `posthog.group('workspace', workspaceId)`.
Autocapture events start with `$`; run `validate --ignore-prefix '$'`.

### Amplitude (@amplitude/analytics-browser)

```ts
import * as amplitude from '@amplitude/analytics-browser';
import type { Transport } from '../events.gen';
export const amplitudeTransport = (): Transport => ({
  send: (event, properties) => { amplitude.track(event, properties); },
});
```

Identity: `amplitude.setUserId(userId)`; groups with `amplitude.setGroup('workspace', id)`.

### Mixpanel (mixpanel-browser)

```ts
import mixpanel from 'mixpanel-browser';
import type { Transport } from '../events.gen';
export const mixpanelTransport = (): Transport => ({
  send: (event, properties) => { mixpanel.track(event, properties); },
});
```

Identity: `mixpanel.identify(userId)`; group analytics via `mixpanel.set_group`.

### GA4 (gtag.js)

```ts
import type { Transport } from '../events.gen';
declare const gtag: (...args: unknown[]) => void;
export const ga4Transport = (): Transport => ({
  send: (event, properties) => {
    // GA4 limits: event and parameter names up to 40 characters, parameter values up
    // to 100 characters, up to 25 parameters per event; check current limits.
    gtag('event', event, properties);
  },
});
```

GA4 has reserved event names and prefixes (e.g. `ga_`, `google_`, `firebase_`) and
recommended events (`sign_up`, `purchase`, `begin_checkout`) that unlock reports. If the
plan's names differ from GA4 recommended names for the same thing, map them in this
transport. Custom parameters need custom dimensions registered to appear in reports.

## Server

### Segment (Node)

```ts
import { Analytics } from '@segment/analytics-node';
const client = new Analytics({ writeKey: process.env.SEGMENT_WRITE_KEY! });
export const segmentServer = (userId: string): Transport => ({
  send: (event, properties) => { client.track({ userId, event, properties }); },
});
```

### PostHog (posthog-node)

```ts
import { PostHog } from 'posthog-node';
const client = new PostHog(process.env.POSTHOG_KEY!, { host: process.env.POSTHOG_HOST });
export const posthogServer = (distinctId: string): Transport => ({
  send: (event, properties) => { client.capture({ distinctId, event, properties }); },
});
// call await client.shutdown() on process exit so queued events flush
```

Server transports are per-request (they need the user id). Create a tracker per request
or pass the id in context. Flush on shutdown in serverless functions.

### Python services

Generate constants from the plan or validate at runtime against it:

```python
import json
PLAN = json.load(open("analytics/tracking-plan.json"))

def track(client, user_id: str, event: str, **props):
    spec = PLAN["events"].get(event)
    if spec is None:
        raise ValueError(f"event {event} not in tracking plan")
    missing = [p for p, s in (spec.get("properties") or {}).items() if s.get("required") and p not in props]
    if missing:
        raise ValueError(f"{event} missing {missing}")
    client.capture(distinct_id=user_id, event=event, properties=props)   # posthog-python style
```

Raise in tests and staging; log-and-continue in production.

## Consent-aware wrapper

```ts
import type { Transport } from '../events.gen';
export const consentGate = (inner: Transport, hasConsent: () => boolean): Transport => ({
  send: (event, properties) => { if (hasConsent()) return inner.send(event, properties); },
});
```

Whether to queue events until consent is known or drop them is the privacy owner's call.

## QA capture transport (staging only)

`memoryTransport()` from the generated file pushes to `globalThis.__trackLog`. For server
staging, a file transport:

```ts
import fs from 'node:fs';
export const fileTransport = (path = 'qa-capture.jsonl'): Transport => ({
  send: (event, properties) => {
    fs.appendFileSync(path, JSON.stringify({ event, properties, timestamp: new Date().toISOString() }) + '\n');
  },
});
```

Never enable QA transports in production builds; gate on the build mode.
