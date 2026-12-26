# LivingDOM — System design

[Requirements](requirements.md) · Draft 0.3 · Single-host pilot

## What the visitor sees

```mermaid
flowchart TD
    A[Visitor] --> B[LivingDOM runtime]
    B --> C{Resolver checks today's personal cache}
    C -->|Hit| D[Show saved personal art]
    C -->|Miss| E[Resolve fallback and start or join one job]
    E --> F[Show shared daily art immediately]
    E --> G[Prepare personal art in the background]
    G -->|Validated and published| H[Swap when the new frame is ready]
    G -->|Retries exhausted| I[Keep the fallback]
```

If shared art is missing, use the latest eligible artwork or a bundled illustration. Visitors without personalization use the shared edition only.

## How a job reaches storage

```mermaid
flowchart TD
    A[Personal request] --> B[Job builder]
    S[Daily scheduler] -->|Shared scope| B
    D[Component definition] --> B
    C[Allowed context] --> B
    M[Latest theme note] --> B
    B --> J[One GenerationJob with inputs and target key]
    J --> Q[(SQLite queue)]
    Q --> W[Worker calls Gemini]
    W --> V{Validate HTML in sandbox}
    V -->|Pass| P[Save immutable HTML]
    P --> U[Commit cache pointer and new note together]
    V -->|Fail| X[Discard HTML and note]
    X --> R{Retry available?}
    R -->|Yes| T[Wait 5 minutes and recheck eligibility]
    T -->|Eligible| Q
    T -->|Ineligible| K[Keep existing artwork and memory]
    R -->|No| K
```

One automatic retry generates **fresh HTML**. Both attempts count toward the daily budget. Shared jobs use only shared context and memory.

## First visit and repeat visit

```mermaid
sequenceDiagram
    participant B as Browser
    participant R as Resolver
    participant Q as Queue
    participant W as Worker
    participant S as Storage
    B->>R: Request today's art
    R->>S: Look up personal edition
    S-->>R: Miss
    R->>Q: Submit or join one job
    R-->>B: Shared art grant and job ID
    B->>B: Display shared art
    Q->>W: Complete job inputs
    W->>W: Generate and validate
    W->>S: Publish approved version and note
    B->>R: Poll job status
    R-->>B: Personal art grant
    B->>B: Load and swap frames
    Note over B,S: Same visitor returns later today
    B->>R: Request today's art
    R->>S: Look up personal edition
    S-->>R: Hit
    R-->>B: Personal art grant
    B->>B: Display saved art without generation
```

## Implementation details

<details>
<summary>1. From an HTML prompt to a saved work</summary>

### Authoring contract

```html
<script type="module" src="/livingdom.js"></script>
<living-dom id="tide" regenerate="daily"
    prompt="Invent a tide that responds to touch.">
  <p>The tide is out. Please come back soon.</p>
</living-dom>
```

A Python registration command parses the authored page with an HTML parser. It rejects duplicate or missing IDs, blank prompts and unknown policies before deployment. Publish the page and its manifest as one release. A failed registration leaves the previous release active. The browser can request only registered IDs.

**Revision.** Hash a canonical encoding of the ID, prompt, renewal policy, bundled asset digests and generation contract version. Use a separate security policy version so a safety change can immediately retire old files. Record the actual model version for diagnostics. Routine model changes take effect on the next build.

**Edition key = (scope, component ID, revision, UTC date).** Scope is either the shared audience or a server-resolved anonymous profile. An edition identifies a slot in the calendar. A version identifies one immutable file. Replacing today’s work changes its version while keeping the edition key.

### A concrete example

**Monday, 09:00.** Two tabs request Tide in the same profile. Both receive the same job ID. One Gemini request produces a silver shoreline. Once validation passes, each tab gets a separate grant to the same version.

**Monday, 16:00.** Python has restarted. SQLite still points to the shoreline file. The visitor sees the same code even with Gemini disconnected. Its waves can start in a different position.

**Tuesday, 08:00.** A new visit displays Tuesday’s shared work. The queued personal job carries Monday’s private note. A paper city appears when ready. If validation fails, the shared artwork stays visible. A tab left open since Monday never switches on a timer.

</details>

<details>
<summary>2. Browser and API contract</summary>

### Endpoints on the application origin

