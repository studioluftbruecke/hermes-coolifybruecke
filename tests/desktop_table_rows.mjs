// node desktop_table_rows.mjs <case>: one case per process (the page keeps module state).
// Mounts the real desktop/plugin.js on desktop_page_harness.mjs and prints one line
// RESULT {"ok": bool, ...details}. The Python test runs every case and asserts ok.
// Covers alternating zebra row striping and hover highlight styling across every tabular row list
// in Coolifybrücke (Apps, Services & Databases, Pipelines, Deployments, History, Quick actions,
// and Bulk confirm) plus stylesheet registration/disposal.
import fs from 'node:fs'
import * as h from './harness.mjs'
import plugin from './plugin.mjs'

// What GET /actions answers: actions.catalog(), written here by the Python test.
const CATALOG = JSON.parse(fs.readFileSync(new URL('./actions.json', import.meta.url), 'utf8'))
const iso = ago => new Date(Date.now() - ago).toISOString()

const FIX = {
  setup: { ok: true, configured: true, steps: [] },
  capabilities: {
    ok: true, checked_at: iso(1000), instance: { url: 'https://coolify.example.test', reachable: true, coolify_version: '4.7.6' },
    tokens: [{ role: 'api', scope: 'team-wide', status: 'ok', rights: ['read', 'deploy'], setting: 'COOLIFYBRUECKE_TOKEN', fingerprint: 'abcd1234', sees: {} }],
    protected: { environments: ['production'], agent_allowed: false }, available: [], not_available: [], warnings: [], setup: { line: 'Ready', tone: 'good' }
  },
  actions: {
    ok: true,
    actions: CATALOG,
    action_token: { role: 'api', setting: 'COOLIFYBRUECKE_TOKEN', deploy: true }
  }
}

const server = (uuid, name) => ({ uuid, name, reachable: true, usable: true, metrics_enabled: false, metrics: null })
const res = (uuid, name, kind, environment, extra) => ({
  uuid, name, kind, project: 'Demo', environment, status: 'running:healthy', servers: ['node-1'], ...(extra || {})
})
const good = { state: 'ok', last_good: { commit: 'abc1234def56', created_at: iso(90000), finished_at: iso(60000) } }

function makeFakeDocument() {
  const headChildren = []
  const makeEl = tag => {
    const attrs = new Map()
    const node = {
      tagName: tag.toUpperCase(),
      textContent: '',
      setAttribute: (k, v) => attrs.set(k, String(v)),
      getAttribute: k => (attrs.has(k) ? attrs.get(k) : null),
      remove() {
        const i = headChildren.indexOf(node)
        if (i >= 0) headChildren.splice(i, 1)
      }
    }
    return node
  }
  return {
    head: {
      children: headChildren,
      appendChild: node => { headChildren.push(node); return node },
      querySelector: sel => {
        const m = sel.match(/^style\[data-plugin="([^"]+)"\]$/)
        if (!m) return null
        return headChildren.find(n => n.tagName === 'STYLE' && n.getAttribute('data-plugin') === m[1]) || null
      }
    },
    createElement: makeEl
  }
}

