#!/usr/bin/env python3
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

CONFIG = Path(__file__).resolve().parent / "weak-tests" / "sgconfig.yml"
SUPPORTED = {".go", ".rs", ".ts", ".tsx", ".mts", ".cts"}
CHECKED = "Go, Rust or TypeScript"
UNSUPPORTED = {".py": "Python", ".js": "JavaScript", ".jsx": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript",
               ".java": "Java", ".kt": "Kotlin", ".scala": "Scala", ".rb": "Ruby", ".cs": "C#", ".php": "PHP",
               ".swift": "Swift", ".ex": "Elixir", ".exs": "Elixir", ".c": "C", ".cc": "C++", ".cpp": "C++",
               ".dart": "Dart", ".sh": "shell"}
INSTALL = "brew install ast-grep, cargo install ast-grep --locked, or npm install --global @ast-grep/cli"


def files_in(directory):
    run = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", directory],
                         capture_output=True, text=True)
    if run.returncode:
        sys.exit(f"git ls-files {directory} failed: {run.stderr.strip()}")
    return [Path(name) for name in run.stdout.split("\0") if name]


def unchecked(directory, paths):
    languages = sorted({UNSUPPORTED[path.suffix] for path in paths if path.suffix in UNSUPPORTED})
    warnings = [f"{directory}: {language} files are not checked." for language in languages]
    if not languages and not any(path.suffix in SUPPORTED for path in paths):
        warnings.append(f"{directory}: no {CHECKED} files to check.")
    return warnings


def findings(ast_grep, directories):
    run = subprocess.run([ast_grep, "scan", "--config", str(CONFIG), "--no-ignore", "hidden", "--json=stream", *directories],
                         capture_output=True, text=True)
    lines = [line for line in run.stdout.splitlines() if line.startswith("{")]
    if run.returncode and not lines:
        sys.exit(f"ast-grep failed: {run.stderr.strip() or run.stdout.strip()}")
    for match in sorted(map(json.loads, lines), key=lambda m: (m["file"], m["range"]["start"]["line"])):
        line = match["range"]["start"]["line"] + 1
        yield f"{match['file']}:{line}: {match['message']} Fix: {match['note']}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=f"Report acceptance tests in {CHECKED} that cannot fail: "
                                     "an empty test body, or no assertion. Needs ast-grep.")
    parser.add_argument("directories", nargs="+", metavar="tests-directory")
    args = parser.parse_args(argv)
    ast_grep = shutil.which("ast-grep")
    if ast_grep is None:
        print(f"ast-grep is not installed. Fix: {INSTALL}.", file=sys.stderr)
        return 2
    checked = False
    for directory in args.directories:
        paths = files_in(directory)
        checked |= any(path.suffix in SUPPORTED for path in paths)
        for warning in unchecked(directory, paths):
            print(f"warning: {warning}", file=sys.stderr)
    if not checked:
        print(f"no {CHECKED} tests to check.")
        return 0
    reported = list(findings(ast_grep, args.directories))
    print("\n".join(reported) if reported else "no weak tests found.")
    return 1 if reported else 0


if __name__ == "__main__":
    sys.exit(main())
