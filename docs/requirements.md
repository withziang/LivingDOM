# LivingDOM — Product requirements

[System design](system-design.md) · Draft 0.3 · Private pilot

One HTML component gives each visitor a daily artwork. Refreshing reuses the saved HTML.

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

When the requested edition is ready, the runtime replaces the fallback without a refresh.

## What carries over to tomorrow?

```mermaid
flowchart LR
    A[Monday's approved work] --> B[Saved HTML]
    B --> C[Monday visits]
    A --> D[Theme note under 100 tokens]
    D --> E[Tuesday's generation]
```

> A silver ocean knots into threads at a touch.

Only the latest note goes forward. Previous HTML, CSS and JavaScript stay out of the prompt.

## Milestones

1. **One working component** — generate, validate, save and replay an artwork.
2. **Personal daily editions** — add opt-in profiles, shared fallback and short creative memory.

The pilot runs on one host. Full-page generation, accounts, public sharing, distributed workers and CDN delivery are outside the MVP.

## Requirements and acceptance tests

<details>
<summary>What the first release should prove</summary>

**For visitors.** A work can feel personal and surprising while remaining familiar on refresh. The same code can move differently each time it runs. We preserve the work, without freezing a particular frame or saving every interaction.

**For authors.** A single HTML element should be enough to reserve space, describe an idea and provide a fallback. The author keeps control of the surrounding page. Gemini chooses the composition, medium, motion and interaction inside the element.

**For operators.** One Python process and local persistent storage should suffice for a private demo. Returning visitors should still see their saved work when Gemini is offline. A TypeScript runtime loads it in the browser.

</details>

<details>
<summary>Two milestones</summary>

**M1 · One working component.** Generate one shared artwork from an author’s prompt, check it, save it as HTML and embed it safely. Prove that a reload and a server restart both reuse the saved file. Let the operator request a replacement.

**M2 · A personal daily edition.** Add anonymous first-party identity, optional preferences, daily renewal and a rolling theme note under 100 tokens. Demonstrate two visitors over several simulated days. M1 and M2 together define the MVP.

</details>

<details>
<summary>Scope and decision status</summary>

The requirements below describe the proposed MVP. Items marked “proposed” are reviewable defaults. The project does not yet need a custom compiler, full-page generation, accounts, public sharing, multiple workers or a CDN. Hosting and detailed system design come later.

</details>

<details>
<summary>1. Authoring and visitor experience</summary>

### A minimal page integration

The example below proposes the public syntax. The developer loads the compiled runtime once and places a custom element in an ordinary HTML page.

```html
<script type="module" src="/livingdom.js"></script>
<living-dom id="tide" regenerate="daily"
    prompt="Invent a tide that responds to touch.">
  <p>The tide is out. Please come back soon.</p>
</living-dom>
```

**A1 · Register the prompt.** An author-controlled setup step reads the element and registers its ID, prompt and renewal policy with Python. The browser requests the registered ID. Editing a live page in developer tools cannot change the server prompt or trigger arbitrary paid requests. Prompts in HTML are public.

**A2 · Fail locally.** Missing or duplicate IDs, empty prompts and unknown policies produce an author-facing diagnostic. Invalid elements keep their fallback and incur no generation cost. The rest of the page remains usable.

### What a visitor sees

**V1 · First visit.** Reserve space and show today’s shared artwork immediately while a private job runs. If no eligible cached work exists, show bundled art. Swap in validated personal art automatically without reloading.

**V2 · Return visit.** Prefer today’s private work, then today’s shared edition, then an eligible prior private or shared edition. Label earlier editions. Never switch solely because midnight passed.

**V3 · Control.** The host provides a keyboard-accessible stop control that unloads the artwork and a way to reopen it. Respect reduced-motion settings by waiting for explicit playback. Give the frame a descriptive title and announce loading or failure without moving focus.

**V4 · Recovery.** If no eligible work exists, show the authored fallback on failure. Explain when a retry is available. The fallback also works when the runtime fails to load.

</details>

<details>
<summary>2. Creative freedom and memory</summary>

### What Gemini receives

**G1 · Creative brief.** Send the registered prompt, the edition date, a fresh random seed, available display capabilities and any permitted preferences. Include the previous theme note if available. A seed encourages variation without promising deterministic output. Use fresh generation settings that allow variation.

