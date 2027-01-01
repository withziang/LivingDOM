// @ts-check
const stage = document.querySelector('#stage')
const button = document.querySelector('button')
const statusLine = document.querySelector('p')
const dateLine = document.querySelector('time')
const motion = matchMedia('(prefers-reduced-motion: reduce)')
let session = 0

let cleanup = () => {}
function stop() {
  cleanup()
  ++session
  stage.querySelector('iframe')?.remove()
  button.textContent = 'Play'
  statusLine.textContent = 'Still edition'
}

async function play() {
  const current = ++session
  button.textContent = 'Stop'
  statusLine.textContent = 'Preparing today’s edition…'
  try {
    for (let i = 0; i < 100; i++) {
      const response = await fetch('/v1/components/tide/resolve', {method: 'POST'})
      if (!response.ok) throw Error()
      const {version, day, status} = await response.json()
      if (session !== current) return
      dateLine.textContent = day + ' · UTC'
      if (version) {
        const frame = document.createElement('iframe')
        frame.title = 'Tidal Studies, interactive waves'
        frame.setAttribute('sandbox', 'allow-scripts')
        frame.src = 'http://127.0.0.1:8001/art/' + version
        frame.style.opacity = '0'
        const timeout = setTimeout(() => {
          if (current !== session) return
          stop()
          statusLine.textContent = 'Still edition · Could not load motion'
        }, 10000)
        /** @param {MessageEvent} event */
        function painted(event) {
          if (event.source !== frame.contentWindow || event.data !== 'painted' || current !== session) return
          cleanup()
          frame.style.opacity = '1'
          statusLine.textContent = 'Move across the water to shape the waves'
        }
        cleanup = () => {
          clearTimeout(timeout)
          removeEventListener('message', painted)
        }
        addEventListener('message', painted)
        stage.append(frame)
        return
      }
      if (status === 'failed') throw Error()
      await new Promise(resolve => setTimeout(resolve, Math.min(5000, 300 * 1.4 ** i)))
    }
    throw Error()
  } catch {
    if (current !== session) return
    stop()
    statusLine.textContent = 'Still edition · Motion unavailable'
  }
}

button.hidden = false
button.onclick = () => button.textContent === 'Stop' ? stop() : play()
motion.onchange = () => { if (motion.matches) stop() }
if (motion.matches) stop()
else play()
