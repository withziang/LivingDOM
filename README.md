# LivingDOM

A personalized art website, html generated on the fly and cached for the day.

*LivingDOM is developed and documented with AI assistance.*

Think like a senior software eng they say, i wonder how much human decision can make a difference from xQc mega swarm

[Requirements](docs/requirements.md) · [System design](docs/system-design.md)

## Run the first shared edition locally

Use Python 3.11+ from the repository root. The demo uses only the standard library.

```sh
python3 server.py
```

Visit **http://127.0.0.1:8000**. Use this exact address because the origin checks
and sandbox expect it. Port 8001 serves the art. If the frame fails to signal its first paint within
three seconds, the local demo retries the exact trusted template on port 8000
with sandboxing still enforced. Remove this fallback before allowing any
model-generated HTML. Move the pointer over the waves.
Stop unloads the frame. Reduced motion starts with a still image.

The first visit each UTC day queues one shared **Tidal Studies** edition. A Python
worker generates a seeded variation of a trusted canvas template, checks the
exact bytes and writes a digest-addressed HTML file. SQLite holds the current
pointer and job state in `.data/`. Reload or restart to replay the same file.
The animation itself is interactive, so frames may differ. To queue a replacement
from a second terminal, run `python3 server.py --replace` and reload after a few
seconds. The previous version stays available until publication succeeds.

## Tests

With both ports free, run `python3 -m unittest discover -s tests -v`. This includes
a process restart, competing requests, corruption, lease expiry, retry limits
and UTC rollover. For the optional browser smoke test, start the demo and run
these commands in a separate terminal with a virtual environment active.

```sh
python3 -m pip install playwright
python3 -m playwright install chromium
python3 tests/browser.py
```

The browser test still needs verification in an environment with Chromium.

## Scope

This is a local M1 development slice. It uses a single host, SQLite, local files
and plain browser JavaScript. The documented distributed architecture remains
the target. No Gemini calls, personal profiles, scheduled prewarming, automated
storage cleanup or Firecracker validation yet. The local validator accepts only
the bundled template with a numeric seed. Keep it on loopback. Never feed
arbitrary generated scripts into this demo or treat the first-paint message
as security approval. The next step is a separate candidate generation and
isolated validation pipeline before any model output can be published.
