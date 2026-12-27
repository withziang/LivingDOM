# LivingDOM — Product requirements

[System design](system-design.md) · [Sandbox](validator.md) · [Scale tests](capacity.md) · Draft 0.6

LivingDOM is a standalone art website. Visitors open it and explore today’s work without writing a prompt. Refreshing replays the saved artwork. [Developer integrations](future-plans.md) are future experiments.

## Which artwork appears?

```mermaid
flowchart TD
    A{Personalization enabled?} -->|Yes| B{Personal art today?}
    A -->|No| C{Shared art today?}
    B -->|Hit| D[Show personal art]
    B -->|Miss| E[Start or join a personal job]
    E --> C
    C -->|Hit| F[Show shared art]
    C -->|Miss| G[Start or join the shared job]
    G --> H[Show eligible older art or bundled fallback]
```

The page shows available art immediately. Once the requested edition passes validation and loads, it replaces the fallback unless playback is stopped. Requests for the same edition share a job.

## What carries over to tomorrow?

```mermaid
flowchart LR
    A[Monday's approved work] --> B[Saved HTML]
    B --> C[Monday visits]
    A --> D[Theme note under 100 tokens]
    D --> E[Tuesday's generation]
```

> A silver ocean knots into threads at a touch.

Only the latest AI-written description of the artwork carries over. Visitor interactions stay in the browser and never inform future editions. Previous HTML, CSS and JavaScript stay out of the prompt.

## Milestones

1. **One interactive artwork** — generate, validate, save and replay an artwork.
2. **Personal daily editions** — add opt-in profiles, shared fallback and short creative memory.
3. **Distributed delivery** — design for one million daily active visitors, replicated caches, multiple generators and prewarmed validation pools.

## Requirements and acceptance tests

<details>
<summary>What the first release should prove</summary>

**For visitors.** A work can feel personal and surprising while remaining familiar on refresh. The same code can move differently each time it runs. We preserve the work, without freezing a particular frame or saving every interaction.

**For the artist.** Gemini chooses the subject, composition, motion and interaction. LivingDOM provides a creative brief and keeps playback controls outside the artwork.

**For operators.** Serve saved editions across regions when Gemini is unavailable. Scale delivery, generation and validation independently.

</details>

<details>
<summary>Milestones and release scope</summary>

**M1 · One interactive artwork.** Generate one shared artwork from LivingDOM’s daily creative brief, check it, save it as HTML and embed it safely. Prove that a reload and a server restart both reuse the saved file. Let the operator request a replacement.

**M2 · A personal daily edition.** Add anonymous first-party identity, optional preferences, daily renewal and a rolling theme note under 100 tokens. Demonstrate two visitors over several simulated days. M1 and M2 together define the MVP.

**M3 · Distributed delivery.** Use the distributed design from the start. Verify throughput, isolation and recovery at the modeled peak before claiming support for one million daily visitors.

The target is distributed operation. Full-page generation and public sharing remain outside the MVP. Proposed defaults require benchmarking.

</details>

<details>
<summary>1. The daily artwork and visitor experience</summary>

**A1 · Compose the brief.** LivingDOM builds each generation request on the server from the date, a variation seed, allowed context and an optional theme note. The website provides no prompt field.

**A2 · Preserve the experience.** If the internal artwork configuration is missing or invalid, keep the bundled illustration visible and skip generation.

### What a visitor sees

**V1 · First visit.** Reserve space and show today’s shared artwork immediately while an opted-in visitor’s private job runs. For anonymous visits the shared artwork is the final edition. If no eligible cached work exists, show bundled art. Swap in validated personal art automatically without reloading.

**V2 · Return visit.** Prefer today’s private work, then today’s shared edition, then an eligible prior private or shared edition. Label earlier editions. Never switch solely because midnight passed.

**V3 · Control.** The host provides a keyboard-accessible stop control that unloads the artwork and a way to reopen it. Respect reduced-motion settings by waiting for explicit playback. Give the frame a descriptive title and announce loading or failure without moving focus.

**V4 · Recovery.** If no eligible work exists, show the authored fallback on failure. Explain when a retry is available. The fallback also works when the runtime fails to load.

</details>

<details>
<summary>2. Creative freedom and memory</summary>

### What Gemini receives

**G1 · Creative brief.** Send the site’s artistic instructions, the edition date, a fresh random seed, available display capabilities and any permitted preferences. Include the previous theme note if available. A seed encourages variation without promising deterministic output.

**G2 · Open medium.** Gemini writes the component’s HTML, CSS and JavaScript. It may invent a technique, combine browser APIs, draw with SVG, animate a canvas or write shaders. Do not require a preset catalog, palette, layout or scene schema. Require the work to fit its frame and operate within the execution limits in section 4.