**POST /v1/components/{id}/resolve** checks the first-party session, current definition and clock. A write-capable request is intentional because a miss may incur cost. Require a same-origin request, JSON and an anti-forgery token. Ignore client-supplied identity, date, prompt and price controls. Return 404 for unknown IDs.

```json
{"state":"ready","version":"v17","grant":"<one-use>"}
```

A ready response is HTTP 200. An accepted miss returns 202 with a job handle and the best eligible display grant. Omit display if only the inline fallback exists.

```json
{"state":"pending","job":"j8","pollMs":1500,
 "display":{"kind":"shared","version":"s3","grant":"<one-use>"}}
```

**GET /v1/jobs/{job}** checks scope again. Return 202 while active, 200 with a fresh grant on success, or 200 with a terminal state and optional retry time on failure. Unauthorized handles return 404. Polling never starts work. Back off to five seconds with jitter. Stop on removal, cancellation or a terminal response.

**POST /v1/versions/{version}/grant** rechecks eligibility and issues a fresh grant for a retained version after expiry or explicit replay. It cannot generate. All API responses use private, no-store caching. A denied grant prompts one new resolution if the component is still active.

**POST /v1/profile** records opt-in and an optional validated color. **DELETE /v1/profile** revokes it. **POST /admin/components/{id}/replace** requires separate operator authentication, an authorized scope and an idempotency key. Refuse overlapping replacements with 409.

### Runtime responsibilities

Reserve space and retain the authored fallback. Announce loading, failure or previous status without moving focus. Keep stop and replay buttons outside the frame. Stop removes the frame and cancels local polling. Ignore late responses after stop. For reduced motion, wait for explicit play before mounting. Never insert generated markup into the host DOM.

</details>

<details>
<summary>3. Serving private HTML across origins</summary>

### One-use delivery protocol

**1. Authorize.** Private access requires a host-only session cookie. Shared access does not. For an eligible version, generate a random 256-bit grant. Store only its digest, version, scope, consent epoch and a proposed 30-second expiry. Return the raw value only to the trusted runtime. A shared edition follows the same flow for simplicity.

**2. Transfer.** Create a uniquely named iframe with sandbox="allow-scripts" and an accessible title. A temporary form in the parent targets that frame and submits the grant by POST to https://art.example.net/render. Allow this destination in the host’s form and frame policies. Remove the form immediately. Use a strict-origin referrer policy so the browser sends the host Origin on POST.

**3. Redeem.** The art host accepts only the expected application Origin and a frame navigation. Reject GET, redirects and unexpected content types. Atomically consume an unexpired grant and recheck scope, epoch, active revision, retained version and policy. On failure return a generic denial. Never expose the file directory or put grants in URLs or logs.

**4. Serve.** Read at most 2 MiB into a buffer, verify its recorded digest and return those exact bytes as UTF-8 HTML. Mark the response private, no-store and nosniff. Suppress outgoing referrers. The art host has no application cookies, API routes or cross-origin read permissions.

### What this protects

A copied frame URL carries no authority. A stolen unused grant is still a bearer credential until consumed or expired. Protect it with HTTPS, trusted host scripts and short expiry. The runtime must not accept instructions from arbitrary frame messages.

**Browser check.** Frame load events do not prove successful rendering. Have the trusted parent check grant status through POST /v1/receipts/check with the grant in the body and eligible scope after load or timeout. Retry an expired grant once. Report failure and restore fallback if delivery fails. Test form targeting, Origin headers, replay and blocked cookies in Chromium, Firefox and Safari before adopting this protocol.

</details>

<details>
<summary>4. The generator and creative memory</summary>

### One request, two outputs

The producer snapshots the registered prompt, date, random variation hint, supported browser features, permitted color and one eligible note. For shared work, use a fixed capability baseline so the first visitor’s device never determines the experience for everyone. Require responsive output. Treat preferences and prior notes as data.

```json
{
  "html": "<!doctype html><html>…</html>",
  "note": "Silver threads form a tide. Touch ties knots."
}
```

Request structured output with an HTML string and optional note. Decode the document once. Require a complete response and reject a truncated document even if a browser could repair it. Do not extract arbitrary fenced code from malformed responses. A missing or invalid note alone leaves usable HTML eligible.

**Creative contract.** Invite Gemini to choose composition, technique, interaction and motion. Permit inline CSS, JavaScript, SVG, Canvas and WebGL. Ask for original, self-contained work without external imports. No preset scene vocabulary is needed. A variation hint encourages novelty without guaranteeing it.

