# Sandbox validator

[System design](system-design.md) · [Pool sizing](capacity.md)

**One warm microVM per browser test attempt.** Pay startup cost before the job arrives. Destroy the entire guest after its first assignment, including on timeout.

```mermaid
flowchart LR
    A[Clean image] --> B[Boot browser]
    B --> C[Health check]
    C --> D[(Ready pool)]
    D --> E[Lease one VM]
    E --> F[Run one work]
    F --> G[Destroy VM]
    E -.->|Refill immediately| A
```

## What gets tested?

```mermaid
flowchart TD
    A[Private staged bytes] --> B{Digest matches?}
    B -->|No| X[Quarantine and investigate]
    B -->|Yes| C[Check size, syntax and policy]
    C -->|Violation| R[Reject candidate]
    C -->|Allowed| D[Lease clean browser]
    D --> E[Mobile and desktop probes]
    E --> F{Verdict}
    F -->|Pass| P[Issue digest-bound receipt]
    F -->|Candidate failure| R
    F -->|Infrastructure failure| I[Recheck once in a fresh VM]
    R --> J[Regenerate once if eligible after cooldown]
    P --> K[Publisher rechecks current job and policy]
```

| Probe | Proposed acceptance gate |
|---|---|
| Document | Complete provider response, valid UTF-8, self-contained HTML up to 2 MiB |
| Safety | No external loads, prohibited navigation, popups, permissions or policy violations |
| Rendering | Visible output at 390 × 844 and 1440 × 900 after resize |
| Interaction | Browser responds after pointer, touch and resize events without uncaught exceptions |
| Resources | Ten seconds total guest execution, one vCPU, 512 MiB guest RAM and bounded scratch space |

Use two samples per viewport. A low-contrast or still image alone is inconclusive. Flag ambiguous artwork for review and keep the fallback. Test WebGL capability with a known-good fixture before blaming artwork for renderer failure.

<details>
<summary>How the pool stays warm</summary>

Run a controller per zone on dedicated virtualization hosts. Preboot Firecracker microVMs with a pinned Chromium build and native browser sandbox enabled. Use a read-only image, disposable scratch disk, no NIC, no credentials and no host mounts. Use software rendering initially. Benchmark its cost and compatibility.

The controller holds a registry of booting, ready, leased and draining guests. Atomically remove a ready guest before assignment. Bind a random lease ID to one job attempt. Start the replacement immediately. Reap expired leases with an external watchdog. Age out idle guests with jitter. Roll new browser images through a canary pool and drain outdated guests.

Keep minimum ready capacity in every zone. Scale using arrival rate, queue age, measured boot latency and available CPU. Reserve some capacity for shared work. If empty, bound the queue and throttle upstream generation. Never skip isolation or run work in a shared application browser.

</details>

<details>
<summary>Trust boundary and verdict contract</summary>

A trusted host supervisor fetches staged bytes, checks the expected digest and transfers only the document and test plan through a bounded channel. The guest receives no separate profile, cloud token or object-store URL. Collect browser events and screenshots outside the page context. Enforce limits from outside the guest. Page scripts cannot declare themselves successful.

```json
{
  "job": "j8", "attempt": 1, "stageFence": 42,
  "digest": "sha256:<candidate digest>", "policy": "p3",
  "image": "browser-17", "verdict": "pass",
  "elapsedMs": 2940, "reasons": []
}
```

Authenticate receipts between services. Reject stale attempts, image revocations, changed digests and wrong policy versions. Store reason codes and timings. Avoid retaining private screenshots and HTML in logs.

- **Candidate failure** discards the note and quarantines or deletes the bytes. After five minutes allow one automatic regeneration if still eligible. Transient model errors and generation timeouts use the same retry allowance. Respect longer provider cooldowns. Permanent configuration errors stop immediately. Recheck the date, consent, quota and revision before retrying. A second failure leaves published state untouched.
- **Infrastructure failure** (for example, host loss) retries validation of the same digest once on another healthy host, without paying for another model call. Persistent failures go to a restricted dead-letter queue. Bound retention and page operators.
- **Unknown or tampered input** fails closed. No automatic promotion after a timeout.

</details>

## The visitor still needs isolation

A ten-second test cannot prove future behavior. Use a separate art origin, a sandboxed iframe with only scripts enabled, a host-controlled stop button and restrictive permissions. A baseline response policy is below.

```text
default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline';
img-src data:; media-src data:; connect-src 'none'; base-uri 'none';
form-action 'none'; frame-ancestors https://app.example.org; sandbox allow-scripts
```

Replace the example origin at deployment. Client-side CPU abuse and self-navigation remain risks. Require independent security, privacy and content review before public release.
