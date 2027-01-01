// Exercise the gallery's timeout and message handling without a browser.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'

let frame, timer, message
const nodes = {
  '#stage': { append(f) { frame = f }, querySelector() { return frame } },
  button: {}, p: {}, time: {}
}
const context = {
  document: {
    querySelector: key => nodes[key],
    createElement: () => ({
      style: {}, contentWindow: {}, remove() { frame = null },
      setAttribute(key, value) { this[key] = value }
    })
  },
  matchMedia: () => ({matches: true}),
  AbortSignal,
  fetch: async () => ({ok: true, json: async () => ({version: 'abc', status: 'ready'})}),
  setTimeout(fn) { timer = fn },
  clearTimeout() { timer = null },
  addEventListener(_, fn) { message = fn },
  removeEventListener() { message = null }
}
runInNewContext(readFileSync('web/app.js', 'utf8'), context)
await nodes.button.onclick()
assert.equal(frame.src, 'http://127.0.0.1:8001/art/abc')
const oldWindow = frame.contentWindow
timer()
assert.equal(frame.src, '/trusted-demo/abc')
assert.equal(frame.sandbox, 'allow-scripts')
message({source: oldWindow, data: 'painted'})
assert.equal(frame.style.opacity, '0')
message({source: frame.contentWindow, data: 'painted'})
assert.equal(frame.style.opacity, '1')
assert.equal(timer, null)
nodes.button.onclick()
assert.equal(frame, null)
await nodes.button.onclick()
timer()
timer()
assert.equal(frame, null)
assert.equal(nodes.button.textContent, 'Play')
console.log('Playback fallback, stale messages and retry passed')
