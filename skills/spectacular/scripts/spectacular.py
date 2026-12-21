#!/usr/bin/env python3
"""Keep the decisions under specs/: report their state, list the questions and the assumptions, apply the replies, and close a throwaway spec.

A spec file is Markdown. Each `## <ID> <title>` section is one entry, made of labelled lines. Its first label is its state:

    Open     a question waiting for an answer: Open, Case, Options (separated by " | "), Default
    Assumed  a decision taken without an answer, waiting for review: Assumed, Case, optionally Rejected
    Rule     a settled decision: Rule, optionally Case and Rejected

An open question that matters only under some answers of another names them: "After: REC-1 b c".
"""

import argparse
import contextlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

ENTRY = re.compile(r"^## +([A-Z][A-Z0-9]*-\d+)\s+(\S.*?)\s*$")
FIELD = re.compile(r"^(Open|Case|Options|Default|Reason|Assumed|Rule|Rejected|Comment|After):\s*(.*)$")
QUESTION_LINE = re.compile(r"^\s*(\d+)[.)]\s+\[([A-Z][A-Z0-9]*-\d+)\]\s*(.*)$")
ANSWER_START = re.compile(r"^(?:(\d+)\s*[.):]|\[([A-Z][A-Z0-9]*-\d+)\]\s*[.):]?|([A-Z][A-Z0-9]*-\d+)\s*[.):])\s*(.*)$")
OPTION_PICK = re.compile(r"^\(?([a-zA-Z])\)?(?:\s*[,.:;]\s*(.*))?$", re.S)
FENCE = re.compile(r"^\s*(```|~~~)")
AFTER = re.compile(r"^([A-Z][A-Z0-9]*-\d+)\s+([a-z](?:[\s,]+[a-z])*)$")
QUOTED = re.compile(r'"[^"]*"|`[^`]*`|“[^”]*”')
MAX_WORDS = 25
DEFAULT_LINE = "Default if unanswered:"
LEFT_PART_OPEN = re.compile(r"\b(your call|up to you|you decide|no preference)\b", re.I)

STATES = ("Open", "Assumed", "Rule")
KIND = {"Open": "an open question", "Assumed": "an assumption", "Rule": "a rule"}
WANTED = {"Open": ("Open", "Case", "Options", "Default", "Reason"), "Assumed": ("Assumed", "Case"), "Rule": ("Rule",)}
UNWANTED = {"Open": ("Rejected", "Comment"), "Assumed": ("Options", "Default", "Reason", "Comment"),
            "Rule": ("Options", "Default", "Reason")}
LEFT_OPEN = {"", "your call", "up to you", "you decide", "no preference"}
ACCEPTS = {"default", "ok", "okay", "yes", "agreed", "accept", "accepted"}
# "Default" and "accept" can begin a rule in the owner's own words, so they accept only when punctuation sets them off.
ACCEPTS_THEN = re.compile(rf"^(?:(?:{'|'.join(sorted(ACCEPTS))})\s*[,.;:]|(?:ok|okay|yes|agreed)\s)\s*(\S.*)$", re.I | re.S)
APPROVES = {"no changes", "ok", "approved"}
IN_WORDS = "depend on a question answered in other words; rewrite or remove each, keeping it Open"
NOTHING_ASSUMED = "Nothing was decided on your behalf."
PART_OPEN = "part of these was left open; keep what was answered and record the rest as its own assumption"
REFUSES = {"no", "nope", "wrong", "reject", "rejected"}


@dataclass
class Finding:
    """One thing to fix in a spec file. A blocking finding is a malformed entry, which no command will read past."""

    path: str
    line: int
    message: str
    fix: str
    blocking: bool = True
    entry: "str | None" = None

    def text(self):
        return f"{self.path}:{self.line}: {self.message} Fix: {self.fix}"


def at(entry, message, fix, blocking=True):
    return Finding(str(entry.path), entry.start + 1, message, fix, blocking, entry.id)


@dataclass
class Entry:
    path: Path
    id: str
    title: str
    start: int
    end: int = 0
    fields: dict = field(default_factory=dict)

    @property
    def state(self):
        """Returns Open, Assumed or Rule, or None for an entry that is not exactly one of them."""
        present = [label for label in STATES if label in self.fields]
        return present[0] if len(present) == 1 else None

    @property
    def text(self):
        return self.fields[self.state]

    def options(self):
        return [o.strip() for o in self.fields.get("Options", "").split(" | ") if o.strip()]

    def after(self):
        """Returns the entry this question depends on and the option letters under which it applies, or None."""
        match = AFTER.match(self.fields.get("After", ""))
        return (match[1], set(re.findall(r"[a-z]", match[2]))) if match else None


class Refused(Exception):
    """The command cannot run as asked; the message says what to change."""


def read_spec(path):
    """Returns the file's lines and its line ending, so a rewrite keeps the ending the file had."""
    try:
        with open(path, encoding="utf-8", newline="") as source:
            text = source.read()
    except UnicodeDecodeError:
        raise Refused(f"{path}: not UTF-8 text. Fix: save it as UTF-8, or move it out of the spec directory.") from None
    return split_lines(text), "\r\n" if "\r\n" in text else "\n"


