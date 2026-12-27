# LivingDOM · Distributed system design

[Requirements](requirements.md) · [Sandbox validator](validator.md) · [Capacity and failure tests](capacity.md)

**Draft 0.6 · Design target of one million daily active visitors.** These are proposed interfaces and sizing assumptions. No production benchmark has been run.

**Backend-driven generation.** The server builds the creative brief, calls Gemini, validates the result and caches the approved HTML for the day. The browser renders the artwork and handles interactions locally. Only the server decides when to generate a new edition.

[Architecture overview](architecture.png) · [Future experiments](future-plans.md)

## What triggers generation?

```mermaid
flowchart TD
    A[TypeScript runtime] --> B[Regional Python resolver]
    B --> C{Approved edition exists?}
    C -->|Hit| D[Authorize exact version]
    D --> E{CDN has bytes?}
    E -->|Hit| F[Isolated art frame]
    E -->|Miss| G[Fetch immutable file from object storage]
    G --> F
    C -->|Miss| H[Resolve fallback and create or join job]
    H --> I[Show shared, older or bundled art]
    H --> J[Background generation]
    J -->|Published| D
```

**A visit starts a job only for a missing edition.** The scheduler can also prepare shared art, and an operator can explicitly replace a version. If a regional cache disappears, the resolver reads the durable index. If storage is temporarily unreachable, serve a fallback and investigate before regenerating.

## Generation pipeline

```mermaid
flowchart TD
    A[Personal request] --> J[Job builder]
    B[Daily scheduler] -->|Shared only| J
    C[Site art direction and assets] --> J
    D[Permitted context] --> J
    E[Latest note under 100 tokens] --> J
    J --> T[Commit job and pending event together]
    T --> Q[(NATS JetStream)]
    Q --> W[Generator pool]
    W -->|Quota admitted| M[Gemini]
    M --> S[Private staging store]
    S --> V[Validation queue]
    V --> P[Ready sandbox pool]
    P -->|Pass| O[Store approved HTML]
    P -->|Rejected| R{Retry available?}
    R -->|Once after cooldown| T
    R -->|Exhausted| K[Keep fallback and previous note]
    O --> F[Commit edition pointer and note when active]
    F --> L[Refresh cache]
```

The scheduler builds tomorrow’s shared edition ahead of midnight. Personal editions are created on demand.

One eligible retry generates **fresh HTML** after five minutes. Both attempts count toward the daily budget. Terminal jobs block automatic resubmission for that edition. [Validator infrastructure failures](validator.md) have a separate retry policy.

## Cache and identity

| Layer | Key | Value | Lifetime |
|---|---|---|---|
| Regional Valkey cluster | Edition key | Version, digest, size, expiry | Up to 24 hours |
| CDN edge and regional shield | Site, visibility, immutable version and digest | HTML with inline CSS, JS and assets | Up to 24 hours |
| S3-compatible storage | Site and opaque version ID | Approved bytes | Two published versions plus any pending next-day edition |
| FoundationDB | Edition key | Authoritative pointer and publication state | Survives cache loss |

```text
site / component / revision / UTC-day / shared
site / component / revision / UTC-day / personal / opaque-profile-id
```

Use a server-issued random profile ID after opt-in. A first-party session cookie resolves to it. IP addresses can change or represent an entire household. Never put the profile ID in a public URL, grant log or model prompt.

<details>
<summary>Expiration, replication and invalidation</summary>

- Both editions use a 24-hour UTC window. A file published at 18:00 has six hours of current-day eligibility. Cache fills inherit the absolute deadline. Refreshes never extend it. A rolling 24-hour period would be a different product rule.
- Prepare shared work at 23:45 UTC with a next-day activation time. Stage the future pointer and note together. At rollover, an idempotent activation transaction rechecks the date, revision and policy before making them current. A missed activation is repaired on the first lookup. Reconcile missing shared jobs at startup and rollover. Never prebuild every private edition.
- On a personal miss, serve shared today, then an eligible prior personal or shared edition, then local art. A retained older version requires an explicit fallback authorization. Expiry never silently makes it today's edition.
- Hash-partition Valkey across nodes with replicas in separate zones. Keep popular shared pointers locally for seconds and collapse simultaneous origin reads per key. Each CDN location fills independently through a regional shield. No full global replication of every visitor’s artwork.
- Publication emits a monotonically increasing version event. Regional caches accept only newer revisions of a pointer. Delayed events cannot restore a revoked version because authorization checks authoritative state. Evict on reset and policy changes, purge the CDN and delete unreferenced objects. Enforce a maximum inactive profile lifetime of 30 days.
- Inline assets make each file independently portable. Future shared asset bundles need a validated manifest of immutable digests and the same access controls. Never follow arbitrary model-supplied URLs.

</details>

## Two regions request the same work

```mermaid
sequenceDiagram
    participant A as Region A
    participant B as Region B
    participant F as FoundationDB
    participant Q as JetStream
    participant W as Workers
    A->>F: Create if absent for edition K
    B->>F: Create if absent for edition K
    F-->>A: Job J and event committed
    F-->>B: Join J after conflict retry
    F->>Q: Relay publishes pending event
    Q->>W: Job J, attempt 1
    W->>F: Claim lease and increasing fence
    W->>W: Generate, validate and stage
    W->>F: Commit only if fence and consent still match
    F-->>A: Version ready
    F-->>B: Same version ready
```

