// @ts-check
const stage = document.querySelector('#stage')
const button = document.querySelector('button')
const statusLine = document.querySelector('p')
const dateLine = document.querySelector('time')
const motion = matchMedia('(prefers-reduced-motion: reduce)')
let session = 0

let cleanup = () => {}
function stopPlayback() {
  cleanup()
  ++session
  stage.querySelector('iframe')?.remove()
  button.textContent = 'Play'
  statusLine.textContent = 'Still edition'
}

function loadArtwork(version, current, fallback = false) {
  const frame = document.createElement('iframe')
  frame.title = 'Tidal Studies, interactive waves'
  frame.setAttribute('sandbox', 'allow-scripts')
  frame.style.opacity = '0'
  const base = fallback ? '/trusted-demo/' : 'http://127.0.0.1:8001/art/'
  frame.src = base + encodeURIComponent(version)
  statusLine.textContent = fallback ? 'Retrying local artwork…' : 'Loading artwork…'

  function painted(event) {
    if (event.source !== frame.contentWindow || event.data !== 'painted' || current !== session) return
    cleanup()
    frame.style.opacity = '1'
    statusLine.textContent = 'Move across the water to shape the waves'
  }
  const timeout = setTimeout(() => {
    if (current !== session) return
    if (!fallback) {
      cleanup()
      frame.remove()
      loadArtwork(version, current, true)
      return
    }
    stopPlayback()
    statusLine.textContent = 'Could not display artwork · Press Play to retry'
  }, fallback ? 7000 : 3000)
  cleanup = () => {
    clearTimeout(timeout)
    removeEventListener('message', painted)
  }
  addEventListener('message', painted)
  stage.append(frame)
}

async function play() {
  const current = ++session
  button.textContent = 'Stop'
  statusLine.textContent = 'Preparing today’s edition…'
  try {
    for (let i = 0; i < 100; i++) {
      const response = await fetch('/v1/components/tide/resolve', {
        method: 'POST', signal: AbortSignal.timeout(10000)
      })
      if (!response.ok) throw Error()
      const {version, day, status} = await response.json()
      if (session !== current) return
      dateLine.textContent = day + ' · UTC'
      if (version) {
        loadArtwork(version, current)
        return
      }
      if (status === 'failed') throw Error('Generation failed')
      statusLine.textContent = status === 'queued' ? 'Waiting for the artwork worker…' : 'Creating the waves…'
      await new Promise(resolve => setTimeout(resolve, Math.min(5000, 300 * 1.4 ** i)))
    }
    throw Error()
  } catch (error) {
    if (current !== session) return
    console.error('Edition resolution failed', error)
    stopPlayback()
    statusLine.textContent = 'Edition unavailable · Press Play to retry'
  }
}

button.hidden = false
button.onclick = () => button.textContent === 'Stop' ? stopPlayback() : play()
motion.onchange = () => { if (motion.matches) stopPlayback() }
if (motion.matches) stopPlayback()
else play()