def split_lines(text):
    return text.replace("\r\n", "\n").split("\n")


def entries_at(directory, rev, name):
    """Returns the entries of a spec file as it was at a commit, or None when the file was not there."""
    try:
        shown = git(directory, "show", f"{rev}:./{name}", errors="strict")
    except UnicodeDecodeError:
        raise Refused(f"{name} at {rev}: not UTF-8 text. Fix: commit it saved as UTF-8.") from None
    return parse(Path(directory) / name, [], split_lines(shown.stdout)) if shown.returncode == 0 else None


def parse(path, findings, lines):
    entries, current, label, gap = [], None, None, True
    fence, fence_line, headings, has_fields = None, 0, [], False
    for number, line in enumerate(lines, 1):
        marker = FENCE.match(line)
        if marker and fence in (None, marker[1]):
            if fence is None and current:
                findings.append(Finding(str(path), number, f"{current.id} holds a fenced block.",
                                        "move it above the first entry; an entry holds labelled lines only.", entry=current.id))
            fence, fence_line = (marker[1], number) if fence is None else (None, 0)
            continue
        if fence:
            continue
        if line.startswith("#"):
            if current:
                current.end = number - 1
                current = None
            match = ENTRY.match(line)
            if match:
                current = Entry(path, match[1], match[2], number - 1)
                entries.append(current)
                label = None
            elif line.startswith("## "):
                headings.append(Finding(str(path), number, f"heading {line.strip()!r} is not an entry.",
                                        "name it '## <ID> <title>', such as '## TAG-3 Duplicate names', or use '###'."))
            continue
        if not current:
            has_fields = has_fields or bool(FIELD.match(line))
            continue
        if not line.strip():
            gap = True
            continue
        match = FIELD.match(line)
        if match:
            label = match[1]
            if label in current.fields:
                findings.append(Finding(str(path), number, f"{current.id} has two {label} lines.", "keep one.", entry=current.id))
            current.fields[label] = match[2].strip()
        elif label and not gap:
            current.fields[label] = f"{current.fields[label]} {line.strip()}".strip()
        else:
            findings.append(Finding(str(path), number, f"{current.id} has text outside a labelled line.",
                                    "start it with Open:, Case:, Options:, Default:, Assumed:, Rule: or Rejected:.", entry=current.id))
        gap = False
    if current:
        current.end = len(lines)
    if fence:
        findings.append(Finding(str(path), fence_line, "this code fence is never closed, so everything after it is ignored.",
                                f"close it with a line of {fence}."))
    # Prose kept beside the specs, such as a README, has headings that are not entries and is left alone.
    if entries or has_fields:
        findings.extend(headings)
    return entries


def check(entry):
    present = [label for label in STATES if label in entry.fields]
    if len(present) != 1:
        problem = f"has {' and '.join(present)} lines" if present else "has no Open, Assumed or Rule line"
        yield at(entry, f"{entry.id} {problem}.",
                      "keep exactly one: Open for a question, Assumed for a decision taken without an answer, Rule for a settled one.")
        return
    state = present[0]
    for label in WANTED[state]:
        if not entry.fields.get(label):
            yield at(entry, f"{entry.id} has no {label}.", f"add a '{label}:' line with its text.")
    for label in UNWANTED[state]:
        if label in entry.fields:
            yield at(entry, f"{entry.id} is {KIND[state]} and has a {label} line.", f"remove the {label} line.")
    if state == "Open" and entry.fields.get("Options") and len(entry.options()) < 2:
        yield at(entry, f"{entry.id} offers fewer than two options.",
                      "give at least two outcomes separated by ' | ', or write it as an assumption.")
    if state != "Open" and LEFT_PART_OPEN.search(entry.text):
        yield at(entry, f"{entry.id}: part of this was left open.",
                      "keep here what was answered, and record the part left open as its own Assumed entry.", blocking=False)
    if state == "Rule" and "Comment" in entry.fields:
        yield at(entry, f"{entry.id} was answered with an option and a comment.",
                      "fold the comment into the Rule where it limits the rule, then remove the Comment line.", blocking=False)


def load(directory):
    root = Path(directory)
    if not root.is_dir():
        raise Refused(f"{root}: no such directory. Fix: create it and write the first spec file, such as {root}/recipes.md.")
    findings, entries = [], []
    for path in sorted(root.rglob("*.md")):
        entries.extend(parse(path, findings, read_spec(path)[0]))
    seen = {}
    for entry in entries:
        if entry.id in seen:
            first = seen[entry.id]
            findings.append(at(entry, f"{entry.id} is also at {first.path}:{first.start + 1}.",
                               "give one of them the next free number."))
        else:
            seen[entry.id] = entry
        findings.extend(check(entry))
    findings.extend(check_after(entries, seen))
    return entries, findings


