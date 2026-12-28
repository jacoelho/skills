#!/usr/bin/env python3
"""Print what the owner said in the Claude Code conversations saved for this repository.

It prints the messages a person sent and the answers they gave to questions. Tool output, agent messages, summaries,
and pasted or quoted blocks are left out. An answer, a short reply and a rejection come with a short excerpt of what
they respond to.
"""

import argparse
import functools
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# The closing tag repeats the id of the opening one, so a closing tag inside the pasted text does not end it.
PASTED = re.compile(r"""<pasted_content\b(?:[^>]*?\b(id=["'][^"']*["']))?[^>]*>.*?</pasted_content(?(1) \1)>""", re.S)
QUOTED = re.compile(r"(?:^[ \t]*>.*(?:\n|$))+", re.M)
# Claude Code puts its own text into a message inside lowercase, hyphenated tags, such as system-reminder.
TAGGED = re.compile(r"<(?!command-)([a-z]+(?:-[a-z]+)+)\b[^>]*?(?:/>|>.*?</\1>)", re.S)
COMMAND_NAME = re.compile(r"<command-name>(.*?)</command-name>", re.S)
COMMAND_ARGS = re.compile(r"<command-args>(.*?)</command-args>", re.S)
REFUSAL = re.compile(r"The user doesn't want to proceed with this tool use\..*?To tell you how to proceed, the user said:\n(.*)", re.S)
SHORT_REPLY_WORDS = 12
CONTEXT_CHARS = 400


def git(cwd, *args):
    """Return what git prints for the folder cwd, or nothing when cwd is gone or is not in a repository."""
    if not Path(cwd).is_dir():
        return ""
    run = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"})
    if run.returncode and "not a git repository" not in run.stderr:
        print(f"git could not read {cwd}: {run.stderr.strip()}", file=sys.stderr)
    return run.stdout


def checkouts(cwd):
    """Return the paths of the repository's worktrees, or cwd alone outside a git repository."""
    listing = git(cwd, "worktree", "list", "--porcelain")
    paths = [line[len("worktree "):] for line in listing.splitlines() if line.startswith("worktree ")]
    # In a submodule the list names the git directory instead of the working folder.
    paths.append(git(cwd, "rev-parse", "--show-toplevel").strip() or cwd)
    return tuple(Path(path).resolve() for path in paths)


def records(path, report_damage=True):
    with path.open(encoding="utf-8", errors="replace") as lines:
        for number, line in enumerate(lines, 1):
            try:
                record = json.loads(line)
            except json.JSONDecodeError as error:
                if report_damage:
                    print(f"{path}:{number}: skipped, not valid JSON: {error}", file=sys.stderr)
                continue
            if isinstance(record, dict):
                yield record


def started_in(path):
    return next((record["cwd"] for record in records(path, report_damage=False) if record.get("cwd")), None)


@functools.cache
def belongs(cwd, roots):
    """Report whether cwd is inside one of roots and not in another repository nested there."""
    if not any(Path(cwd).resolve().is_relative_to(root) for root in roots):
        return False
    top = git(cwd, "rev-parse", "--show-toplevel").strip()
    return not top or Path(top).resolve() in roots


def conversations(projects, roots):
    """Return the conversation files that started in the repository whose checkouts are roots."""
    found = []
    for path in projects.glob("*/*.jsonl"):
        cwd = started_in(path)
        if cwd and belongs(cwd, roots):
            found.append(path)
    return found


def blocks(content, kind):
    """Return the blocks of one type in content, which is plain text in some records."""
    if not isinstance(content, list):
        return []
    return [block for block in content if isinstance(block, dict) and block.get("type") == kind]


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(block.get("text", "") for block in blocks(content, "text"))


def command(text):
    """Return the name and arguments of the command that text records, or None when it records none."""
    name = COMMAND_NAME.search(text)
    if not name or not text.lstrip().startswith("<command-"):
        return None
    args = COMMAND_ARGS.search(text)
    return name[1].strip(), args[1].strip() if args else ""