<details>
<summary>Job schema and worker contracts</summary>

The queue carries a complete creative snapshot. Only the input object and trusted instructions go to Gemini. Both consumers and stored job payloads require access controls. Encrypt private snapshots and expire them after terminal processing.

```json
{
  "schema": 1, "id": "j8", "attempt": 1,
  "target": {
    "site": "gallery", "component": "tide", "revision": "r4",
    "day": "2026-06-02", "scope": "personal", "profile": "p7"
  },
  "guard": {"epoch": 2, "policy": "p3", "expectedVersion": null},
  "modelConfig": "art-v1",
  "input": {
    "prompt": "Invent an interactive artwork. Choose its subject and medium.",
    "day": "2026-06-02", "seed": "e781",
    "context": {"color": "indigo"},
    "memory": "A silver ocean knots into threads at a touch."
  }
}
```

1. **Configure.** Version the site’s creative instructions, asset digests and renewal policy together. The browser requests an internal artwork ID. It cannot supply prompts or cache keys.
2. **Snapshot.** Read current revision, scope, consent epoch and latest published note consistently. Shared work uses public context and shared memory only. Use a fixed capability baseline for shared editions. Keep profile identity and consent data outside the model input. Recheck consent and revision immediately before dispatch. Validate the note against the selected model’s tokenizer before dispatch. Omit invalid notes. Never forward previous source.
3. **Enqueue.** A serializable FoundationDB transaction reads the deterministic edition key and creates one active job plus an outbox event if absent. An outbox relay publishes to replicated JetStream and records the acknowledgement. Replay is safe because consumers claim by job, stage and attempt.
4. **Dispatch.** Separate shared and personal subjects reserve capacity for shared work. A global limiter allocates bounded request, token and spend allowances to worker groups. Charge every provider dispatch, including uncertain outcomes. Pause on throttling and respect provider cooldown. One API key does not establish concurrency.
5. **Generate.** Decode a complete HTML document and optional plain-text note. Cap HTML at 2 MiB and model time at 60 seconds. Record usage. Stage bytes privately, then commit their digest and a validation event together. Validators receive a job reference and exact digest. Model credentials stay with generators.
6. **Finish the pipeline.** The worker verifies the validator receipt, saves approved bytes under an immutable object key and checks the digest. In a short transaction compare the stage fence, lease, active definition, consent, policy, target day and prior version. For the current day, switch the edition pointer, note, status and change event together. For tomorrow’s shared work, stage only. Reject expired targets. A successful work with no valid note clears its memory. Sweep abandoned files after a grace period.

</details>

<details>
<summary>Delivery, access control and regional outages</summary>

Run stateless resolvers in multiple regions. Assign each profile to one authoritative, multi-zone FoundationDB cluster. Keep shared editions under a designated authority. Fail over writers only after fencing the old owner. During a partition, refuse unverifiable private access and use safe shared or local art. Never allow two independent regions to decide ownership.

- **POST /v1/profile** records opt-in and an optional color. Set a random Secure, HttpOnly, SameSite cookie. Confirm it on a subsequent request before creating private work.
- **POST /v1/components/{id}/resolve** returns 200 with a grant or 202 with a job handle and optional fallback grant. Require same-origin requests and CSRF protection. Unknown IDs return 404. For exhausted budgets or terminal failures, return the available fallback and a terminal status without creating another job.
- **GET /v1/jobs/{id}** checks scope and returns pending, ready or terminal. Use jittered backoff, stop on removal, and prefer one server-sent event stream per active page at scale. Polling never creates jobs.
- **POST /render** on the isolated art host consumes a 30-second one-use grant in the authoritative store. Verify parent origin, scope, epoch, version and policy before every private edge lookup, including hits. Keep raw grants out of logs and URLs. No direct origin access.
- The edge gateway performs a separate internal cache lookup by authorized immutable key. Return private browser responses with `Cache-Control: private, no-store`. Never cache the grant or outer POST response. If the CDN cannot authorize before lookup, bypass private edge caching.
- The parent submits the grant in a form POST targeting the hidden sandboxed frame. A same-origin **POST /v1/receipts/check** verifies the delivery result against the requesting session or anonymous request token. A receipt confirms delivery only. On timeout keep the fallback. **POST /v1/versions/{id}/grant** rechecks eligibility for replay without generating. A stopped frame stays stopped. Honor reduced motion and preserve keyboard access.
- **DELETE /v1/profile** clears the session cookie, increments the revocation epoch, invalidates grants, cancels pending jobs and starts durable deletion. Remove queued private payloads and staged files as well as published versions and notes. Unload active frames in cooperating tabs. Already delivered bytes cannot be recalled. Reject late completions. **POST /admin/components/{id}/replace** requires operator authorization and a unique request ID.

</details>

[Capacity model and race tests](capacity.md) · [Earlier single-host design](https://github.com/withziang/LivingDOM/blob/2c826a41defd0c95936add70a8fb0094cd5dc4d4/docs/system-design.md)