def check_after(entries, by_id):
    for entry in entries:
        if "After" not in entry.fields:
            continue
        link = entry.after()
        parent = by_id.get(link[0]) if link else None
        if not link:
            yield at(entry, f"{entry.id} has an After line that is not an entry ID and option letters.",
                          "write it as 'After: <ID> <letters>', such as 'After: REC-1 b c'.")
        elif parent is None:
            yield at(entry, f"{entry.id} depends on {link[0]}, which no entry has.",
                          "name the question it depends on, or remove the After line.")
        elif parent.state == "Open" and any(ord(letter) - 97 >= len(parent.options()) for letter in link[1]):
            yield at(entry, f"{entry.id} names an option {link[0]} does not offer.",
                          f"use letters a to {chr(96 + len(parent.options()))}.")
    for entry in entries:
        chain, current = [], entry
        while current is not None and current.after() and current.id not in chain:
            chain.append(current.id)
            current = by_id.get(current.after()[0])
        if current is entry and chain:
            yield at(entry, f"{entry.id} depends on itself through {' '.join(chain)}.",
                          "remove the After line that closes the loop.")


def options_changed(entries):
    """Finds open questions whose After letters may now point at other options, since their question's options changed after the last commit."""
    by_id = {entry.id: entry for entry in entries}
    committed = {}
    for entry in in_state(entries, "Open"):
        link = entry.after()
        parent = by_id.get(link[0]) if link else None
        if parent is None or parent.state != "Open":
            continue
        if parent.path not in committed:
            committed[parent.path] = {e.id: e for e in entries_at(parent.path.parent, "HEAD", parent.path.name) or []}
        before = committed[parent.path].get(parent.id)
        if before is not None and before.options() != parent.options():
            yield at(entry, f"{entry.id} names options of {parent.id}, whose options changed since the last commit.",
                          "check the letters on its After line still name the options it depends on.", blocking=False)


def warnings(entries):
    """Finds lines that may join two decisions or be too long to read at a glance; none of them stops a command."""
    for entry in entries:
        for label in ("Assumed", "Default"):
            text = entry.fields.get(label)
            if not text:
                continue
            if len(text.split()) > MAX_WORDS:
                yield at(entry, f"{entry.id} {label} has {len(text.split())} words.",
                              f"one decision in at most {MAX_WORDS} words; split the rest into entries.", blocking=False)
            if ";" in QUOTED.sub("", text):
                yield at(entry, f"{entry.id} {label} joins clauses with a semicolon.",
                              "if it holds two behaviours, make it two entries.", blocking=False)


def squash(text):
    return " ".join(text.split())


def same(one, other):
    return squash(one).rstrip(".").lower() == squash(other).rstrip(".").lower()


def option_index(entry, text):
    return next((index for index, option in enumerate(entry.options()) if same(option, text)), None)


def as_sent(entry):
    """Returns what a list line says of an entry after its ID. An entry that no longer matches it changed after the list was sent."""
    if entry.state == "Assumed":
        return f"{entry.title}: {entry.text}"
    options = " ".join(f"({chr(97 + i)}) {text}" for i, text in enumerate(entry.options()))
    index = option_index(entry, entry.fields["Default"])
    default = entry.fields["Default"] if index is None else f"({chr(97 + index)})."
    parts = [entry.fields["Open"], f"Case: {entry.fields['Case']}", f"Options: {options}",
             f"{DEFAULT_LINE} {default}", f"Reason: {entry.fields['Reason']}"]
    return f"{entry.title}: " + " ".join(part.rstrip() for part in parts)


def in_state(entries, state):
    return [entry for entry in entries if entry.state == state]


def status(args):
    entries, findings = load(args.dir)
    ids = {state: [entry.id for entry in in_state(entries, state)] for state in STATES}
    findings.extend(options_changed(entries))
    warned = list(warnings(entries))
    if args.json:
        print(json.dumps({"decided": len(ids["Rule"]), "assumed": ids["Assumed"], "open": ids["Open"],
                          "findings": [vars(f) for f in findings], "warnings": [vars(w) for w in warned],
                          "entries": [{"id": e.id, "state": e.state, "path": str(e.path), "title": e.title,
                                       "fields": e.fields} for e in entries]}))
    else:
        for finding in findings:
            print(finding.text())
        for warning in warned:
            print(f"warning: {warning.text()}", file=sys.stderr)
        print(f"{len(ids['Rule'])} decided, {len(ids['Assumed'])} assumed, {len(ids['Open'])} open"
              + (f": {' '.join(ids['Open'])}" if ids["Open"] else ""))
    return 1 if findings else 0


def clean_entries(directory):
    entries, findings = load(directory)
    malformed = [finding for finding in findings if finding.blocking]
    if malformed:
        raise Refused("\n".join(f.text() for f in malformed))
    return entries


def children_of(entries):
    children = {}
    for entry in in_state(entries, "Open"):
        if entry.after():
            children.setdefault(entry.after()[0], []).append(entry)
    return children