**G2 · Open medium.** Gemini writes the component’s HTML, CSS and JavaScript. It may invent a technique, combine browser APIs, draw with SVG, animate a canvas or write shaders. Do not require a preset catalog, palette, layout or scene schema. Require the work to fit its frame and operate within the execution limits in section 4.

**G3 · One response.** Ask for a complete, self-contained HTML document and a separate plain-text note about the new work. Save the HTML as a browser-ready file. Keep the note in private metadata. An invalid note alone must not discard usable art.

### How tomorrow remembers today

**G4 · Keep one note.** Only the last published plain-text note may represent prior art in a model request. Exclude raw HTML, CSS, JavaScript, images, logs and transcripts. Keep shared and private notes separate. Replace the note at publication.

**G5 · Enforce the budget.** Limit the entire prior-art note to 99 tokens using the selected Gemini model’s token counting method. Shorten at a sentence boundary and recheck if needed. Omit the note if counting fails or no safe sentence fits. The budget applies only to creative memory.

**G6 · Invite change.** Describe the central idea, visual motif and interaction in a sentence or two. Treat the note as descriptive data. Invite Gemini to reinterpret one detail or depart entirely. A failed attempt leaves the previous published note unchanged.

### Example across two days

**Monday’s note.** A silver ocean breathes in fine threads. Touch pulls the tide into knots that slowly unravel.

**Tuesday’s possible response.** A paper city folds toward the cursor. Its streets loosen like knots when the visitor lets go. The gesture survives the change of medium.

</details>

<details>
<summary>3. Generation, storage and delivery</summary>

### What counts as the same work

**C1 · Resolve the edition.** Use the visitor or shared scope, component ID, definition revision and calendar date. Proposed default is UTC, evaluated at request time. A prompt or asset change creates a new revision. An existing tab keeps its loaded work. A later visit uses the new definition.

**C2 · Separate storage from display.** Python owns the durable HTML files and a lookup index. TypeScript asks for the current edition and embeds its file. A cache hit requires no model call, compilation or reconstruction of the HTML. Browser caching is optional. Clearing the server’s in-memory cache must preserve saved editions.

### Resolution rules in priority order

**1. Check access and eligibility.** Resolve identity on the server. Reject unknown components and unauthorized files. Never fall back across visitors, revoked permissions, incompatible security policies or changed definitions.

**2. Return a valid hit.** Confirm the indexed file exists and matches its recorded digest. Serve its exact bytes. Quarantine a missing or damaged entry and treat it as a miss.

**3. Join ongoing work.** If generation for this edition is underway, reuse that job. Concurrent tabs must share the outcome. A browser disconnect must not publish an incomplete file.

**4. Generate on demand.** Warm one shared work daily. On a personal miss, queue a snapshot of prompt, allowed context, note and target. Validate before publishing to that target. Skip missed days and prevent older jobs from overwriting newer memory.

**5. Publish together.** Stage the file, then commit its reference and note together. Record the revision, edition, generation time, model, digest, validation status and usage. Preserve the prior eligible file until replacement succeeds. Recover safely after interrupted writes.

**6. Handle forced replacement.** An authenticated operator may regenerate a current edition for testing. Assign a new version, keep the old file available during validation and switch only on success. Ordinary refreshes never force a replacement.

</details>

<details>
<summary>4. Privacy and executable code</summary>

### Personalization boundaries

**P1 · Anonymous by default.** Offer a shared daily edition without tracking. Proposed default for personal editions is opt-in using a random first-party cookie with HttpOnly, Secure and SameSite protection. If cookies are blocked, use the shared edition. Clearing a cookie loses continuity with that profile.

**P2 · Minimal inputs.** Start with an optional color preference. Explain what goes to Gemini before enabling personalization. Keep cookies, identifiers, IP addresses and raw browsing activity out of model inputs and creative notes. Do not rely on third-party cookies or infer sensitive attributes.

**P3 · Reset and retention.** Provide a reset that revokes access, clears the cookie, deletes associated files and notes, and prevents in-flight work from restoring them. Proposed retention is two successful editions per component and deletion after 30 inactive days. Apply preference changes on the next edition unless permission is withdrawn, which takes effect immediately.

### Creative freedom inside a restricted frame

**S1 · Isolate execution.** Treat generated code as untrusted. Serve it from a dedicated origin in a sandboxed iframe with scripts enabled and no same-origin privilege. Keep the parent DOM, host storage, credentials, device permissions, forms, popups, downloads and top-level navigation unavailable.