**Memory contract.** Keep one plain-text theme note per scope and revision. Ask for one or two sentences describing motif and interaction. Discard markup, identifiers and instruction-like content. Count the exact note with the selected model’s tokenizer or counting service before storage. If over 99 tokens, drop the last sentence and recheck once. On uncertainty omit it. Recheck before reuse if the tokenizer changes.

**Continuity.** A successful work without a valid note clears the previous note. A failed build changes neither file nor note. A new revision starts fresh. Only the note represents prior art. Never send prior HTML, CSS, JavaScript, transcripts, cookies or raw behavior to Gemini. Token counting may require a separate provider request on the generation path. Measure that usage separately.

**Provider adapter.** Keep the model name, output limit and API key server-side. Set explicit timeouts, disable implicit generation retries and record finish reason and token usage. Check the chosen model’s output limit in the pilot. The file-size ceiling does not guarantee the model can emit that much HTML.

</details>

<details>
<summary>5. Persistence and consistency</summary>

### SQLite records

**definitions** stores immutable revisions and an active revision per ID. **scopes** stores a random internal ID, session digest, consent epoch, optional color and last activity. Reserve a permanent shared scope. Use foreign keys and a single local SQLite database in WAL mode.

**editions** has a unique edition key and a nullable current version. **versions** stores a random ID, edition, sequence, relative path, digest, size, model, policy and publication time. **memory** holds only the latest note, tokenizer ID and source version per scope and revision.

**jobs** stores the immutable job payload, edition, expected prior version, consent epoch, state, attempt count and retry time. A partial unique index permits one queued, cooling down or running job per edition. **usage** records each reserved provider attempt by UTC dispatch day. **grants** records expiry, consumption and delivery status for short-lived receipts.

### Publication protocol

**Stage.** Validate the exact candidate bytes. Write a fresh random filename in a private staging directory on the same filesystem as the final directory. Flush and sync it, rename it atomically to its immutable destination and sync the directory. Never derive paths from visitor input.

**Commit.** In one short write transaction recheck job ownership, revision, consent, policy and expected prior version. Insert the version, switch the edition pointer, update memory only if the edition is newest and mark the job successful. A failed comparison discards the candidate. An older job can never move the latest pointer backward.

**Recover.** A crash before commit can leave an unreferenced file. Sweep such files on single-process startup before workers run. A crash after commit leaves a complete version. Mark interrupted running jobs failed, preserve dispatch charges and resume queued jobs. Never hold a database transaction during model calls or validation.

**Detect damage.** Check digest on resolution and delivery. Quarantine a damaged version and invalidate its grants. Find the latest eligible intact predecessor. Route repair through the ordinary miss path, including budget checks. Keep file operations off the asynchronous request loop.

</details>

<details>
<summary>6. Jobs, failures and operating limits</summary>

### Single-worker scheduling

**Resolve.** Read the active pointer first. On a miss, open a short immediate transaction and recheck it. Join an existing job before considering a new one. If eligible, insert a queued job and commit. SQLite is the queue. A wake-up signal reduces delay and periodic scans cover lost signals.

**Dispatch.** Claim a shared job first, otherwise the oldest eligible job, recheck permissions and reserve one attempt in the same transaction. Count all dispatched generations, including failures, manual replacements and uncertain outcomes after crashes. At 25 attempts per UTC day, return a budget status with the next reset time. Continue serving hits and eligible predecessors.

**Bound waiting.** Proposed pilot defaults allow one running and two waiting jobs. Return 429 with Retry-After and any eligible display grant on overflow. Joiners still receive the existing job. Expire jobs waiting over 90 seconds after becoming eligible without charging. Allow 60 seconds for generation and 10 seconds for validation. Visitors can leave while a job completes.

### Failure behavior

**Validation failure.** Discard the candidate and its note. Keep the job active with a retry time five minutes ahead. The scheduler requeues it once after rechecking consent, revision, date and budget. Generate fresh HTML from the original inputs. During cooldown, duplicate requests join the job and polls report pending. Never accept the rejected bytes.

**Retry limit.** Each edition has one retry across validation failures, timeouts and provider errors. For timeouts or provider errors, the next personal visit or shared scheduler may trigger it after cooldown. On exhaustion, return a terminal status and keep the fallback. Only a new day or operator action can start another attempt.