def descendants(children, entry_id, keep=frozenset()):
    """Returns the open questions below an entry, directly or through others, not descending past one in keep."""
    found = {}
    for child in children.get(entry_id, []):
        if child.id not in keep and child.id not in found:
            found[child.id] = child
            found.update(descendants(children, child.id, keep))
    return found


def dependents(entries):
    children = children_of(entries)
    return {entry_id: len(descendants(children, entry_id)) for entry_id in children}


def questions(args):
    entries = clean_entries(args.dir)
    by_id = {entry.id: entry for entry in entries}
    opened, held = [], []
    for entry in in_state(entries, "Open"):
        waiting = entry.after() and by_id[entry.after()[0]].state == "Open"
        (held if waiting and not args.all else opened).append(entry)
    if held:
        print(f"held back until the question each depends on is settled: {' '.join(e.id for e in held)}", file=sys.stderr)
    counts = dependents(entries)
    weighed = [f"{e.id} ({counts[e.id]})" for e in opened if counts.get(e.id)]
    if weighed:
        print(f"questions others depend on, with how many: {' '.join(weighed)}", file=sys.stderr)
    if args.json:
        print(json.dumps([{"number": n, "id": e.id, "title": e.title, "open": e.fields["Open"], "case": e.fields["Case"],
                           "options": e.options(), "default": e.fields["Default"], "reason": e.fields["Reason"]}
                          for n, e in enumerate(opened, 1)]))
    else:
        for number, entry in enumerate(opened, 1):
            print(f"{number}. [{entry.id}] {as_sent(entry)}")
    return 0


def review(args):
    assumed = in_state(clean_entries(args.dir), "Assumed")
    if args.json:
        print(json.dumps([{"number": n, "id": e.id, "title": e.title, "assumed": e.text} for n, e in enumerate(assumed, 1)]))
    elif not assumed:
        print(NOTHING_ASSUMED)
    else:
        print(f"Decided on your behalf: {len(assumed)}. Reply with the number of each one to change and what it should be; "
              "the rest stand.")
        for number, entry in enumerate(assumed, 1):
            print(f"{number}. [{entry.id}] {as_sent(entry)}")
    return 0


def quoted(line):
    return line.lstrip().startswith(">")


def read_answers(text, numbers):
    answers, numbered, key, gap, margin = {}, set(), None, False, None
    for line in text.replace("\r\n", "\n").split("\n"):
        indent = len(line) - len(line.lstrip())
        # A numbered point indented past the answers belongs to the answer above it.
        match = ANSWER_START.match(line.lstrip()) if margin is None or indent <= margin else None
        if not line.strip():
            gap = True
        elif quoted(line):
            continue
        elif match:
            gap, margin = False, indent if margin is None else margin
            if match[1]:
                if numbers is None:
                    raise Refused(f"answer {match[1]} is numbered, and no list says which entry that is. "
                                  "Fix: pass --list with the list that was sent, or key each answer by entry ID.")
                if match[1] not in numbers:
                    raise Refused(f"answer {match[1]}: the list that was sent has no number {match[1]}. Fix: correct the number.")
                key = numbers[match[1]]
                numbered.add(key)
            else:
                key = match[2] or match[3]
            if key in answers:
                raise Refused(f"{key} is answered twice. Fix: keep one answer.")
            answers[key] = match[4].strip()
            if match[1] and answers[key].startswith(f"[{key}]"):
                raise Refused(f"answer {match[1]} repeats its question. Fix: keep only the answer after the number.")
        elif key and gap:
            raise Refused(f"{line.strip()!r} belongs to no answer. Fix: remove it, or start it with a question number or entry ID.")
        elif key:
            answers[key] = f"{answers[key]} {line.strip()}".strip()
    return answers, numbered


def plain(answer):
    return answer.strip().rstrip(".").lower()


def accepts(answer):
    """Returns whether the answer accepts what was proposed, and any words that follow the accepting one."""
    if plain(answer) in ACCEPTS:
        return True, None
    qualified = ACCEPTS_THEN.match(answer.strip())
    return (True, qualified[1].strip()) if qualified else (False, None)


def refuse_a_bare_no(entry, answer):
    if plain(answer) in REFUSES:
        raise Refused(f"{entry.id}: {answer.strip()!r} does not say what to build. Fix: answer with the behaviour wanted.")


def others(options, chosen):
    """Returns the options the chosen text rejects, or None when it is not one of them."""
    rejected = [option for option in options if not same(option, chosen)]
    return " | ".join(rejected) if len(rejected) < len(options) else None


