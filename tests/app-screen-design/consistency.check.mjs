import { after, before, describe, test } from 'node:test'
import assert from 'node:assert/strict'
import { execFile } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { promisify } from 'node:util'

import { consistency, loadPlaywright, styleFallbacks, styleFonts, styleTokens } from '../../skills/app-screen-design/scripts/audit.mjs'

// Run with: PW_DIR=<dir with playwright> node --test tests/app-screen-design/*.check.mjs

const LEDGER = styleTokens('achromatic-ledger')
const BASE = '<style>body{margin:0;font:14px sans-serif;background:#f8f8f8;color:#0a0a0a} .card{background:#ffffff;border:1px solid #e6e6e6;padding:24px;margin:24px} .muted{color:#6b6b6b}</style>'

let browser
before(async () => {
  browser = await loadPlaywright().chromium.launch({ executablePath: process.env.CHROMIUM_PATH || undefined })
})
after(() => browser?.close())

async function check(body, opts = {}) {
  const page = await browser.newPage({ viewport: { width: 1200, height: 800 } })
  try {
    await page.setContent(BASE + body)
    return await consistency(page, opts)
  } finally {
    await page.close()
  }
}
const ledger = (body, opts = {}) => check(body, { tokens: LEDGER, fonts: ['Arial'], ...opts })
const only = (report, name) => report.findings.filter((f) => f.check === name)
const checks = (report) => report.findings.map((f) => f.check)

describe('colours', () => {
  test('a page drawn only from the style tokens has no findings', async () => {
    const report = await ledger('<main class="card"><h1>Payouts</h1><p class="muted">Next payout on the 28th</p><button style="background:#1d1f20;color:#ffffff;border:0">Pay out</button></main>')
    assert.deepEqual(report.findings, [])
  })

  test('a colour off the tokens is reported with the nearest token', async () => {
    const [finding] = only(await ledger('<main class="card"><p style="color:#333333">Next payout on the 28th</p></main>'), 'colour-off-token')
    assert.equal(finding.measured.hex, '#333333')
    assert.equal(finding.measured.role, 'text')
    assert.equal(finding.measured.value, '#3d3d3d')
  })

  test('accent-soft left unset is accent at 12% over surface, so its fill is on the tokens', async () => {
    const report = await ledger('<main class="card"><span style="background:#e3e3e3">Paid</span></main>')
    assert.deepEqual(only(report, 'colour-off-token'), [])
  })

  test('without tokens, two near-identical text colours are drift, and a surface one tone step from the ground is not', async () => {
    const [finding, ...rest] = only(await check('<main class="card"><p style="color:#6b6b6b">a</p><p style="color:#6b6b6b">b</p><p style="color:#6e6e6e">c</p><p style="color:#5f6368">d</p></main>'), 'colour-drift')
    assert.deepEqual(finding.measured.hex, ['#6b6b6b', '#6e6e6e'])
    assert.deepEqual(rest, [])
  })

  test('a 3-digit hex token matches its 6-digit colour', async () => {
    const report = await check('<main class="card"><button style="background:#aa55ff;color:#ffffff;border:0">Go</button></main>', { tokens: { accent: '#a5f' } })
    assert.deepEqual(only(report, 'template-violet'), [])
  })

  test('gradient stops are counted in the census', async () => {
    const report = await check('<main class="card"><div style="height:20px;background:linear-gradient(#ffffff,#1d5fbf)"></div></main>')
    assert.deepEqual(report.colours.gradient.map((c) => c.hex).sort(), ['#1d5fbf', '#ffffff'])
  })

  test('a line icon has no fill colour', async () => {
    const report = await ledger('<main class="card"><svg width="16" height="16"><line x1="0" y1="8" x2="16" y2="8" stroke="#0a0a0a"/></svg></main>')
    assert.deepEqual(report.colours.icon.map((c) => c.hex), ['#0a0a0a'])
  })

  test('a violet within ΔE 2 of a token is the token', async () => {
    const report = await check('<main class="card"><button style="background:#6366f1;opacity:.99;color:#fff;border:0">Go</button></main>', { tokens: 'accent: #6366f1' })
    assert.deepEqual(only(report, 'template-violet'), [])
  })

  test('a violet icon is reported, and a violet chart mark is counted, not reported', async () => {
    const report = await check('<main class="card"><svg width="16" height="16"><path d="M0 0h16v16H0z" fill="#8b5cf6"/></svg></main>')
    assert.equal(only(report, 'template-violet').length, 1)
  })

  test('an element with a violet fill and border counts once', async () => {
    const report = await check('<main class="card"><button style="background:#6366f1;border:2px solid #6366f1;color:#fff">Go</button></main>')
    assert.equal(only(report, 'template-violet')[0].measured.count, 1)
  })

  test('one translucent border over two surfaces is not drift', async () => {
    const report = await check('<main><div class="card" style="border-color:rgba(0,0,0,.1)">a</div><div style="background:#f0f0f0;border:1px solid rgba(0,0,0,.1)">b</div></main>')
    assert.deepEqual(only(report, 'colour-drift'), [])
  })

  test('colour tokens may be any opaque CSS colour; a translucent or unreadable one is listed as unused', async () => {
    const page = '<main class="card"><button style="background:#6366f1;color:#fff">Go</button><i style="display:block;height:8px;background:#8b5cf6"></i></main>'
    assert.deepEqual(only(await check(page, { tokens: 'accent: rgb(99 102 241)\nchart-1: #8b5cf6ff' }), 'template-violet'), [])
    const report = await check(page, { tokens: { accent: 'oklch(bad)', scrim: 'rgba(0,0,0,.4)', surface: '#ffffff' } })
    assert.deepEqual(report.meta.unusedTokens.map((t) => [t.name, t.reason]), [['accent', 'no CSS colour'], ['scrim', 'translucent']])
  })

  test('a violet chart mark is counted, not reported', async () => {
    const report = await check('<main class="card"><svg width="40" height="40"><rect width="40" height="40" fill="#8b5cf6"/></svg></main>')
    assert.deepEqual(only(report, 'template-violet'), [])
    assert.equal(report.colours.mark[0].hex, '#8b5cf6')
  })

  test('a template violet is reported in a fill and in a gradient stop, unless it is a token', async () => {
    const page = '<main class="card"><button style="background:#6366f1;color:#fff">Go</button><div style="height:20px;background:linear-gradient(135deg,#ffffff,#8b5cf6)"></div></main>'
    assert.deepEqual(only(await check(page), 'template-violet').map((f) => f.measured.hex).sort(), ['#6366f1', '#8b5cf6'])
    assert.deepEqual(only(await check(page, { tokens: 'accent: #6366f1  chart-1: #8b5cf6' }), 'template-violet'), [])
  })
})

