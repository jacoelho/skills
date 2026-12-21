import { spawnSync } from 'node:child_process'
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { after, before, describe, test } from 'node:test'
import { setTimeout as sleep } from 'node:timers/promises'
import assert from 'node:assert/strict'

// Run with: node --test tests/programming-go-performance/*.check.mjs
// Needs Go, git and perl.

const script = fileURLToPath(new URL('../../skills/programming-go-performance/scripts/ab-bench.sh', import.meta.url))
const dir = mkdtempSync(join(tmpdir(), 'ab-bench-'))
after(() => rmSync(dir, { recursive: true, force: true }))

const benchmarks = `package h

import (
	"os"
	"os/exec"
	"strconv"
	"testing"
)

func BenchmarkChild(b *testing.B) {
	child := exec.Command("sleep", "60")
	if err := child.Start(); err != nil {
		b.Fatal(err)
	}
	if err := os.WriteFile(os.Getenv("CHILD_PID"), []byte(strconv.Itoa(child.Process.Pid)), 0o600); err != nil {
		b.Fatal(err)
	}
	child.Wait()
}

func BenchmarkFail(b *testing.B) { b.Fatal("broken") }

func BenchmarkOK(b *testing.B) {
	for b.Loop() {
	}
}
`
const git = (cwd, ...args) => {
  const result = spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', ...args], { cwd, encoding: 'utf8' })
  assert.equal(result.status, 0, result.stderr)
  return result.stdout.trim()
}
const checkout = (name) => {
  const root = join(dir, name)
  mkdirSync(join(root, 'h'), { recursive: true })
  mkdirSync(join(root, 'untested'))
  writeFileSync(join(root, 'go.mod'), 'module m\n\ngo 1.24\n')
  writeFileSync(join(root, 'h', 'h_test.go'), benchmarks)
  writeFileSync(join(root, 'untested', 'u.go'), 'package untested\n')
  git(root, 'init', '-q')
  git(root, 'add', '-A')
  git(root, 'commit', '-qm', name)
  return root
}

let runs = 0
let oldDir, newDir
const compare = (overrides = {}) => {
  const out = join(dir, `out${++runs}`)
  const env = { ...process.env, OLD_DIR: oldDir, NEW_DIR: newDir, OUT: out, PKG: './h', BENCH: 'OK', SAMPLES: '1', CPU: '1', PGO: 'off', BENCHTIME: '10x', ...overrides }
  return { out, ...spawnSync('bash', [script], { encoding: 'utf8', env, timeout: 50_000 }) }
}

describe('ab-bench', () => {
  before(() => {
    oldDir = checkout('old')
    newDir = checkout('new')
  })

  test('the side that runs first alternates between samples', () => {
    const { out, status, stderr } = compare({ SAMPLES: '3' })
    assert.equal(status, 0, stderr)
    assert.deepEqual(readFileSync(join(out, 'order.txt'), 'utf8').trim().split('\n'), [
      '1 baseline', '1 candidate', '2 candidate', '2 baseline', '3 baseline', '3 candidate',
    ])
    for (const side of ['baseline', 'candidate']) {
      assert.equal(readFileSync(join(out, `${side}.txt`), 'utf8').match(/^BenchmarkOK/gm).length, 3)
    }
  })

  test('a benchmark that outlives TIMEOUT is killed together with its child processes', async () => {
    const pidFile = join(dir, 'child.pid')
    const { out, status, stderr } = compare({ BENCH: 'Child', BENCHTIME: '1x', TIMEOUT: '1', CHILD_PID: pidFile })
    assert.equal(status, 1)
    assert.match(stderr, /baseline run 1 failed/)
    assert.match(readFileSync(join(out, 'baseline.stderr.txt'), 'utf8'), /killed after 1 seconds/)
    const pid = Number(readFileSync(pidFile, 'utf8'))
    const alive = () => {
      try {
        return process.kill(pid, 0)
      } catch {
        return false
      }
    }
    for (let i = 0; i < 50 && alive(); i++) await sleep(20)
    assert.ok(!alive(), `process ${pid} still runs`)
  })

  test('a failing benchmark fails the comparison', () => {
    const { status, stderr } = compare({ BENCH: 'Fail' })
    assert.equal(status, 1)
    assert.match(stderr, /baseline run 1 failed/)
  })

  test('the environment names the revision and uncommitted changes of each side', () => {
    writeFileSync(join(newDir, 'draft.txt'), 'x')
    writeFileSync(join(newDir, 'untested', 'u.go'), 'package untested\n\nvar X = 1\n')
    const { out, status, stderr } = compare()
    rmSync(join(newDir, 'draft.txt'))
    git(newDir, 'checkout', '-q', '.')
    assert.equal(status, 0, stderr)
    const environment = readFileSync(join(out, 'environment.txt'), 'utf8')
    const [baseline, candidate] = environment.split(/^candidate: /m)
    assert.ok(baseline.includes(git(oldDir, 'rev-parse', 'HEAD')), environment)
    assert.ok(!baseline.includes('draft.txt'), environment)
    assert.ok(candidate.includes(git(newDir, 'rev-parse', 'HEAD')), environment)
    assert.match(candidate, /\?\? draft\.txt/)
    assert.match(readFileSync(join(out, 'candidate.diff'), 'utf8'), /^\+var X = 1$/m)
    assert.equal(readFileSync(join(out, 'baseline.diff'), 'utf8'), '')
  })

  for (const [name, overrides, message] of [
    ['a relative PGO profile', { PGO: 'default.pgo' }, /PGO must be off or an absolute path/],
    ['PGO=auto, which reads a profile from each checkout,', { PGO: 'auto' }, /PGO must be off or an absolute path/],
    ['a TIMEOUT that is not a number of seconds', { TIMEOUT: '10m' }, /TIMEOUT must be a positive integer/],
    ['a relative output directory', { OUT: 'out' }, /OUT must be an absolute path/],
  ]) {
    test(`${name} is refused before anything is built`, () => {
      const { out, status, stderr } = compare(overrides)
      assert.equal(status, 1)
      assert.match(stderr, message)
      assert.ok(!existsSync(out))
    })
  }

  test('a comparison that fails before the first run leaves no OUT behind', () => {
    for (const pkg of ['./typo', './untested']) {
      const { out, status } = compare({ PKG: pkg })
      assert.equal(status, 1)
      assert.ok(!existsSync(out), pkg)
    }
  })

  test('an existing OUT is refused and kept', () => {
    assert.match(compare({ OUT: dir }).stderr, /OUT already exists/)
    assert.ok(existsSync(oldDir))
  })

  test('a package without tests and a pattern without matches are named as the cause', () => {
    assert.match(compare({ PKG: './untested' }).stderr, /PKG has no test files in baseline/)
    assert.match(compare({ BENCH: 'Absent' }).stderr, /no benchmark result in baseline/)
  })
})