def settle_question(entry, answer):
    """Returns an open question's next state, its text, what it rejects, and a comment still to fold in.

    Only an answer makes a Rule. A question left open, or not answered at all (None), becomes an assumption of its
    Default, which the review list shows.
    """
    default, options = entry.fields["Default"], entry.options()
    if answer is None or plain(answer) in LEFT_OPEN:
        return "Assumed", default, others(options, default), None
    refuse_a_bare_no(entry, answer)
    accepted, comment = accepts(answer)
    if accepted:
        return "Rule", default, others(options, default), comment
    pick = OPTION_PICK.match(answer.strip())
    if pick:
        chosen, comment = ord(pick[1].lower()) - 97, (pick[2] or "").strip()
        if chosen < len(options):
            return "Rule", options[chosen], others(options, options[chosen]), comment or None
        if not comment:
            raise Refused(f"{entry.id}: there is no option {pick[1].lower()}; it has {len(options)}. "
                          "Fix: pick one of its letters, or answer in words.")
    return "Rule", answer.strip(), others(options, answer), None


def settle_assumption(entry, reply):
    """Returns a reviewed assumption's Rule text, what it rejects, and a comment still to fold in."""
    kept = entry.fields.get("Rejected")
    if reply is None:
        return entry.text, kept, None
    refuse_a_bare_no(entry, reply)
    accepted, comment = accepts(reply)
    if accepted:
        return entry.text, kept, comment
    if OPTION_PICK.match(reply.strip()):
        raise Refused(f"{entry.id} is an assumption and offers no options. Fix: answer in words, or 'ok' to keep it.")
    text = reply.strip()
    rejected = [old for old in [entry.text, *(kept.split(" | ") if kept else [])] if not same(old, text)]
    return text, " | ".join(rejected) or None, None


def write_all(texts):
    """Replaces every file or none: all are written beside their targets first, then moved into place."""
    staged = []
    try:
        for path, text in texts.items():
            target = path.resolve()
            handle, temporary = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.")
            staged.append((temporary, target))
            with os.fdopen(handle, "w", encoding="utf-8", newline="") as out:
                out.write(text)
            os.chmod(temporary, stat.S_IMODE(target.stat().st_mode))
    except OSError as error:
        for temporary, _ in staged:
            with contextlib.suppress(OSError):
                os.unlink(temporary)
        raise Refused(f"{path}: cannot write ({error.strerror}); nothing was changed. "
                      "Fix: check the permissions of the file and its directory.") from None
    for temporary, target in staged:
        os.replace(temporary, target)


def read_list(path):
    """Returns the numbered lines of a list that was sent, as number -> (entry ID, the rest of the line)."""
    text = Path(path).read_text(encoding="utf-8")
    lines = {}
    for match in filter(None, map(QUESTION_LINE.match, text.split("\n"))):
        if match[1] in lines or match[2] in {entry_id for entry_id, _ in lines.values()}:
            raise Refused(f"{path} has number {match[1]} or entry {match[2]} twice. Fix: pass the list as it was printed.")
        lines[match[1]] = (match[2], match[3])
    if not lines and NOTHING_ASSUMED not in text:
        raise Refused(f"{path}: no numbered lines found. Fix: pass the list 'spectacular.py questions' or 'spectacular.py review' printed.")
    return lines


def reply_text(path):
    return sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")


def list_kind(path, lines):
    asked = {DEFAULT_LINE in rest for _, rest in lines.values()}
    if asked == {True}:
        return "questions"
    if True not in asked:
        return "review"
    raise Refused(f"{path} mixes questions and review lines. Fix: pass the list 'spectacular.py questions' or "
                  "'spectacular.py review' printed, as it was sent.")


def ruled_out(entries, changes, answered):
    """Returns the open questions an answer has made moot.

    A question that depends on another is removed, with every question that depends on it, when that question became a
    Rule by an option outside the letters it names. One the owner answered in this reply stays.
    """
    children = children_of(entries)
    removed = {}
    for entry, state, text, *_ in changes:
        index = option_index(entry, text) if state == "Rule" and entry.state == "Open" else None
        if index is None:
            continue
        for child in children.get(entry.id, []):
            if chr(97 + index) not in child.after()[1] and child.id not in answered:
                removed[child.id] = child
                removed.update(descendants(children, child.id, answered))
    return list(removed.values())


def answered_in_words(entries, changes):
    """Returns the open questions that depend on a question the owner settled in words other than one of its options.

    An assumption has no options left, so a change to one counts as words of the owner's own.
    """
    children = children_of(entries)
    return sorted({child.id for entry, state, text, *_ in changes
                   if state == "Rule" and entry.state in ("Open", "Assumed")
                   and option_index(entry, text) is None and not same(text, entry.text)
                   for child in children.get(entry.id, [])})


def rewrite(changes, removed=()):
    """Replaces each changed entry's lines and deletes each removed entry; changes are (entry, state, text, rejected, comment)."""
    by_path = {}
    for change in [*changes, *((entry, None, None, None, None) for entry in removed)]:
        by_path.setdefault(change[0].path, []).append(change)
    texts = {}
    for path, group in by_path.items():
        lines, eol = read_spec(path)
        for entry, state, text, rejected, comment in sorted(group, key=lambda change: -change[0].start):
            if state is None:
                del lines[entry.start:entry.end]
                continue
            block = [f"## {entry.id} {entry.title}", "", f"{state}: {text}", f"Case: {entry.fields['Case']}"]
            if rejected:
                block.append(f"Rejected: {rejected}")
            if comment:
                block.append(f"Comment: {comment}")
            body_end = entry.end
            while body_end > entry.start + 1 and not lines[body_end - 1].strip():
                body_end -= 1
            lines[entry.start:body_end] = block
        texts[path] = eol.join(lines)
    write_all(texts)


