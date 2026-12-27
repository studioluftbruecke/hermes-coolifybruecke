// node desktop_diagnosis.mjs <case>: one case per process (the page keeps module state).
// Mounts the real desktop/plugin.js, clicks Diagnose on a failed deploy and answers POST /diagnose
// with answers.json, which test_desktop_diagnosis.py records from the plugin's own route. Prints
// one line RESULT {text, retry, paste, sent, after}: what the page says, whether it offers another
// try and the paste box, and what a click on "Try again" sends and shows.
import fs from 'node:fs'
import * as h from './harness.mjs'
import plugin from './plugin.mjs'

const ANSWERS = JSON.parse(fs.readFileSync(new URL('./answers.json', import.meta.url), 'utf8'))
const now = new Date().toISOString()
const DEPLOY = { uuid: 'dep-failed-1', resource_uuid: 'app-shop', resource_name: 'shop', environment: 'staging', status: 'failed', created_at: now }

const GET = {
  '/setup': { ok: true, configured: true, steps: [] },
  '/capabilities': { ok: true, checked_at: now, instance: { url: 'https://coolify.example.test', reachable: true }, tokens: [], protected: { environments: [] }, available: [], not_available: [], warnings: [], setup: { line: 'Ready', tone: 'good' } },
  '/snapshot': { ok: true, taken_at: now, servers: [], resources: [], fleet: {}, deployments: { running: [] }, summary: [], attention: [], latest_deployments: [DEPLOY] },
  '/actions': { ok: true, actions: [], action_token: { role: 'single', deploy: true } },
  '/layout': { ok: true, layout: { version: 1, updated_by: 'pane', widgets: [{ id: 'deploys', type: 'deployments', size: 'l', props: {} }] }, widget_types: [], presets: [] },
  '/alerts': { ok: true, on: false },
  '/notes': { ok: true, text: '', entries: 0 }
}

const sent = []
let answer = ANSWERS[process.argv[2]]
const contributions = []
plugin.register({
  rest: async (path, init) => {
    if (path !== '/diagnose') return GET[path.split('?')[0]]
    sent.push(init.body)
    if (answer.status >= 400) throw Object.assign(new Error(answer.body.message), { status: answer.status, body: answer.body })
    return answer.body
  },
  storage: { get: (k, f) => f, set: () => {}, remove: () => {} },
  register: c => (contributions.push(c), () => {}),
  registerSettingsPage: () => () => {}
})
h.mount(contributions.find(c => c.id === 'page').render())
await h.settle()

const row = () => h.all(n => n.props['data-cc-deploy'] === DEPLOY.uuid)[0]
const button = label => h.all(n => n.type === 'button' && h.text(n).trim() === label, [row()])[0]
h.click(button('Diagnose'))
await h.settle()
const out = { text: h.text(row()), retry: Boolean(button('Try again')), paste: h.all(n => n.type === 'textarea', [row()]).length === 1 }
if (out.retry) {
  answer = ANSWERS.readable
  h.click(button('Try again'))
  await h.settle()
  out.after = h.text(row())
}
out.sent = sent
process.stdout.write('\nRESULT ' + JSON.stringify(out) + '\n')