function boot(opts) {
  const snapshot = {
    ok: true, taken_at: iso(2000),
    servers: opts.servers || [server('srv1', 'node-1')],
    resources: opts.resources || [],
    fleet: opts.fleet || {},
    deployments: { running: opts.running || [] },
    summary: opts.summary || [],
    attention: opts.attention || [],
    latest_deployments: opts.latest_deployments || []
  }
  const widgets = opts.widgets || [{ id: 'apps', type: 'resources', size: 'l', props: { row_actions: ['deploy', 'restart', 'stop', 'start'], pairs: opts.pairs !== false } }]
  const layout = { ok: true, layout: { version: 1, updated_by: 'pane', widgets }, widget_types: [], presets: [] }
  const contributions = []
  const disposers = []
  const ctx = {
    rest: async (path, init) => {
      const method = (init && init.method) || 'GET'
      const p = path.split('?')[0]
      if (p === '/setup') return FIX.setup
      if (p === '/capabilities') return FIX.capabilities
      if (p === '/snapshot') return snapshot
      if (p === '/actions' && method === 'GET') return FIX.actions
      if (p === '/actions' && method === 'POST') {
        const body = init && init.body || {}
        const r = (opts.resources || []).find(x => x.uuid === body.target) || { uuid: body.target, name: body.target, environment: 'staging', kind: 'application' }
        return { ok: true, kind: body.kind, label: 'Deploy', confirm_text: 'deploy ' + r.name, target: { uuid: r.uuid, name: r.name, environment: r.environment, server: 'node-1', kind: r.kind } }
      }
      if (p === '/layout' && path.includes('availability')) return { ok: true, availability: [] }
      if (p === '/layout') return layout
      if (p === '/alerts') return { ok: true, on: false }
      if (p === '/notes') return { ok: true, text: '', entries: 0 }
      if (/^\/resources\/[^/]+\/deployments$/.test(p)) return { ok: true, deployments: opts.history || [] }
      return { ok: false, error: 'no fixture for ' + p }
    },
    storage: { get: (k, f) => f, set: () => {}, remove: () => {} },
    register: c => (contributions.push(c), () => {}),
    registerSettingsPage: c => (contributions.push({ ...c, area: 'settings' }), () => {}),
    onDispose: fn => disposers.push(fn)
  }
  plugin.register(ctx)
  if (!opts.skipMount) {
    const page = contributions.find(c => c.id === 'page')
    h.mount(h.jsx('div', { children: [h.jsx('section', { children: page.render() })] }))
  }
  return { ctx, disposers }
}

const classes = n => String((n && n.props && n.props.className) || '').split(/\s+/).filter(Boolean)
const rowInfo = nodes => nodes.map(n => ({
  stripe: n.props['data-cc-row'] || null,
  hasRow: classes(n).includes('cc-row'),
  hasAlt: classes(n).includes('cc-row-alt')
}))
const alternates = list => list.length > 0 && list.every((r, i) => (
  r.hasRow === true &&
  r.stripe === (i % 2 === 1 ? 'odd' : 'even') &&
  r.hasAlt === (i % 2 === 1)
))

// Headings and rows in page order, with the line above each: the look a user takes for "belongs to".
const outline = () => h.all(n => n.props.role === 'heading' || n.props['data-cc-row'] !== undefined).map(n => ({
  heading: n.props.role === 'heading' ? h.text(n) : null,
  level: n.props['aria-level'],
  title: n.props.title,
  lineAbove: Boolean(n.props.style.borderTop),
  spaceAbove: n.props.style.marginTop || 0,
  uuid: n.props['data-cc-app'] || n.props['data-cc-pair']
}))