**S2 · Restrict delivery.** Authorize each private artifact request independently. Prevent public caching of personalized responses. Use restrictive content and permissions policies, inline resources and no external dependencies for the demo. Keep API keys on the server. Never execute generated code directly in Python.

**S3 · Check before release.** Reject malformed, oversized or incomplete files. Smoke-test in a disposable browser with network egress blocked and resource limits. Check startup, visible output, resizing, runtime errors and prohibited actions. Reject failures and retain the last eligible work.

**S4 · Recognize limits.** Browser sandboxing alone cannot guarantee CPU limits or prevent every navigation channel. Keep the demo private until independent isolation, abuse and content reviews establish acceptable public-use safeguards. Never embed secrets in the artwork.

</details>

<details>
<summary>5. Operations and evaluation</summary>

### Proposed limits for a single-host demo

**O1 · Bound cost.** Allow one active generation at a time. Set a configurable daily cap, initially 25 model attempts across the demo, including manual calls and failures. Check it before dispatch. Reserve capacity atomically and persist usage across restarts. At the cap, serve eligible saved work or fallback.

**O2 · Bound waiting.** Allow 60 seconds for generation, 10 seconds for validation and 2 MiB per file. After failed validation, automatically regenerate once after five minutes if still eligible. Timeouts and provider errors share that retry allowance. Never retry on every refresh.

**O3 · Observe outcomes.** Record cache hits, misses, joined requests, latency, token use, errors by category, fallback use and stored bytes. Keep private source, notes, request bodies and access credentials out of logs. Show visitors a plain-language status without exposing provider errors.

**O4 · Measure delivery.** Proposed target is a 95th-percentile response time below 200 ms for 100 sequential warm requests on the demo host, measured at the server through the first byte. Separately record first-generation time and browser render time. Report model usage per successful edition.

### Review the art as well as the system

Run two consenting test profiles across five simulated days with the same author prompt. Give one visitor an optional color preference. Save review screenshots and notes locally with permission. Compare consecutive works and same-day pairs.

Reviewers should describe what changed in composition, medium, movement or interaction, whether the hint carried forward and which works felt repetitive. Record exact source duplicates separately. A surprising departure is a valid outcome. Token counts and file differences alone cannot establish creative variety.

### Decisions to revisit after the pilot

Should the daily boundary follow local time? Should visitors get a deliberate way to start over creatively? Would trusted local libraries or curated media improve the art enough to justify a larger execution surface? Use the pilot results to decide.

</details>

<details>
<summary>6. Acceptance and release checklist</summary>

Use a controllable clock, two isolated browser profiles and a recorded test generator for repeatable checks. Confirm the creative workflow separately with live Gemini. These are planned tests.

### M1 · One working component

**T01 · First load.** Register the sample element. Verify a visible interactive work appears without reload and a complete HTML file survives on disk. An unknown ID shows fallback with zero calls. (A1–A2, V1, G1–G3)

**T02 · Cache and restart.** Refresh ten times, restart Python, disconnect Gemini and reload. Compare the saved digest and confirm zero further calls. Change the registered prompt and confirm the previous revision is ineligible. (C1–C2)

**T03 · Failure recovery.** Inject truncated HTML, an external fetch, a stalled script, a timeout and an interrupted write. Verify one automatic regeneration after failed validation. Fail twice and confirm no third call or change to the prior file or note. Test a failed and a successful operator replacement. (C5–C6, S1–S4, O1–O3)

**T04 · Host usability.** Check desktop and narrow mobile layouts, keyboard controls, reduced motion and disabled JavaScript. Confirm the parent remains usable and the frame cannot read its cookies or alter its navigation. (V3–V4, S1)

### M2 · Personal daily editions

**T05 · Identity.** Confirm separate private editions for two profiles. A copied private file address must fail for the other profile. Test blocked cookies, reset during generation and expiry after inactivity. (P1–P3, S2)

**T06 · Day change.** With the shared edition ready, open two tabs in one profile. Verify immediate shared art, one personal job and one new private version. Repeat with both caches empty and verify a bundled fallback and one shared job. (V2, C1–C5)

**T07 · Memory.** Inspect model inputs for first, subsequent and failed editions. Test notes of 99 and 100 tokens and counting failure. Verify no source history, private IDs or accumulated notes enter the next request. (G4–G6, P2)

**T08 · Pilot sign-off.** Run the warm-cache benchmark, verify the daily cap across restart and complete the ten-work creative review. Record failures and open decisions before expanding to multiple components or public access. (O1–O4)

</details>
