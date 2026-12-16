import { spawnSync } from 'node:child_process'
import { mkdtempSync, readFileSync, rmSync, symlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { describe, test } from 'node:test'
import assert from 'node:assert/strict'
import { page, render } from '../../skills/technical-document/scripts/render.mjs'

const script = fileURLToPath(new URL('../../skills/technical-document/scripts/render.mjs', import.meta.url))
const body = (markdown) => render(markdown).body

describe('render.mjs', () => {
  test('writes a complete page titled by the first level-one heading, creating the output folder', () => {
    const dir = mkdtempSync(join(tmpdir(), 'technical-document-'))
    try {
      writeFileSync(join(dir, 'doc.md'), 'Intro\n\n# Move *billing* to [events](https://e.x) & `a_b`\n\n## Context\n')
      const target = join(dir, 'out', 'index.html')
      const result = spawnSync('node', [script, join(dir, 'doc.md'), target], { encoding: 'utf8' })
      assert.equal(result.status, 0, result.stderr)
      const html = readFileSync(target, 'utf8')
      assert.match(html, /^<!DOCTYPE html>/)
      assert.match(html, /<title>Move billing to events &amp; a_b<\/title>/)
      assert.match(html, /<meta name="claude:search" content="[^"]*Move billing to events &amp; a_b[^"]*">/)
    } finally {
      rmSync(dir, { recursive: true, force: true })
    }
  })

  test('runs when invoked through a symlinked path', () => {
    const dir = mkdtempSync(join(tmpdir(), 'technical-document-'))
    try {
      symlinkSync(dirname(dirname(script)), join(dir, 'linked'))
      writeFileSync(join(dir, 'doc.md'), '# T\n')
      const result = spawnSync('node', [join(dir, 'linked', 'scripts', 'render.mjs'), join(dir, 'doc.md'), join(dir, 'index.html')], { encoding: 'utf8' })
      assert.equal(result.status, 0, result.stderr)
      assert.match(readFileSync(join(dir, 'index.html'), 'utf8'), /<title>T<\/title>/)
    } finally {
      rmSync(dir, { recursive: true, force: true })
    }
  })

  test('exits 2 with usage when an argument is missing', () => {
    const result = spawnSync('node', [script], { encoding: 'utf8' })
    assert.equal(result.status, 2)
    assert.match(result.stderr, /usage/)
  })

  test('a document without a level-one heading is titled Document', () => {
    assert.match(page(render('## Only h2\n')), /<title>Document<\/title>/)
  })
})

describe('render', () => {
  test('raw HTML in the document is shown as text', () => {
    assert.equal(body('<script>alert(1)</script>\n\nhi <b>x</b>\n'), '<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>\n<p>hi &lt;b&gt;x&lt;/b&gt;</p>')
  })

  test('only web, mail and relative link targets become anchors', () => {
    assert.equal(body('[a](javascript:alert(1)) [b](https://x) [c](./rel) [d](mailto:a@b.c)\n'), '<p>a <a href="https://x">b</a> <a href="./rel">c</a> <a href="mailto:a@b.c">d</a></p>')
  })

  test('a script scheme hidden behind an entity or a backslash escape stays text', () => {
    assert.equal(body('[a](javascript&#58;alert(1)) [b](java&#x09;script:alert(1)) [c](javascript\\:alert(1))\n'), '<p>a b c</p>')
  })

  test('an entity in a link target is decoded once', () => {
    assert.equal(body('[a](https://x?a=1&amp;b=2)\n'), '<p><a href="https://x?a=1&amp;b=2">a</a></p>')
  })

  test('feedback comments are dropped from prose, on their own lines and across lines', () => {
    assert.equal(body('a <!-- fb: x --> b\n\n<!-- fb: own line -->\n\n<!-- fb: one\n\ntwo -->\ntext\n'), '<p>a  b</p>\n<p>text</p>')
  })

  test('comments inside fenced, indented, quoted and inline code are kept', () => {
    const html = body('```html\n<!-- a -->\n```\n\n    <!-- b -->\n\n> ```\n> <!-- c -->\n> ```\n\nuse `<!-- d -->`\n')
    for (const name of ['a', 'b', 'c', 'd']) assert.match(html, new RegExp('&lt;!-- ' + name + ' --&gt;'))
  })

  test('a fence-like line in indented code does not hide later comments from removal', () => {
    assert.doesNotMatch(body('    ```\n\nText <!-- fb: x --> after\n'), /fb: x/)
  })

  test('an unclosed comment opener stays text and later blocks survive', () => {
    assert.equal(body('Type <!-- to open.\n\n## Next\n'), '<p>Type &lt;!-- to open.</p>\n<h2 id="next">Next</h2>')
    assert.match(body('<!-- oops\n\n## Next\n'), /&lt;!--[\s\S]*<h2 id="next">Next<\/h2>/)
  })

  test('repeated headings get distinct anchors, numbered afresh for each document', () => {
    assert.equal(body('# A\n## A\n## A\n'), '<h1 id="a">A</h1>\n<h2 id="a-1">A</h2>\n<h2 id="a-2">A</h2>')
    assert.equal(body('# A\n'), '<h1 id="a">A</h1>')
  })

  test('the page title comes from the first top-level heading and keeps its entities', () => {
    assert.equal(render('> # Quoted\n\n# Real\n').title, 'Real')
    assert.match(page(render('# A &copy; B\n')), /<title>A &copy; B<\/title>/)
  })

  test('YAML front matter is dropped but a leading rule is kept', () => {
    assert.equal(body('---\ntitle: X\nstatus: draft\n---\n\n# Real\n'), '<h1 id="real">Real</h1>')
    assert.equal(body('---\n\nIntro\n\n---\n'), '<hr>\n<p>Intro</p>\n<hr>')
  })

  test('an image shows its alt text', () => {
    assert.equal(body('![diagram](d.png)\n'), '<p><em>[image: diagram]</em></p>')
  })
  test('a feedback marker in a heading stays out of the title, the anchor and the search tag', () => {
    const html = page(render('# Plan <!-- fb: rename this -->\n'))
    assert.doesNotMatch(html, /fb: rename/)
    assert.match(html, /<h1 id="plan">Plan<\/h1>/)
  })

  test('a marker at the start of a line leaves the rest of the line rendered as Markdown', () => {
    assert.equal(body('<!-- fb: shorten --> The **cache** is [here](https://x).\n'), '<p>The <strong>cache</strong> is <a href="https://x">here</a>.</p>')
  })

  test('a marker on its own line inside a paragraph or a list does not split it', () => {
    assert.equal(body('Line one\n<!-- fb: x -->\nline three\n'), '<p>Line one\nline three</p>')
    assert.equal(body('1. a\n<!-- fb: x -->\n2. b\n'), '<ol>\n<li>a</li>\n<li>b</li>\n</ol>')
  })

  test('a marker whose text also appears in code is still dropped from prose and kept in code', () => {
    const html = body('a <!-- x --> b\n\n\x60\x60\x60\n<!-- x -->\n\x60\x60\x60\n')
    assert.match(html, /<p>a\s+b<\/p>/)
    assert.match(html, /&lt;!-- x --&gt;/)
  })

  test('front matter after a byte order mark is dropped', () => {
    assert.equal(body('\u{FEFF}---\ntitle: X\n---\n\n# Real\n'), '<h1 id="real">Real</h1>')
  })
})
