#!/usr/bin/env python3
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "weak_tests.py"
EMPTY = "the test body is empty, so it cannot fail. Fix: write the test its acceptance line describes."
FIX = "Fix: assert what its acceptance line states, or show that a helper it calls fails the test."

GO = """package acceptance

import "testing"

func TestEmpty(t *testing.T) {}

func TestLogsOnly(t *testing.T) { t.Log(Import("x")) }

func TestFails(t *testing.T) {
\tif got := Import("x"); got != 422 {
\t\tt.Fatalf("got %d, want 422", got)
\t}
}

func TestHelper(t *testing.T) { wantStatus(t, Import("x"), 422) }

func TestSubtests(t *testing.T) {
\tt.Run("empty", func(t *testing.T) {})
}

func TestLogsAnError(t *testing.T) { _, err := Import("x"); t.Log(err.Error()) }

func noop(t *testing.T) {}

func (s *ImportSuite) TestRejectsBadURL() {}

func (s *ImportSuite) setUp() {}

func TestUnnamed(*testing.T) { Import("x") }

func TestUnnamedEmpty(*testing.T) {}
"""

RUST = """#[test]
fn empty() {}

#[test]
fn computes_only() { let _ = import("x"); }

#[test]
fn asserts() { assert_eq!(import("x"), 422); }

#[tokio::test]
async fn unwraps() { import_async("x").await.unwrap(); }

#[test]
#[should_panic]
fn panics() { import("") ; }

#[test]
fn returns_result() -> Result<(), String> { import_checked("x")?; Ok(()) }

fn helper() { let _ = 1; }

#[test]
fn snapshots() { insta::assert_snapshot!(render()); }

#[tokio::test]
async fn empty_async() {}

#[test]
fn fails_with_err() -> Result<(), String> { if bad() { return Err("bad".into()); } Ok(()) }

#[rstest]
fn empty_case() {}

#[test]
fn returns_a_check() -> Result<(), String> { validate(&import("x")) }
"""

TYPESCRIPT = """import { expect, it, test } from "vitest";

test("empty", () => {});

it("logs only", async () => { console.log(await load()); });

test("expects", async () => { await expect(load()).resolves.toBe(422); });

test("node assert", (t) => { t.assert.equal(status(), 422); });

test.only("only, no assertion", function () { load(); });

test("expression body", async () => load());

it.each([1, 2])("each %s", (n) => { load(n); });

test("asserting expression body", () => expect(load()).toBe(1));

test("chai", () => { chai.expect(load()).to.equal(1); });

test("should", () => { load().should.equal(1); });

test("helper named like expect", () => { expectedTotal(load()); });
"""


class Repository(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def run_tool(self, *directories, env=None):
        run = subprocess.run([sys.executable, str(TOOL), *directories], cwd=self.root, capture_output=True, text=True,
                             env=env)
        return run.returncode, run.stdout, run.stderr


@unittest.skipUnless(shutil.which("ast-grep"), "ast-grep is not installed")
class WeakTestsTest(Repository):
    def test_empty_and_assertion_free_tests_are_reported_in_go_rust_and_typescript(self):
        cases = {
            "go": ("import_test.go", GO, [
                f"5: {EMPTY}",
                f"7: the test never fails through its *testing.T or passes it on, so it may not be able to fail. {FIX}",
                f"18: {EMPTY}",
                f"21: the test never fails through its *testing.T or passes it on, so it may not be able to fail. {FIX}",
                f"25: {EMPTY}",
                f"29: the test leaves its *testing.T unnamed, so it can fail only through a panic. {FIX}",
                f"31: {EMPTY}",
            ]),
            "rust": ("import.rs", RUST, [
                f"2: {EMPTY}",
                "5: the test has no assert or panic macro, unwrap, expect, ? or Err, and no should_panic, so it may not be "
                f"able to fail. {FIX}",
                f"26: {EMPTY}",
                f"32: {EMPTY}",
            ]),
            "typescript": ("import.test.ts", TYPESCRIPT, [
                f"3: {EMPTY}",
                f"5: the test calls no expect, assert or should, so it may not be able to fail. {FIX}",
                f"11: the test calls no expect, assert or should, so it may not be able to fail. {FIX}",
                f"13: the test calls no expect, assert or should, so it may not be able to fail. {FIX}",
                f"15: the test calls no expect, assert or should, so it may not be able to fail. {FIX}",
                f"23: the test calls no expect, assert or should, so it may not be able to fail. {FIX}",
            ]),
        }
        for language, (name, text, reports) in cases.items():
            with self.subTest(language):
                self.write(f"{language}/{name}", text)
                code, out, err = self.run_tool(language)
                self.assertEqual((code, out, err), (1, "".join(f"{language}/{name}:{r}\n" for r in reports), ""))

    def test_a_helper_in_another_language_is_named_in_a_warning(self):
        self.write("tests/import_test.go", 'package a\nimport "testing"\nfunc TestA(t *testing.T) { t.Fail() }\n')
        self.write("tests/fixtures/gen.sh", "echo fixture\n")
        self.assertEqual(self.run_tool("tests"), (0, "no weak tests found.\n", "warning: tests: shell files are not checked.\n"))

    def test_tests_in_a_hidden_directory_are_checked(self):
        self.write("tests/.e2e/import_test.go", 'package a\nimport "testing"\nfunc TestA(t *testing.T) {}\n')
        self.assertEqual(self.run_tool("tests"), (1, f"tests/.e2e/import_test.go:3: {EMPTY}\n", ""))

    def test_sound_tests_pass(self):
        self.write("tests/import.test.tsx", 'test("renders", () => { expect(render(<A />)).toBeTruthy(); });\n')
        self.assertEqual(self.run_tool("tests"), (0, "no weak tests found.\n", ""))

    def test_a_directory_in_an_unsupported_language_is_named_in_a_warning(self):
        self.write("python/test_import.py", "def test_import():\n    pass\n")
        self.write("data/fixture.json", "{}\n")
        self.assertEqual(self.run_tool("python", "data"), (
            0, "no Go, Rust or TypeScript tests to check.\n",
            "warning: python: Python files are not checked.\n"
            "warning: data: no Go, Rust or TypeScript files to check.\n"))


class MissingAstGrepTest(Repository):
    def test_without_ast_grep_it_says_how_to_install_it(self):
        self.write("go/import_test.go", GO)
        code, out, err = self.run_tool("go", env={**os.environ, "PATH": str(self.root / "empty")})
        self.assertEqual((code, out), (2, ""))
        self.assertIn("ast-grep is not installed. Fix: brew install ast-grep", err)


if __name__ == "__main__":
    unittest.main()
