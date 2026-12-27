# Future plans · Bringing LivingDOM to other websites

LivingDOM starts as a [standalone art experience](../README.md). Both ideas below are experiments for later. The examples illustrate possible APIs.

## 1. Embed the daily artwork

A gallery wants LivingDOM on its homepage. It adds one component and leaves the art direction to LivingDOM.

```html
<script type="module" src="/livingdom.js"></script>
<living-dom edition="daily"></living-dom>
```

```mermaid
flowchart LR
    A[Host page] --> B[LivingDOM element]
    B --> C[Resolve daily edition]
    C --> D[Load approved HTML in an isolated frame]
```

Start with shared art. A personalized embed would need separate consent and a site-specific identity. Keep the visitor’s history on LivingDOM private.

## 2. Let application state drive generation

Imagine a weather site whose artwork changes when the forecast changes. The page supplies an empty element. Its JavaScript sets the prompt whenever the application commits a new forecast.

```html
<script type="module" src="/livingdom.js"></script>
<living-dom id="sky" mode="reactive"></living-dom>
```

```js
await customElements.whenDefined("living-dom");
const sky = document.querySelector("#sky");

function onForecastChanged({ city, conditions }) {
  sky.prompt = `Imagine ${city} through the motion of ${conditions}.`;
}
```

In React, the same value could come from `useState`. An effect would assign it to the element through a ref when the value changes.

```mermaid
sequenceDiagram
    participant App as App state
    participant UI as Browser element
    participant API as Generation service
    participant AI as Gemini
    App->>UI: Set prompt from current state
    UI->>API: Submit settled value and request ID
    alt Approved version cached
        API-->>UI: Return display grant
    else New input
        API->>AI: Generate with approved context
        AI-->>API: HTML and short note
        API->>API: Validate before publication
        API-->>UI: Return grant when ready
    end
    UI->>UI: Display only if request is still current
```

- **When to run.** Wait for a nonempty value. Collapse rapid changes, ignore repeats and keep the current artwork visible. If rain finishes after sunshine, discard the rain response.
- **What to cache.** Scope results by site, audience, policy revision and a digest of the settled prompt and permitted context. Bound versions and spending per site. The daily website keeps its own cache policy.
- **Where Gemini runs.** A direct browser-to-Gemini call is worth comparing for a local prototype. For a public embed, let the browser trigger a server request. Keep provider keys off the page, enforce quotas and pass generated code through the [validator](validator.md). Never send raw cookies or inject returned HTML into the host DOM.

**First experiment** — Compare a daily embed with a forecast-driven one. Measure time to first artwork, calls per session and whether visitors find mid-session changes disruptive.