**G3 · One response.** Ask for a complete, self-contained HTML document and a separate plain-text note about the new work. Save the HTML as a browser-ready file. Keep the note in private metadata. An invalid note alone must not discard usable art.

### How tomorrow remembers today

**G4 · Keep one note.** Only the last published plain-text note may represent prior art in a model request. Exclude raw HTML, CSS, JavaScript, images, logs and transcripts. Keep shared and private notes separate. Replace the note when a version becomes active. If its note is invalid, clear the previous note. A staged future edition cannot change today’s memory.

**G5 · Enforce the budget.** Limit the entire prior-art note to 99 tokens using the selected Gemini model’s token counting method. Shorten at a sentence boundary and recheck if needed. Omit the note if counting fails or no safe sentence fits. The budget applies only to creative memory.

**G6 · Invite change.** Describe the central idea, visual motif and interaction in a sentence or two. Treat the note as descriptive data. Invite Gemini to reinterpret one detail or depart entirely. A failed attempt leaves the previous published note unchanged.

### Example across two days

**Monday’s note.** A silver ocean breathes in fine threads. Touch pulls the tide into knots that slowly unravel.

**Tuesday’s possible response.** A paper city folds toward the cursor. Its streets loosen like knots when the visitor lets go. The gesture survives the change of medium.

</details>

<details>
<summary>3. Generation, storage and delivery</summary>

### What counts as the same work

**C1 · Resolve the edition.** Use the site ID, audience scope (private profile or shared), component ID, definition revision and calendar date. Proposed default is UTC, evaluated at request time. A change to site instructions or assets creates a new revision. An existing tab keeps its loaded work. A later visit uses the new definition.

**Cache lifetime.** Shared and private editions expire at the end of a 24-hour UTC window. Use an opaque first-party profile ID for private keys. Never use IP addresses.

**C2 · Separate storage from display.** Python owns the durable HTML files and a lookup index. TypeScript asks for the current edition and embeds its file. A cache hit requires no model call, compilation or reconstruction of the HTML. Private browser responses use `private, no-store`. Only the authorized delivery layer can cache private bytes. Clearing the server’s in-memory cache must preserve saved editions.

### Resolution rules in priority order

**C3 · Check access and eligibility.** Resolve identity on the server. Reject unknown components and unauthorized files. Never fall back across visitors, revoked permissions, incompatible security policies or changed definitions.

**C4 · Return a valid hit.** Restore missing cache entries from durable storage. Verify the exact digest. Quarantine corruption and coordinate repair. Cache eviction alone never triggers Gemini.

**C5 · Join ongoing work.** If generation for this edition is underway, reuse that job. Concurrent tabs must share the outcome. A browser disconnect must not publish an incomplete file.

**C6 · Generate on demand.** Warm one shared work daily. On a personal miss, queue a snapshot of prompt, allowed context, note and target. Validate before publishing to that target. Skip missed days and prevent older jobs from overwriting newer memory.

**C7 · Publish together.** Stage the file, then commit its reference and note together. Record the revision, edition, generation time, model, digest, validation status and usage. Preserve the prior eligible file until replacement succeeds. Recover safely after interrupted writes.

**C8 · Handle forced replacement.** An authenticated operator may regenerate a current edition for testing. Assign a new version, keep the old file available during validation and switch only on success. Ordinary refreshes never force a replacement.

</details>

<details>
<summary>4. Privacy and executable code</summary>

### Personalization boundaries

**P1 · Anonymous by default.** Offer a shared daily edition without tracking. Proposed default for personal editions is opt-in using a random first-party cookie with HttpOnly, Secure and SameSite protection. If cookies are blocked, use the shared edition. Clearing a cookie loses continuity with that profile.

**P2 · Minimal inputs.** Start with an optional color preference. Explain what goes to Gemini before enabling personalization. Keep cookies, identifiers, IP addresses and raw browsing activity out of model inputs and creative notes. Do not rely on third-party cookies or infer sensitive attributes.

**P3 · Reset and retention.** Provide a reset that revokes access, clears the cookie, deletes associated files and notes, and prevents in-flight work from restoring them. Retain two published versions per scope and component plus any staged next-day shared version. Delete private profiles and their data after 30 inactive days. Apply preference changes on the next edition unless permission is withdrawn, which takes effect immediately.

### Creative freedom inside a restricted frame

**S1 · Isolate execution.** Treat generated code as untrusted. Serve it from a dedicated origin in a sandboxed iframe with scripts enabled and no same-origin privilege. Keep the parent DOM, host storage, credentials, device permissions, forms, popups, downloads and top-level navigation unavailable.