**Midnight or replacement.** Jobs retain their original date. A new day can queue separately. A forced replacement leaves the old pointer live until commit. A prompt or policy change revokes affected grants and makes stale jobs ineligible to publish.

**Disk or database unavailable.** Fail closed when access or integrity cannot be established. Return 503, show authored fallback and alert the operator. Stop new dispatches until storage is healthy. Never bypass the index with a public static route.

**Capacity.** At the proposed limits, 25 successful maximum-size files add at most 50 MiB per day before cleanup, excluding staging and database overhead. One shared build leaves at most 24 personal attempts. This limit suits a private pilot.

</details>

<details>
<summary>7. Isolation and data lifecycle</summary>

### Generated code is untrusted

**Before publication.** Reject oversized files, external dependencies and unsupported document features. Run the candidate in a disposable browser with its native sandbox enabled inside a separate restricted process environment. Block network egress at the OS boundary. Provide no credentials, mounted host files or persistent browser profile.

**Validation gate.** Enforce CPU, memory, process and wall-time limits. Load with production restrictions at mobile and desktop sizes. Check for uncaught errors, blank output, resize failures, prohibited requests and navigation attempts. Simulate a pointer event and verify responsiveness. Kill the entire process group on timeout. If the isolation facility is missing, refuse live generation.

**At delivery.** Apply sandbox restrictions in the frame and response headers. Deny device permissions. A proposed Content Security Policy for the art response follows.

```text
default-src 'none'; script-src 'unsafe-inline';
style-src 'unsafe-inline'; img-src data:; media-src data:;
connect-src 'none'; base-uri 'none'; form-action 'none';
frame-ancestors https://app.example.org; sandbox allow-scripts
```

Inline scripts are intentional on the art origin only. The hosting application uses a separate restrictive policy. Smoke tests and browser policies cannot guarantee safe resource use or prevent every self-navigation. Keep the pilot private. Require independent review before public exposure.

### Consent and deletion

Use a Secure, HttpOnly, SameSite=Lax, host-only cookie after opt-in. Confirm it on a subsequent request before creating private work. Without a valid cookie, resolve shared work. Explain the Gemini data flow before consent. Preference edits apply next edition.

On reset, revoke the session and grants, cancel jobs, remove pointers and memory, clear the cookie and unload active frames in cooperating tabs. Queue file deletion durably and retry failures. Previously delivered bytes cannot be recalled. Keep two successful versions per scope and component. Purge inactive personal scopes after 30 days. Retain only anonymous usage totals beyond deletion.

</details>

<details>
<summary>8. Build order and verification</summary>

### M1 · Prove static delivery first

**1. Fixture and frame.** Register Tide, store a known interactive HTML fixture and deliver it through the two-origin protocol. Inspect network requests. Confirm that copied addresses, reused grants and unauthorized version IDs fail. Check keyboard stop, replay, reduced motion and no-script fallback. Covers T01 and T04.

**2. Durable generation.** Replace the fixture lookup with a fake provider and the real isolated validator. Race two tabs, terminate the process during staging and after commit, corrupt a file and force replacement. Restart offline and compare the returned bytes with the saved digest. Covers T02, T03 and part of T06.

**3. Live pilot.** Connect Gemini only after isolation works. Measure completion, truncation, visual failures and actual spend. Review the output with the author before expanding the audience.

### M2 · Prove daily personalization

**4. Identity and time.** Use two browser profiles and a simulated clock. Exercise blocked cookies, rollover, missed days, consent withdrawal during validation and retention cleanup. Test 99-token and 100-token notes, counting failures and out-of-order publication. Covers T05–T07.

**5. Measure.** Run 100 sequential warm resolutions and deliveries. Record each endpoint’s server time to first byte and the combined browser time to display. Target under 200 ms at the 95th percentile for each warm endpoint, with zero Gemini calls. Report combined latency separately to expose handoff overhead.

**6. Review.** Compare two profiles over five days. Record changes in medium, motion and gesture alongside source duplication, model attempts, token cost, wait time, fallback rate and saved bytes. Verify the daily cap survives a restart. Exclude prompts, grants, cookies, HTML and private notes from logs. Covers T08.

### Decisions for the first review

Confirm UTC versus visitor-local renewal, whether two retained versions are enough and whether the grant handoff works across target browsers. Revisit queue size and model limits with measurements. Defer distributed workers, CDN caching and multiple coordinated artworks until the single-component experiment succeeds.