describe('typefaces', () => {
  test('a family that is not available is reported with what renders instead', async () => {
    const [finding] = only(await ledger('<main class="card"><p style="font-family:\'No Such Face\', Georgia">Orders</p></main>'), 'font-fallback')
    assert.equal(finding.measured.family, 'No Such Face')
    assert.match(finding.message, /Georgia/)
  })

  test('a family outside the style is reported, and a third face is reported', async () => {
    const report = await ledger('<main class="card"><p style="font-family:Arial">Orders</p><p style="font-family:Georgia">Orders</p><code style="font-family:Courier New">ord_81</code></main>')
    assert.deepEqual(only(report, 'font-off-style').map((f) => f.measured.family).sort(), ['Courier New', 'Georgia'])
    assert.equal(only(report, 'font-families')[0].measured.families.length, 3)
  })

  test('a face renamed by a build tool is the style face', async () => {
    const report = await check('<main class="card"><p style="font-family:__GeistSans_3a0388, sans-serif">Orders</p><p style="font-family:\'Geist Variable\'">Orders</p></main>', { fonts: ['Geist'] })
    assert.deepEqual(only(report, 'font-off-style'), [])
  })

  test('a family the style only falls back to is reported as its fallback', async () => {
    const report = await check('<main class="card"><p style="font-family:Inter, system-ui, sans-serif">Orders</p></main>', { fonts: styleFonts('achromatic-ledger'), fallbacks: styleFallbacks('achromatic-ledger') })
    assert.match(only(report, 'font-off-style')[0].message, /fallback, not its face; declare Geist first/)
  })

  test('an icon font is not a typeface', async () => {
    const report = await ledger('<main class="card"><p style="font-family:Georgia">Orders</p><span style="font-family:\'Material Symbols Outlined\'">home</span></main>')
    assert.deepEqual(only(report, 'font-off-style').map((f) => f.measured.family), ['Georgia'])
    assert.deepEqual(only(report, 'font-families'), [])
  })

  test('a browser-default monospace is not off the style', async () => {
    const report = await ledger('<main class="card"><p>Key <code>ord_81</code></p></main>')
    assert.deepEqual(only(report, 'font-off-style'), [])
  })
})