def report(args, result, lines):
    if args.json:
        print(json.dumps(result))
    else:
        for label, key, counted in lines:
            ids = result[key]
            if counted:
                print(f"{label} {len(ids)}" + (f": {' '.join(ids)}" if ids else ""))
            elif ids:
                print(f"{label}: {' '.join(ids)}")
        if result["to_review"]:
            print(f"assumptions for 'spectacular.py review': {result['to_review']}")
    return 0


def answer(args, listed):
    entries = clean_entries(args.dir)
    sent = dict(listed.values()) if listed else {}
    numbers = {number: line[0] for number, line in listed.items()} if listed is not None else None
    if args.reply is None:
        if not args.rest_default:
            raise Refused("no answers given. Fix: pass a file of answers, - for standard input, or --rest-default alone to "
                          "assume the Default of every open question.")
        answers, numbered = {}, set()
    else:
        answers, numbered = read_answers(reply_text(args.reply), numbers)
        if not answers:
            raise Refused("no answers found. Fix: start each answer with its question number or entry ID, such as '3. ...' or 'TAG-3: ...'.")
    by_id = {e.id: e for e in entries}
    unknown = sorted(set(answers) - set(by_id))
    if unknown:
        raise Refused(f"no such entry: {' '.join(unknown)}. Fix: use the IDs 'spectacular.py questions' prints.")
    changes, stale = [], []
    for entry in entries:
        given = answers.get(entry.id)
        if entry.state == "Open" and entry.id in numbered and squash(sent[entry.id]) != squash(as_sent(entry)):
            stale.append(entry.id)
        elif entry.state == "Open" and (given is not None or args.rest_default):
            changes.append((entry, *settle_question(entry, given)))
        elif entry.state == "Assumed" and given is not None and plain(given) not in LEFT_OPEN:
            # A number is a position in a list of questions, and a reply to a review list numbers its lines the same way.
            if entry.id in numbered:
                raise Refused(f"{entry.id} is an assumption, no longer an open question, and its answer is numbered. "
                              f"Fix: if this answers {entry.id}, key it by entry ID ('{entry.id}: ...'); "
                              "if it replies to a review list, apply it with --list and the review list that was sent.")
            # Nothing here shows which text the owner is accepting; the review list does.
            if accepts(given)[0]:
                raise Refused(f"{entry.id} is an assumption, and {given.strip()!r} settles one only at review. "
                              "Fix: answer with the behaviour wanted, or apply the reply with --list and the review list that was sent.")
            changes.append((entry, "Rule", *settle_assumption(entry, given)))
    removed = ruled_out(entries, changes, set(answers) - set(stale))
    in_words = answered_in_words(entries, changes)
    gone = {entry.id for entry in removed}
    changes = [change for change in changes if change[0].id not in gone]
    rewrite(changes, removed)
    touched = {change[0].id for change in changes} | gone
    assumed = [c[0].id for c in changes if c[1] == "Assumed"]
    result = {
        "decided": [c[0].id for c in changes if c[1] == "Rule"],
        "assumed": assumed,
        "not_open": sorted(i for i in answers if i not in touched and i not in stale),
        "changed_since_sent": [i for i in stale if i not in gone],
        "part_open": [c[0].id for c in changes if LEFT_PART_OPEN.search(c[2])],
        "commented": [c[0].id for c in changes if c[4]],
        "removed": sorted(gone),
        "answered_in_words": [i for i in in_words if i not in gone],
        "open": [e.id for e in in_state(entries, "Open") if e.id not in touched],
        "to_review": len(assumed) + sum(e.id not in touched for e in in_state(entries, "Assumed")),
    }
    return report(args, result, [
        ("decided", "decided", True),
        ("assumed", "assumed", False),
        ("not open, left as they are", "not_open", False),
        ("changed since the list was sent, not answered; send 'spectacular.py questions' again", "changed_since_sent", False),
        (PART_OPEN, "part_open", False),
        ("answered with an option or an accepting word and a comment; fold each Comment into its Rule", "commented", False),
        ("removed, since the answer they depend on rules them out", "removed", False),
        (IN_WORDS, "answered_in_words", False),
        ("still open", "open", False),
    ])