**S2 · Restrict delivery.** Authorize each private artifact request independently. Prevent public caching of personalized responses. Use restrictive content and permissions policies, inline resources and no external dependencies for the demo. Keep API keys on the server. Never execute generated code directly in Python.

**S3 · Check before release.** Reject malformed, oversized or incomplete files. Lease a fresh prewarmed single-use microVM for each browser test attempt. Smoke-test in a disposable browser with network egress blocked and resource limits. Check startup, visible output, resizing, runtime errors and prohibited actions. Reject failures and retain the last eligible work.

**S4 · Recognize limits.** Browser sandboxing alone cannot guarantee CPU limits or prevent every navigation channel. Keep the demo private until independent isolation, abuse and content reviews establish acceptable public-use safeguards. Never embed secrets in the artwork.

</details>

<details>
<summary>5. Operations and evaluation</summary>

### Distributed operating limits

**O1 · Bound cost.** Enforce shared model request, token and spend limits across every worker. Reserve shared capacity. Count manual calls and retries. Serve fallbacks at the cap.

**O2 · Bound waiting.** Limit each generation to 60 seconds, each browser run to 10 seconds and each HTML file to 2 MiB. Candidate failures and transient model failures share one automatic regeneration after five minutes, subject to eligibility and provider cooldown. A validator outage permits one separate recheck of the same bytes. See [failure rules](validator.md).

**O3 · Observe outcomes.** Record cache hits, misses, joined requests, latency, token use, errors by category, fallback use and stored bytes. Keep private source, notes, request bodies and access credentials out of logs. Show visitors a plain-language status without exposing provider errors.

**O4 · Measure delivery.** Verify p95 warm resolution under 200 ms and p95 ready sandbox checkout under 100 ms at modeled peak. Report browser display time, queue delays, generation time and cost separately.

### Review the art as well as the system

Run two consenting test profiles across five simulated days with the same artistic instructions. Give one visitor an optional color preference. Save review screenshots and notes locally with permission. Compare consecutive works and same-day pairs.

Reviewers should describe what changed in composition, medium, movement or interaction, whether the hint carried forward and which works felt repetitive. Record exact source duplicates separately. A surprising departure is a valid outcome. Token counts and file differences alone cannot establish creative variety.

### Decisions to revisit after the pilot

Should the daily boundary follow local time? Should visitors get a deliberate way to start over creatively? Would trusted local libraries or curated media improve the art enough to justify a larger execution surface? Use the pilot results to decide.

</details>

<details>
<summary>6. Acceptance and release checklist</summary>

Use a controllable clock, two isolated browser profiles and a recorded test generator for repeatable checks. Confirm the creative workflow separately with live Gemini. These are planned tests.

### M1 · One interactive artwork

**T01 · First load.** Open the homepage without supplying a prompt. Verify a visible interactive work appears without reload and a complete HTML file survives in object storage. An unknown ID shows fallback with zero calls. (A1–A2, V1, G1–G3)

**T02 · Cache and restart.** Refresh ten times, restart Python, disconnect Gemini and reload. Compare the saved digest and confirm zero further calls. Change the site’s artistic instructions and confirm the previous revision is ineligible. (C1–C2)

**T03 · Failure recovery.** Inject truncated HTML, an external fetch, a stalled script, a timeout and an interrupted write. Verify one automatic regeneration after failed validation. Fail twice and confirm no third call or change to the prior file or note. Test a failed and a successful operator replacement. (C6–C8, S1–S4, O1–O3)

**T04 · Host usability.** Check desktop and narrow mobile layouts, keyboard controls, reduced motion and disabled JavaScript. Confirm the parent remains usable and the frame cannot read its cookies or alter its navigation. (V3–V4, S1)

### M2 · Personal daily editions

**T05 · Identity.** Confirm separate private editions for two profiles. A copied private file address must fail for the other profile. Test blocked cookies, reset during generation and expiry after inactivity. (P1–P3, S2)

**T06 · Day change.** With the shared edition ready, open two tabs in one profile. Verify immediate shared art, one personal job and one new private version. With no eligible editions in storage, verify bundled art and one job per missing scope. Separately evict only the caches and verify zero generation calls. (V2, C1–C7)

**T07 · Memory.** Inspect model inputs for first, subsequent and failed editions. Test notes of 99 and 100 tokens and counting failure. Verify no source history, private IDs or accumulated notes enter the next request. (G4–G6, P2)

**T08 · Creative review.** Run the ten-work pilot and record how the works vary. Confirm that interaction data never enters the next brief. (G1–G6)

### M3 · Distributed delivery

**T09 · Scale review.** Run [distributed failure tests](capacity.md). Verify budget enforcement across restarts and zero stale publications. (O1–O4)

</details>