const cases = {
  async group_headers() {
    boot({
      resources: [
        res('d1', 'docs', 'application', 'development'), res('s1', 'api', 'application', 'staging'), res('s2', 'web', 'application', 'staging'),
        res('p1', 'web-live', 'application', 'production'), res('v1', 'wiki', 'service', 'staging'), res('v2', 'pg', 'database', 'staging')
      ]
    })
    await h.settle()
    const seen = outline()
    const heads = seen.filter(n => n.heading)
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b)
    const ok = same(heads.map(n => n.heading), ['production · protected · 1 app', 'development · 1 app', 'staging · 2 apps', 'Services and databases · 2 resources']) &&
      same(heads.map(n => n.title), ['Coolify environment: production (1 app, protected)', 'Coolify environment: development (1 app)', 'Coolify environment: staging (2 apps)', 'Coolify services and databases (2 resources)']) &&
      same(heads.map(n => n.lineAbove), [false, true, true, true]) && heads.slice(1).every(n => n.spaceAbove >= 8) && heads.every(n => n.level === 3) &&
      seen.every((n, i) => n.heading || n.lineAbove === !seen[i - 1].heading)
    return { ok, seen }
  },
  async pipelines_header() {
    const pair = { git_repository: 'acme/shop' }
    boot({
      resources: [res('a1', 'shop-s', 'application', 'staging', pair), res('a2', 'shop', 'application', 'production', pair)],
      fleet: { a1: good, a2: good }
    })
    await h.settle()
    const seen = outline()
    const ok = seen[0].heading === 'Pipelines · 1 repository' && !seen[0].lineAbove && seen[1].uuid === 'a1,a2' && !seen[1].lineAbove &&
      seen[2].heading === 'production · protected · 1 app' && seen[2].lineAbove
    return { ok, seen }
  },
  sheet_registered_and_disposed() {
    const doc = makeFakeDocument()
    globalThis.document = doc
    const first = boot({ skipMount: true })
    const nodesAfterFirst = doc.head.children.filter(n => n.tagName === 'STYLE' && n.getAttribute('data-plugin') === 'coolifybruecke')
    const css = nodesAfterFirst[0] ? nodesAfterFirst[0].textContent : ''
    // Second register replaces stale style node instead of duplicating it.
    const second = boot({ skipMount: true })
    const nodesAfterSecond = doc.head.children.filter(n => n.tagName === 'STYLE' && n.getAttribute('data-plugin') === 'coolifybruecke')
    // Extract stripe and hover mix percentages; hover must be stronger than stripe and both theme-safe.
    const stripeMatch = css.match(/\.cc-row\.cc-row-alt\{[^}]*background-color:color-mix\(in srgb,\s*var\(--ui-text-primary\)\s*([0-9.]+)%,\s*transparent\)/)
    const hoverMatch = css.match(/\.cc-row:hover[^{]*\{[^}]*background-color:color-mix\(in srgb,\s*var\(--ui-text-primary\)\s*([0-9.]+)%,\s*transparent\)/)
    const noHardcodedHex = !/#[0-9a-f]{3,8}\b/i.test(css) && !/rgba?\(/i.test(css)
    const nestedGuard = css.includes(':not(:has(.cc-row:hover))')
    const stripePct = stripeMatch ? Number(stripeMatch[1]) : null
    const hoverPct = hoverMatch ? Number(hoverMatch[1]) : null
    for (const fn of second.disposers) fn()
    const nodesAfterDispose = doc.head.children.filter(n => n.tagName === 'STYLE' && n.getAttribute('data-plugin') === 'coolifybruecke')
    const ok = nodesAfterFirst.length === 1 && nodesAfterSecond.length === 1 && nodesAfterDispose.length === 0 &&
      stripePct !== null && hoverPct !== null && stripePct > 0 && stripePct <= 6 && hoverPct > stripePct &&
      noHardcodedHex && nestedGuard
    return Promise.resolve({ ok, firstCount: nodesAfterFirst.length, secondCount: nodesAfterSecond.length, afterDispose: nodesAfterDispose.length, stripePct, hoverPct, noHardcodedHex, nestedGuard, css })
  },

  apps_and_services_databases_striping() {
    boot({
      pairs: false,
      resources: [
        res('p1', 'alpha-prod', 'application', 'production'),
        res('p2', 'beta-prod', 'application', 'production'),
        res('p3', 'gamma-prod', 'application', 'production'),
        res('s1', 'alpha-stag', 'application', 'staging'),
        res('s2', 'beta-stag', 'application', 'staging'),
        res('svc1', 'cache-svc', 'service', 'production'),
        res('db1', 'main-db', 'database', 'production'),
        res('svc2', 'worker-svc', 'service', 'staging')
      ]
    })
    return h.settle().then(() => {
      const byId = id => h.all(n => n.type === 'div' && n.props['data-cc-app'] === id)[0]
      const prod = rowInfo(['p1', 'p2', 'p3'].map(byId))
      const stag = rowInfo(['s1', 's2'].map(byId))
      const others = rowInfo(['svc1', 'db1', 'svc2'].map(byId))
      // Group headers must not receive row striping classes.
      const headers = h.all(n => n.type === 'div' && n.children.length === 1 && typeof n.children[0] === 'string' && /^(production|staging|Services and databases)/.test(n.children[0]))
      const headersClean = headers.length === 3 && headers.every(n => !classes(n).includes('cc-row') && !n.props['data-cc-row'])
      // Status dots and action buttons remain intact on striped rows.
      const p2 = byId('p2')
      const dotOk = h.all(n => n.props['data-dot'] !== undefined, [p2])[0]?.props['data-tone'] === 'good'
      const toneBtns = h.all(n => n.type === 'button' && n.props['data-cc-tone'], [p2]).map(n => n.props['data-cc-tone'])
      const buttonsOk = toneBtns.includes('accent') && toneBtns.includes('red')
      const ok = alternates(prod) && alternates(stag) && alternates(others) && headersClean && dotOk && buttonsOk
      return { ok, prod, stag, others, headersClean, dotOk, toneBtns }
    })
  },

  apps_striping_reindexes_on_filter() {
    boot({
      pairs: false,
      servers: [server('srv1', 'node-1'), server('srv2', 'node-10')],
      resources: [
        res('a1', 'aaa', 'application', 'production', { servers: ['node-1'] }),
        res('a2', 'bbb', 'application', 'production', { servers: ['node-10'] }),
        res('a3', 'ccc', 'application', 'production', { servers: ['node-1'] }),
        res('a4', 'ddd', 'application', 'production', { servers: ['node-10'] })
      ]
    })
    return h.settle().then(async () => {
      const allRows = () => rowInfo(h.all(n => n.type === 'div' && n.props['data-cc-app']))
      const before = allRows()
      const sw = h.all(n => n.props['data-cc-server-switch'] !== undefined)[0]
      const btn = h.all(n => n.type === 'button' && h.text(n).trim() === 'node-1', [sw])[0]
      h.click(btn)
      await h.settle()
      const after = allRows()
      const ok = before.length === 4 && alternates(before) && after.length === 2 && alternates(after)
      return { ok, before, after }
    })
  },

  deployments_table_striping() {
    const apps = [res('a1', 'web', 'application', 'production'), res('a2', 'api', 'application', 'staging')]
    boot({
      resources: apps,
      fleet: { a1: good, a2: good },
      widgets: [{ id: 'deploys', type: 'deployments', size: 'l', props: { limit: 8 } }],
      latest_deployments: [
        { uuid: 'd1', resource_uuid: 'a1', resource_name: 'web', environment: 'production', status: 'finished', commit: '1111111aaaaa', created_at: iso(60000), finished_at: iso(30000) },
        { uuid: 'd2', resource_uuid: 'a2', resource_name: 'api', environment: 'staging', status: 'failed', commit: '2222222bbbbb', created_at: iso(120000), finished_at: iso(90000) },
        { uuid: 'd3', resource_uuid: 'a1', resource_name: 'web', environment: 'production', status: 'in_progress', commit: '3333333ccccc', created_at: iso(15000) },
        { uuid: 'd4', resource_uuid: 'a2', resource_name: 'api', environment: 'staging', status: 'failed', superseded: true, commit: '4444444ddddd', created_at: iso(240000), finished_at: iso(200000) }
      ]
    })
    return h.settle().then(() => {
      const nodes = h.all(n => n.type === 'div' && n.props['data-cc-deploy'])
      const rows = rowInfo(nodes)
      const supersededOpacity = nodes[3] && nodes[3].props.style && nodes[3].props.style.opacity
      const ok = nodes.length === 4 && alternates(rows) && supersededOpacity === 0.55
      return { ok, rows, supersededOpacity }
    })
  },

  pipelines_table_striping() {
    const pairApps = [
      res('p1s', 'shop-s', 'application', 'staging', { git_repository: 'acme/shop' }),
      res('p1p', 'shop-p', 'application', 'production', { git_repository: 'acme/shop' }),
      res('p2s', 'blog-s', 'application', 'staging', { git_repository: 'acme/blog' }),
      res('p2p', 'blog-p', 'application', 'production', { git_repository: 'acme/blog' }),
      res('p3s', 'docs-s', 'application', 'staging', { git_repository: 'acme/docs' }),
      res('p3p', 'docs-p', 'application', 'production', { git_repository: 'acme/docs' })
    ]
    const fleet = Object.fromEntries(pairApps.map(r => [r.uuid, good]))
    boot({ resources: pairApps, fleet, pairs: true })
    return h.settle().then(() => {
      const nodes = h.all(n => n.type === 'div' && n.props['data-cc-pair'])
      const rows = rowInfo(nodes)
      const ok = nodes.length === 3 && alternates(rows)
      return { ok, rows }
    })
  },

  history_rows_striping() {
    boot({
      pairs: false,
      resources: [res('a1', 'web', 'application', 'production')],
      history: [
        { uuid: 'h1', status: 'finished', commit: 'aaa111111111', commit_message: 'first', created_at: iso(60000), finished_at: iso(30000) },
        { uuid: 'h2', status: 'failed', commit: 'bbb222222222', commit_message: 'second', created_at: iso(120000), finished_at: iso(90000) },
        { uuid: 'h3', status: 'finished', commit: 'ccc333333333', commit_message: 'third', created_at: iso(180000), finished_at: iso(150000) },
        { uuid: 'h4', status: 'finished', commit: 'ddd444444444', commit_message: 'fourth', created_at: iso(240000), finished_at: iso(210000) }
      ]
    })
    return h.settle().then(async () => {
      const row = h.all(n => n.type === 'div' && n.props['data-cc-app'] === 'a1')[0]
      const toggle = h.all(n => n.type === 'button' && 'aria-expanded' in n.props, [row])[0]
      h.click(toggle)
      await h.settle()
      const nodes = h.all(n => n.type === 'div' && n.props['data-cc-history'], [row])
      const rows = rowInfo(nodes)
      const ok = nodes.length === 4 && alternates(rows)
      return { ok, rows }
    })
  },

  quick_actions_striping() {
    const apps = [
      res('a1', 'web', 'application', 'production'),
      res('a2', 'api', 'application', 'staging'),
      res('a3', 'worker', 'application', 'staging')
    ]
    boot({
      resources: apps,
      widgets: [{
        id: 'qa', type: 'quick_actions', size: 'm',
        props: {
          buttons: [
            { kind: 'deploy', target: 'a1' },
            { kind: 'restart', target: 'a2' },
            { kind: 'stop', target: 'a3' }
          ]
        }
      }]
    })
    return h.settle().then(() => {
      const nodes = h.all(n => n.type === 'div' && n.props['data-cc-quick-action'] !== undefined)
      const rows = rowInfo(nodes)
      const ok = nodes.length === 3 && alternates(rows)
      return { ok, rows }
    })
  },

  bulk_confirm_striping() {
    const apps = [
      res('a1', 'web', 'application', 'staging'),
      res('a2', 'api', 'application', 'staging'),
      res('a3', 'worker', 'application', 'staging')
    ]
    boot({
      resources: apps,
      widgets: [{ id: 'summary', type: 'summary', size: 'l', props: {} }],
      summary: [{ signal: 'env_changed', label: 'env changed', count: 3, severity: 'warn' }],
      attention: apps.map(r => ({ signal: 'env_changed', resource_uuid: r.uuid, severity: 'warn', label: 'env changed' }))
    })
    return h.settle().then(async () => {
      const btn = h.buttons(/Redeploy 3 apps/)[0]
      h.click(btn)
      await h.settle()
      const nodes = h.all(n => n.type === 'div' && n.props['data-cc-bulk-row'])
      const rows = rowInfo(nodes)
      const ok = Boolean(btn) && nodes.length === 3 && alternates(rows)
      return { ok, btn: Boolean(btn), rows }
    })
  }
}

const wanted = process.argv[2]
if (!cases[wanted]) {
  console.error('no case ' + wanted)
  process.exit(1)
}
cases[wanted]().then(value => {
  console.log('RESULT ' + JSON.stringify(value))
}, error => {
  console.error(error && error.stack || error)
  process.exit(1)
})
