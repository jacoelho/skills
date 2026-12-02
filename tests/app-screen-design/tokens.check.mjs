import { readFileSync } from 'node:fs'
import { test } from 'node:test'
import assert from 'node:assert/strict'

const references = new URL('../../skills/app-screen-design/references/', import.meta.url)
const read = (name) => readFileSync(new URL(name, references), 'utf8')
const SURFACES = ['ground', 'surface', 'raised', 'active']
const HEX = /^#[0-9a-f]{6}$/
const LIGHT_INPUT_FILL = '#ffffff'

function parseBlock(text) {
  return Object.fromEntries([...text.matchAll(/([a-z0-9-]+):\s*(\S+)/g)].map(([, name, value]) => [name, value.toLowerCase()]))
}

function luminance(hex) {
  const channel = (i) => {
    const v = parseInt(hex.slice(i, i + 2), 16) / 255
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4
  }
  return 0.2126 * channel(1) + 0.7152 * channel(3) + 0.0722 * channel(5)
}

function contrast(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x)
  return (hi + 0.05) / (lo + 0.05)
}

const foundation = read('foundation.md')
const themeBlock = (label) => {
  const block = foundation.match(new RegExp(`${label}:\\s*\`\`\`\\n([\\s\\S]*?)\`\`\``))
  assert.ok(block, `foundation.md has no ${label} token block`)
  return parseBlock(block[1])
}
const defaults = { Light: themeBlock('Light'), Dark: themeBlock('Dark') }

const blocks = [
  { name: 'foundation light', tokens: defaults.Light, theme: 'Light', foundation: true },
  { name: 'foundation dark', tokens: defaults.Dark, theme: 'Dark', foundation: true },
]
const unparsed = []
for (const section of read('styles.md').split(/^## /m).slice(1)) {
  const [heading, ...body] = section.split('\n')
  const slug = heading.match(/\(`([a-z-]+)`\)/)?.[1]
  const block = section.match(/```\n([\s\S]*?)```/)
  if (!slug && !block) continue
  const theme = body.find((line) => line.trim())?.trim().match(/^(Light|Dark),/)?.[1]
  if (slug && block && theme) blocks.push({ name: slug, tokens: parseBlock(block[1]), theme })
  else unparsed.push(heading)
}

const fill = ({ tokens, theme }, name) => tokens[name] ?? defaults[theme][name]

function mix(top, bottom, alpha) {
  const channel = (hex, i) => parseInt(hex.slice(i, i + 2), 16)
  return '#' + [1, 3, 5].map((i) => Math.round(channel(top, i) * alpha + channel(bottom, i) * (1 - alpha)).toString(16).padStart(2, '0')).join('')
}

const ACCENT_SOFT_ALPHA = 0.12
const accentSoft = (block) => block.tokens['accent-soft'] ?? mix(block.tokens.accent, fill(block, 'surface'), ACCENT_SOFT_ALPHA)

function assertContrast({ name, tokens }, surface, value) {
  assert.match(tokens.field, HEX, `${name}: field must be a six-digit hex colour`)
  assert.match(value, HEX, `${name}: ${surface} must be a six-digit hex colour`)
  const ratio = contrast(tokens.field, value)
  assert.ok(ratio >= 3, `${name}: field ${tokens.field} on ${surface} ${value} is ${ratio.toFixed(2)}:1`)
}

test('every style in styles.md has a slug, a theme and a token block', () => {
  assert.deepEqual(unparsed, [])
  assert.ok(blocks.length > 2, 'no style token blocks parsed from styles.md')
})

for (const block of blocks) {
  test(`${block.name}: field reaches 3:1 on ground, surface, raised and active`, () => {
    assert.ok(block.tokens.field, `${block.name} sets no field token`)
    for (const surface of SURFACES) assertContrast(block, surface, fill(block, surface))
  })
  if (block.theme === 'Light') {
    test(`${block.name}: field reaches 3:1 on the white input fill`, () => {
      assertContrast(block, 'input fill', LIGHT_INPUT_FILL)
    })
  }
  if (!block.foundation) {
    test(`${block.name}: field reaches 3:1 on accent-soft`, () => {
      assert.match(block.tokens.accent ?? '', HEX, `${block.name}: accent must be a six-digit hex colour`)
      assertContrast(block, 'accent-soft', accentSoft(block))
    })
  }
}