def reviewed(args, listed):
    """Settles the assumptions on a review list that was sent. An assumption the list does not show is never settled."""
    entries = clean_entries(args.dir)
    if args.reply is None:
        raise Refused("no reply given. Fix: pass the owner's reply; one that changes nothing, such as 'No changes.', "
                      "approves every line on the list.")
    if args.rest_default:
        raise Refused("--rest-default applies to a question list, not a review list. Fix: leave it out.")
    numbers = {number: line[0] for number, line in listed.items()}
    source = reply_text(args.reply)
    replies = read_answers(source, numbers)[0]
    if not replies and plain(" ".join(line.strip() for line in source.splitlines() if not quoted(line))) not in APPROVES:
        raise Refused("the reply has no numbered or ID-keyed line and is not an approval such as 'No changes.'. "
                      "Fix: number each change by its line on the list, or reply 'No changes.' to approve every line.")
    by_id = {e.id: e for e in entries}
    shown = dict(listed.values())
    unlisted = sorted(set(replies) - set(shown))
    if unlisted:
        raise Refused(f"not on the list that was sent: {' '.join(unlisted)}. Fix: reply only to the lines of that list.")
    changes, settled, kept, stale = [], [], [], []
    for entry_id, line in shown.items():
        entry, reply = by_id.get(entry_id), replies.get(entry_id)
        if entry is None or (entry.state == "Assumed" and squash(line) != squash(as_sent(entry))):
            stale.append(entry_id)
        elif entry.state != "Assumed":
            settled.append(entry_id)
        elif reply is not None and plain(reply) in LEFT_OPEN:
            kept.append(entry_id)
        else:
            changes.append((entry, "Rule", *settle_assumption(entry, reply)))
    in_words = answered_in_words(entries, changes)
    rewrite(changes)
    touched = {change[0].id for change in changes}
    result = {
        "decided": [c[0].id for c in changes],
        "answered_in_words": in_words,
        "not_assumed": settled,
        "left_for_review": kept,
        "changed_since_sent": stale,
        "part_open": [c[0].id for c in changes if LEFT_PART_OPEN.search(c[2])],
        "commented": [c[0].id for c in changes if c[4]],
        "to_review": sum(e.id not in touched for e in in_state(entries, "Assumed")),
    }
    return report(args, result, [
        ("decided", "decided", True),
        ("not assumptions, left as they are", "not_assumed", False),
        ("left open in the reply, still assumptions", "left_for_review", False),
        ("changed since the list was sent, not settled; send 'spectacular.py review' again", "changed_since_sent", False),
        (PART_OPEN, "part_open", False),
        ("accepted with a comment; fold each Comment into its Rule", "commented", False),
        (IN_WORDS, "answered_in_words", False),
    ])


def apply(args):
    if args.list is None:
        return answer(args, None)
    listed = read_list(args.list)
    if list_kind(args.list, listed) == "review":
        return reviewed(args, listed)
    return answer(args, listed)


def git(root, *argv, check=False, errors="replace"):
    try:
        done = subprocess.run(["git", *argv], cwd=root, capture_output=True, encoding="utf-8", errors=errors)
    except FileNotFoundError:
        done = subprocess.CompletedProcess(argv, 127, "", "git is not installed")
    if check and done.returncode:
        raise Refused(f"git {' '.join(argv)} failed: {done.stderr.strip()}. Fix: resolve it and run close again.")
    return done


