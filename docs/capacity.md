# Capacity and race conditions

[System design](system-design.md) · [Sandbox validator](validator.md)

**Planning estimates only.** One million daily active visitors, one component, five views per visitor, 10× peak traffic and one shared generation per day. Vary the fraction receiving a personal edition. The table counts private generations only, with no retries. Add the scheduled shared job separately.

| Personal share | Private jobs/day | Peak jobs/s | Model calls in flight | Busy validators |
|---|---:|---:|---:|---:|
| 10% | 100,000 | 11.6 | 348 | 35 |
| 50% | 500,000 | 57.9 | 1,737 | 174 |
| 100% | 1,000,000 | 115.7 | 3,473 | 348 |

Assume steady arrivals during the peak. Divide daily jobs by 86,400 and multiply by ten. Multiply that unrounded peak by a **30-second mean model call** or **three-second mean validation**, rounding up. These are mean concurrent slots rounded up. They exclude queueing headroom and host overhead. Check actual Gemini project limits and spend before admission.

## Where capacity goes

| Resource | Full personal scenario |
|---|---|
| Resolver | 579 peak views/s before polling, grant redemption and receipts |
| Polling | 3,473 pending calls polling every two seconds add about 1,737 requests/s |
| Object storage | 256 KiB average × 1M editions = 244 GiB/day, about 488 GiB for two versions |
| Regional RAM | 1 KiB per pointer × 1M × three copies = 2.86 GiB before overhead |
| Full HTML in RAM | Three full copies of one day would consume about 732 GiB |
| Delivery | Five million 256 KiB transfers ≈ 1.19 TiB/day before compression or fallback swaps |
| Provider | About 6,945 peak generation requests/minute before retries or token counting |

With a 5% regeneration rate, multiply the generation load by 1.05. At 100% personalization, every $0.001 per attempt costs about $1,050/day including retries. This example uses a hypothetical unit price. If quota falls short, keep shared art available and cap personal admissions.

## Warm pool budget

At 115.74 candidates/s, plan for 348 busy guests. If replacing a guest takes two seconds, expect about 232 more booting. A one-second ready reserve adds 116. That is **696 guest slots** before placement overhead, retries and zone loss. At 512 MiB each, guest memory alone is 348 GiB. Sustaining this rate also requires about 116 clean boots per second. These figures describe the no-retry baseline.

For three equal zones surviving one failure, provision at least 348 slots per zone under these assumptions. Measure cold boot percentiles, destruction lag, memory, CPU, burst size and queue delay before choosing fleet size. A ten-second validation average would require 1,158 busy guests alone.

## What happens when two workers race?

```mermaid
sequenceDiagram
    participant A as Worker A
    participant F as Job authority
    participant B as Worker B
    A->>F: Claim validation lease
    F-->>A: Fence 41
    Note over A,F: A stalls and its lease expires
    B->>F: Reclaim same stage
    F-->>B: Fence 42
    A->>F: Submit late pass with fence 41
    F-->>A: Reject stale result
    B->>F: Submit pass with fence 42
    F-->>B: Accept validation result once
```

Delivery is at least once. Each stage increments a durable fencing counter on claim. Renew leases only while the owner and counter match. Use authority-controlled expiry. An expired worker cannot commit, even if its replacement has not finished. Duplicate provider charges remain possible after ambiguous timeouts.

## Release tests

| Inject | Required outcome |
|---|---|
| 100 simultaneous requests from two regions for one edition | One active job and one published version |
| Outbox relay crash after broker acknowledgement | Replayed event cannot claim a completed stage |
| CDN eviction and empty Valkey | Same bytes fetched from origin, zero generation calls |
| Delayed invalidation after profile reset | Deny old grant on a hot edge and reject late publication |
| Midnight during validation | Old job cannot overwrite new memory or date |
| Host failure after staging | Retry same digest in a clean VM, collect abandoned objects |
| Second candidate rejected | No third automatic generation, no change to saved note |
| Regional outage or quota exhaustion | Keep eligible shared or bundled fallback available |
| One zone drains during peak | No reused guests, no unvalidated releases, bounded queues |

Replay synthetic traffic with a stub provider first. Proposed targets are p95 warm resolve below 200 ms and p95 ready-guest checkout below 100 ms at modeled peak. Track end-to-end time to first artwork separately from personalization time, plus fallback rate, queue age, stale commits rejected, provider errors and cost per published edition.