def own_words(text):
    text = PASTED.sub(lambda block: f"[pasted text, {len(block[0])} characters]", text)
    text = TAGGED.sub(lambda block: f"[tagged block, {len(block[0])} characters]", text)
    parsed = command(text)
    if parsed:
        text = " ".join(parsed)
    return QUOTED.sub(lambda block: f"[quoted text, {len(block[0])} characters]\n", text).strip()


def refusals(content):
    """Yield (tool use id, text) for each tool call the owner turned down with words of their own."""
    for block in blocks(content, "tool_result"):
        if block.get("is_error"):
            refusal = REFUSAL.match(text_of(block.get("content")))
            if refusal:
                yield block.get("tool_use_id"), refusal[1]


def is_human(holder):
    return (holder.get("origin") or {}).get("kind") == "human"


def is_built_in_command(record, text):
    """Report whether record is a command such as /goal, typed with arguments. Claude Code saves these without an origin."""
    typed = not record.get("origin") and not record.get("isMeta") and record.get("entrypoint") != "sdk-cli"
    parsed = command(text)
    return typed and bool(parsed and parsed[1])


def said(path):
    """Yield (id, timestamp, kind, text, context) for each message the owner sent in one conversation."""
    before = ""
    calls = {}
    for record in records(path):
        if record.get("isSidechain"):
            continue
        when = record.get("timestamp", "")
        kind = record.get("type")
        attachment = record.get("attachment") or {}
        result = record.get("toolUseResult")
        content = (record.get("message") or {}).get("content")
        if kind == "assistant":
            before = text_of(content).strip() or before
            for block in blocks(content, "tool_use"):
                calls[block.get("id")] = f"{block.get('name')} {json.dumps(block.get('input'), ensure_ascii=False)}"
        elif kind == "user" and isinstance(result, dict) and isinstance(result.get("answers"), dict):
            notes = result.get("annotations") or {}
            for question, answer in result["answers"].items():
                note = (notes.get(question) or {}).get("notes")
                text = f"{answer}\nnote: {note}" if note else str(answer)
                yield (record.get("uuid"), question), when, "answer", own_words(text), question
        elif kind == "user" and (is_human(record) or is_built_in_command(record, text_of(content))):
            accepted = record.get("promptSource") == "suggestion_accepted"
            yield record.get("uuid"), when, "accepted suggestion" if accepted else "typed", own_words(text_of(content)), before
            before = ""
        elif kind == "user":
            for tool_use, text in refusals(content):
                yield (record.get("uuid"), tool_use), when, "rejection", own_words(text), calls.get(tool_use, "")
        elif attachment.get("type") == "queued_command" and is_human(attachment):
            yield attachment.get("source_uuid") or record.get("uuid"), when, "typed", own_words(text_of(attachment.get("prompt"))), before
            before = ""


def report(paths):
    seen = set()
    sections = []
    for path in paths:
        lines = []
        first = None
        for key, when, kind, text, context in said(path):
            if not text or key in seen:
                continue
            seen.add(key)
            first = first or when
            lines.append(f"- [{when[:10]}, {kind}] " + text.replace("\n", "\n  "))
            if kind == "answer":
                lines.append(f"  asked: {context}")
            elif kind == "rejection":
                lines.append(f"  refused: {context[:CONTEXT_CHARS]}")
            elif context and len(text.split()) <= SHORT_REPLY_WORDS:
                lines.append(f"  replying to: …{' '.join(context.split())[-CONTEXT_CHARS:]}")
        if lines:
            sections.append((first, f"## Conversation {path.stem[:8]}\n\n" + "\n".join(lines)))
    return sorted(sections)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.parse_args(argv)
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    projects = config / "projects"
    if not projects.is_dir():
        print(f"{projects} does not exist, so there are no saved conversations to read.", file=sys.stderr)
        return 1
    sections = report(sorted(conversations(projects, checkouts(Path.cwd()))))
    if not sections:
        print("No saved conversation for this repository holds a message from its owner.")
        return 0
    print(f"{len(sections)} conversations, the oldest from {sections[0][0][:10]}.\n")
    print("\n\n".join(section for _, section in sections))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