def close(args):
    """Removes the entries added since the commit the task started from, staged with git; entries that were there stay."""
    root = Path(args.dir)
    if not root.is_dir():
        raise Refused(f"{root}: no such directory. Fix: pass --dir with the spec directory.")
    top = git(root, "rev-parse", "--show-toplevel")
    if top.returncode:
        raise Refused(f"{root}: {top.stderr.strip()}. Fix: close needs git and a branch; commit the spec there first.")
    base = git(root, "rev-parse", "--verify", "--quiet", f"{args.base}^{{commit}}").stdout.strip()
    if not base:
        raise Refused(f"{args.base}: no such commit. Fix: pass the commit the task started from.")
    branch = git(root, "symbolic-ref", "-q", "--short", "HEAD")
    name = branch.stdout.strip()
    if branch.returncode:
        raise Refused("HEAD is detached. Fix: check out the task's branch.")
    remote_default = git(root, "symbolic-ref", "-q", "--short", "refs/remotes/origin/HEAD").stdout.strip()
    defaults = {remote_default.removeprefix("origin/")} if remote_default else {"main", "master"}
    if name in defaults:
        raise Refused(f"HEAD is on the default branch {name}. Fix: --first works on a branch; "
                      "create one from the base and commit the work there.")
    if git(root, "merge-base", "--is-ancestor", base, "HEAD").returncode:
        raise Refused(f"{args.base} is not an ancestor of HEAD. Fix: pass the commit the task started from.")
    if git(root, "rev-list", "--merges", f"{base}..HEAD").stdout.strip():
        raise Refused(f"merge commits follow {args.base}, so their entries would count as the task's. "
                      "Fix: rebase the task onto the branch it merged, and pass the commit it now starts from.")
    if git(root, "rev-parse", "HEAD").stdout.strip() == base:
        raise Refused("nothing is committed since the base. Fix: commit the spec with the work first, so the history keeps it.")
    dirty = (git(root, "status", "--porcelain", "--untracked-files=all", "--", ".").stdout
             + git(root, "ls-files", "--others", "--ignored", "--exclude-standard", "--", "*.md").stdout).strip()
    if dirty:
        raise Refused(f"{root} has changes not committed:\n{dirty}\nFix: commit them, so the history keeps the final spec.")
    entries = clean_entries(root)
    at_base = {name for name in git(root, "ls-tree", "-r", "-z", "--name-only", base, "--", ".").stdout.split("\0") if name.endswith(".md")}
    known = {entry.id for name in at_base for entry in entries_at(root, base, name)}
    added = [entry for entry in entries if entry.id not in known]
    unsettled = [entry.id for entry in added if entry.state != "Rule"]
    if unsettled:
        raise Refused(f"not settled by the owner: {' '.join(unsettled)}. Fix: send the questions or the review list, "
                      "and apply the reply first.")
    added_ids = {entry.id for entry in added}
    cites = re.compile(rf"\b(?:{'|'.join(map(re.escape, sorted(added_ids)))})\b")
    citing = [entry.id for entry in entries if added_ids and entry.id not in added_ids
              and any(cites.search(value) for value in entry.fields.values())]
    if citing:
        raise Refused(f"these entries cite an entry that close removes: {' '.join(citing)}. "
                      "Fix: state the behaviour in words or remove the After line, commit, then run close again.")
    if added:
        top = Path(top.stdout.strip())
        top_dir = top.resolve()
        spec_files = [f":(exclude,literal){path.resolve().relative_to(top_dir).as_posix()}" for path in {entry.path for entry in entries}]
        patterns = [arg for entry in added for arg in ("-e", entry.id)]
        cited = git(top, "grep", "--untracked", "-n", "-w", "-F", *patterns, "--", ".", *spec_files)
        if cited.returncode > 1:
            raise Refused(f"git grep failed: {cited.stderr.strip()}. Fix: resolve it and run close again.")
        if cited.returncode == 0:
            raise Refused(f"these lines cite an entry that close removes:\n{cited.stdout.strip()}\n"
                          "Fix: state the behaviour in words instead of the ID. If a line is unrelated text that matches "
                          "the ID, renumber the entry with a prefix nothing else uses. Commit, then run close again.")
    files = {}
    for entry in added:
        files.setdefault(entry.path, []).append(entry)
    holding_older = {entry.path for entry in entries if entry.id in known}
    kept = [path for path in files if path.relative_to(root).as_posix() in at_base or path in holding_older]
    dropped = [path for path in files if path not in kept]
    removed_files = [str(path) for path in dropped]
    if files:
        originals = {path: path.read_bytes() for path in files}
        try:
            rewrite([], [entry for path in kept for entry in files[path]])
            for path in dropped:
                path.unlink()
            git(root, "add", "--all", "--", *(str(path.relative_to(root)) for path in files), check=True)
        except (Refused, OSError):
            for path, content in originals.items():
                path.write_bytes(content)
            raise
    result = {"removed": [entry.id for entry in added], "removed_files": removed_files}
    if args.json:
        print(json.dumps(result))
    else:
        print(f"removed {len(added)}" + (f": {' '.join(result['removed'])}" if added else ""))
        if removed_files:
            print(f"files removed: {' '.join(removed_files)}")
        print("the removal is staged; commit it with the work.")
    return 0


def main(argv=None):
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--dir", default="specs", help="the directory of spec files (default: specs)")
    shared.add_argument("--json", action="store_true", help="print one JSON value")
    parser = argparse.ArgumentParser(prog="spectacular.py", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", parents=[shared],
                        help="count rules, assumptions and open questions, and report what needs fixing").set_defaults(run=status)
    listing = commands.add_parser("questions", parents=[shared],
                                  help="print each open question whose After question is settled as one numbered line")
    listing.add_argument("--all", action="store_true", help="print every open question, for an owner who answers once")
    listing.set_defaults(run=questions)
    commands.add_parser("review", parents=[shared],
                        help="print every assumption as one numbered line, for the owner to review").set_defaults(run=review)
    applying = commands.add_parser("apply", parents=[shared],
                                   help="apply the owner's reply to a question or review list that was sent; "
                                        "a refused reply changes nothing")
    applying.add_argument("reply", nargs="?",
                          help="the owner's reply, or - for standard input; each answer starts with a list number or an entry ID")
    applying.add_argument("--list", help="the list that was sent, as printed; without it only answers keyed by entry ID apply")
    applying.add_argument("--rest-default", action="store_true",
                          help="also turn every question left unanswered into an assumption of its Default, "
                               "for when the rounds of answers are over")
    applying.set_defaults(run=apply)
    closing = commands.add_parser("close", parents=[shared],
                                  help="remove the entries added since BASE and stage the removal, for a spec used for one task")
    closing.add_argument("--base", required=True, help="the commit the task started from")
    closing.set_defaults(run=close)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except Refused as refusal:
        print(refusal, file=sys.stderr)
        return 2
    except OSError as error:
        print(f"{error.filename}: {error.strerror}. Fix: check the path.", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