</details>

<details>
<summary>9. GenerationJob and cache selection</summary>

See requirements V2 and T06 for the fallback order. Shared art is intentionally visible to every visitor. Only the owner may see a private edition. The queue carries work awaiting generation. Finished HTML goes directly to storage after validation.

### Example of one queued scene

```json
{
  "schema": 1, "jobId": "j8", "reason": "miss",
  "target": {"scope": "profile_p7", "component": "tide",
             "revision": "r4", "day": "2026-06-02"},
  "guard": {"consentEpoch": 2, "policy": "p3",
            "expectedVersion": null},
  "modelConfig": "pilot-v1",
  "input": {
    "prompt": "Invent a tide that responds to touch.",
    "day": "2026-06-02", "variation": "e781",
    "context": {"color": "indigo", "features": ["canvas"]},
    "memory": "A silver ocean knots into threads at a touch."
  }
}
```

**Build before enqueue.** Read the definition, permitted preferences and last published note in one consistent snapshot. Insert once under the unique edition key. A joining tab reuses the payload and seed. Send only input and trusted generation instructions to Gemini. Credentials stay in worker configuration. Delete the payload on completion, cancellation or reset. Retain minimal job status for polling.

**Select independently.** For the current revision and policy, try the visitor’s work today, shared today, their last eligible private work, then the latest eligible shared work. With no match, show a bundled local illustration immediately. Skip private lookups without consent. Never copy the shared file or note into a personal record.

**Upgrade once.** Poll the desired job while showing the selected fallback. On success, load the new version in a second hidden frame. Swap after the delivery receipt, then remove the old frame. Keep the old one on failure. Do not restart playback after stop or change a visitor’s display solely at midnight.

</details>

<details>
<summary>10. Daily scheduling and Gemini capacity</summary>

### Keep a shared edition ready

**Proposed timing.** At 00:00 UTC and on startup, check the current shared edition. Enqueue a missing one through the same producer using scope “shared”, public inputs and shared memory only. A simultaneous browser miss joins the same job. A missed timer needs no historical backfill. While it runs, serve an eligible older file or bundled artwork.

**Two misses at once.** A personal visit with neither file ready can enqueue two independent jobs. Give the shared one priority. A personal page polls its own job, so it can move directly from the local illustration to personal art. An anonymous page polls only the shared job. Do not wait for the shared result to construct a personal scene.

**Reserve capacity.** For the one-component pilot, reserve one daily attempt until the first shared dispatch. Reserve one of the two waiting slots while shared work still needs to be queued. If it fails, allow one scheduled retry after five minutes within budget. Keep fallback delivery available even when admission is closed.

### Separate concurrency from quota

Begin with one active generation. A single API key does not determine allowable parallelism. Check project and model limits in Google AI Studio before increasing concurrency. Track request rate, token consumption, daily allowance and validation capacity separately. The 25-attempt ceiling is a local cost control.

Use one common admission limiter across workers. Honor provider retry timing on 429, otherwise use bounded exponential backoff with jitter. Pause dispatch during cooldown. Retries reenter admission and consume budget. Additional workers cannot raise provider quotas. Before adding processes, replace startup recovery with expiring job leases and reject commits from former owners.

### Additional acceptance checks

Run the timer twice with ten visitors arriving. Expect one shared job and at most one private job per admitted profile. Inspect payloads for cross-profile data. Simulate provider throttling, an empty cache, rejected HTML and a stopped frame. Confirm immediate fallback, unchanged memory on failure and zero generation on a personal hit.

</details>

<details>
<summary>Single-host deployment</summary>


**Delivery.** The browser knows a component ID. Python decides which saved version the visitor may see. The browser submits a short-lived grant to load the document in a separate frame. A repeat visit uses two exchanges to fetch the art, one delivery check and zero model calls.

**Generation.** One worker in the Python application picks up durable jobs. It asks Gemini for HTML and a brief theme note, runs a disposable browser check, then publishes the file. The HTTP server continues serving existing works during generation.

**Deployment.** Two HTTPS hostnames route to one application process through a local reverse proxy. SQLite and the artwork directory live on persistent local disk. The validator runs outside the application’s trust boundary. A daily timer warms one shared edition per component. No separate queue server or CDN is needed.

**Decision to test first.** Prove the isolated frame can display a saved file, survive a reload through the host and reject a copied address. That experiment requires no API key.

</details>