describe('contrast', () => {
  test('small text needs 4.5:1 and text at 24px needs 3:1', async () => {
    const report = await check('<main class="card"><p style="color:#949494">small</p><p style="color:#949494;font-size:24px">large</p></main>')
    const findings = only(report, 'text-contrast')
    assert.equal(findings.length, 1)
    assert.equal(findings[0].measured.count, 1)
    assert.equal(findings[0].measured.ratio, 3.03)
  })

  test('opacity fades an element and its text together over what lies beneath', async () => {
    const [finding] = only(await check('<main class="card"><div style="opacity:.5;background:#000000;color:#ffffff">Paused</div></main>'), 'text-contrast')
    assert.equal(finding.measured.ratio, 3.95)
  })

  test('an unrepeated icon-sized background image, such as a chevron, does not hide the contrast', async () => {
    const chevron = "url(&quot;data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='8' height='8'/%3E&quot;)"
    const report = await check(`<main class="card"><select style="background:#ffffff ${chevron} no-repeat right 8px center / 12px;color:#cccccc"><option>All</option></select></main>`)
    assert.equal(only(report, 'text-contrast').length, 1)
  })

  test('text on a photo, a scrim or a pulse is not measured', async () => {
    const photo = "url(&quot;data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='8' height='8'/%3E&quot;)"
    const report = await ledger(`<style>@keyframes pulse{50%{opacity:.3}}</style><main class="card">
      <div style="background:#ffffff ${photo} no-repeat center / 100% 100%;color:#ffffff;height:60px">Harbour</div>
      <div style="position:relative;height:60px"><div style="position:absolute;inset:0;background:#0a0a0a"></div><p style="position:absolute;color:#ffffff;margin:0">Caption</p></div>
      <div style="background:linear-gradient(#000000,#222222)"><p style="color:#c8c8c8">Over a gradient</p></div>
      <span style="animation:pulse 1s infinite;color:#0a0a0a">Live</span></main>`)
    assert.deepEqual(checks(report).filter((c) => !['endless-animation', 'gradient'].includes(c)), [])
  })

  test('the typed value of a field is checked', async () => {
    const report = await check('<main class="card"><input value="ord_81" style="color:#cccccc;background:#ffffff"></main>')
    assert.equal(only(report, 'text-contrast').length, 1)
  })

  test('text in a display: contents element is read', async () => {
    const report = await check('<main class="card"><div style="display:contents;color:#dddddd">faint text</div></main>')
    assert.equal(only(report, 'text-contrast').length, 1)
  })

  test('a disabled control is exempt and a faint placeholder is not', async () => {
    const report = await check('<main class="card"><button disabled style="color:#cccccc;background:#fff">Import</button><input placeholder="Search orders" style="color:#000"><style>input::placeholder{color:#bbbbbb}</style></main>')
    assert.deepEqual(only(report, 'text-contrast').map((f) => f.message.includes('(placeholder)')), [true])
  })
})

describe('decoration', () => {
  test('gradients, blur and an endless animation are reported; a busy region may animate', async () => {
    const report = await check('<style>@keyframes pulse{50%{opacity:.4}}</style><main class="card"><div style="height:8px;background:linear-gradient(#fff,#eee)"></div><div style="backdrop-filter:blur(8px)">Panel</div><i style="animation:pulse 1s infinite">Live</i><div aria-busy="true"><i style="animation:pulse 1s infinite">Loading</i></div></main>')
    assert.deepEqual(['gradient', 'blur', 'endless-animation'].map((c) => only(report, c).map((f) => f.measured.count)), [[1], [1], [1]])
  })

  test('a blink caught at opacity 0 is still reported', async () => {
    const report = await check('<style>@keyframes blink{from,to{opacity:0}}</style><main class="card"><span style="animation:blink 1s infinite">Live</span></main>')
    assert.equal(only(report, 'endless-animation')[0].measured.count, 1)
  })

  test('an endless animation inside an svg is reported', async () => {
    const report = await check('<style>@keyframes pulse{50%{opacity:.4}}</style><main class="card"><svg width="10" height="10"><circle cx="5" cy="5" r="5" style="animation:pulse 1s infinite"/></svg></main>')
    assert.equal(only(report, 'endless-animation')[0].measured.count, 1)
  })

  test('one tracked uppercase label is allowed and two are reported', async () => {
    const label = (t) => `<span style="text-transform:uppercase;letter-spacing:.08em">${t}</span>`
    assert.deepEqual(only(await check(`<main class="card">${label('workspace')}</main>`), 'tracked-uppercase'), [])
    assert.equal(only(await check(`<main class="card">${label('workspace')}${label('billing')}</main>`), 'tracked-uppercase')[0].measured.count, 2)
  })

  test('uppercase table headers are reported, typed or transformed', async () => {
    const report = await check('<main class="card"><table><tr><th style="text-transform:uppercase">Amount</th><th>NAME</th><th>ID</th></tr><tr><td>12</td><td>a</td><td>1</td></tr></table></main>')
    assert.equal(only(report, 'uppercase-header')[0].measured.count, 2)
  })

  test('numbered, monospace and slashed eyebrows are reported; a sentence-case breadcrumb is not', async () => {
    const report = await check('<main class="card"><div>01 Configuration</div><h2>Settings</h2><div style="font-family:monospace">status</div><h2>Health</h2><p>// Overview</p><nav>Team / Billing</nav><h1>Invoices</h1></main>')
    assert.equal(only(report, 'eyebrow')[0].measured.count, 3)
  })

  test('a code sample, a count and a monospace ID before a heading are not eyebrows', async () => {
    const report = await check('<main class="card"><pre>// fetch orders\nconst x = 1</pre><p>12 orders waiting</p><h2>Queue</h2><span style="font-family:monospace">INV-0042</span><h1>Invoice</h1></main>')
    assert.deepEqual(only(report, 'eyebrow'), [])
  })
})

describe('copy', () => {
  test('emoji, marketing words, the build and placeholder data are each reported', async () => {
    const report = await check('<main class="card"><h1>Projects 🚀</h1><p>A revolutionary way to supercharge releases</p><p>Processed locally in your browser</p><p>John Doe</p><p>Assign bugs and track progress</p></main>')
    assert.deepEqual(['emoji', 'copy-hype', 'copy-build', 'copy-placeholder'].map((c) => only(report, c).map((f) => f.measured.count)), [[1], [1], [1], [1]])
  })

  test('a phrase split across inline elements is read whole, and buttons side by side apart', async () => {
    const report = await check('<main class="card"><p>Not just a <b>dashboard</b></p><p><b>Super</b>charge</p><div><button>Export</button><button>Supercharge</button></div><div><span style="display:inline-block">New</span><span style="display:inline-block">Acme</span></div></main>')
    assert.equal(only(report, 'copy-hype')[0].measured.count, 3)
    assert.equal(only(report, 'copy-placeholder').length, 1)
  })

  test('a button input is read by its value', async () => {
    const report = await check('<main class="card"><input type="submit" value="Supercharge 🚀" style="color:#cccccc;background:#ffffff;border:0"></main>')
    assert.deepEqual(['emoji', 'copy-hype', 'text-contrast'].map((c) => only(report, c).length), [1, 1, 1])
  })

  test('glyph icons and domain words are not reported as emoji or marketing', async () => {
    const report = await check('<main class="card"><style>button{color:inherit}</style><p>✔ Paid</p><button>▶ Run</button><button>Unlock account</button><p>Elevation 120 m</p><p>Elevated access</p><p>Todo list</p></main>')
    assert.deepEqual(checks(report), [])
  })

  test('an excluded region is not read', async () => {
    const report = await check('<main class="card"><div class="map"><p>Supercharge 🚀</p></div></main>', { exclude: '.map' })
    assert.deepEqual(checks(report), [])
  })
})

test('the CLI judges animation with motion on, after entrances finish', async () => {
  const dir = mkdtempSync(join(tmpdir(), 'consistency-'))
  try {
    const page = join(dir, 'live.html')
    writeFileSync(page, BASE + '<style>@keyframes pulse{50%{opacity:.4}} @keyframes enter{from{opacity:0}} @media (prefers-reduced-motion: no-preference){.dot{animation:pulse 1s infinite} .card{animation:enter .4s both}}</style><main class="card"><span class="dot">Live</span><p>Supercharge your releases</p></main>')
    const audit = new URL('../../skills/app-screen-design/scripts/audit.mjs', import.meta.url).pathname
    await promisify(execFile)(process.execPath, [audit, `file://${page}`, '--widths', '1200', '--out', dir])
    const report = JSON.parse(readFileSync(join(dir, 'live-html-1200.json'), 'utf8'))
    assert.deepEqual(report.consistency.findings.map((f) => f.check).sort(), ['copy-hype', 'endless-animation'])
  } finally {
    rmSync(dir, { recursive: true, force: true })
  }
})

test('every style names a typeface its token checks can use', () => {
  const slugs = [...readFileSync(new URL('../../skills/app-screen-design/references/styles.md', import.meta.url), 'utf8').matchAll(/^## .*\(`([a-z-]+)`\)/gm)].map((m) => m[1])
  assert.ok(slugs.length > 2)
  for (const slug of slugs) {
    assert.ok(styleFonts(slug)[0], `${slug} has no typeface`)
    assert.match(styleTokens(slug), /\btext: #[0-9a-f]{6}/, `${slug} resolves no text colour`)
  }
})
