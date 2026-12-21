#!/usr/bin/env python3
"""Check a plan of tickets against the decisions under specs/, and print the ticket to build next.

.tickets/PLAN.md names its scope on a "Specs:" line, as spec files, directories or entry IDs, and gives each entry in
scope one line under "## Gaps": "- ID Done: <test file> <test name>", "- ID Missing", "- ID Wrong: <what the code
does>" or "- ID Partial: <what is missing>". Gap lines record the code as the plan found it and do not change. Each
ticket is .tickets/NN-slug.md, headed "# NN: <title>", with a "Delivers:" line (entry IDs, or none) and numbered lines
under "## Acceptance", each ending with the entry IDs it checks in brackets. PLAN.md links every ticket under
"## Tickets", in number order, as "- [ ] [<title>](NN-slug.md)", and marks a finished one "- [x]".
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

SPECTACULAR = Path(__file__).resolve().parents[2] / "spectacular" / "scripts" / "spectacular.py"
ID = r"[A-Z][A-Z0-9]*-\d+"
GAP = re.compile(rf"^- +({ID}) +(Done|Missing|Wrong|Partial)\b:?\s*(.*?)\s*$")
TICKET_FILE = re.compile(r"^(\d+)-[a-z0-9-]+\.md$")
HEADING = re.compile(r"^# +(\d+): +(\S.*?)\s*$")
FIELD = re.compile(r"^(Specs|Delivers):\s*(.*?)\s*$")
NUMBERED = re.compile(r"^\s*(\d+)[.)]\s+\S")
CITED = re.compile(rf"\[\s*({ID}(?:[\s,]+{ID})*)\s*\]\s*$")
SECTION = re.compile(r"^## +(.*?)\s*$")
LISTED = re.compile(r"^- +\[([ xX])\] +\[(.*)\]\(([^)\s]+)\)\s*$")
TEST_PATH = re.compile(r"(?<![A-Za-z])(?i:tests?|specs?)(?![a-z])|(?<=[a-z])(?:Tests?|Specs?)(?![a-z])")
ANNOTATION = re.compile(r"\s*(?:#\[|@|\[)[^\n]*\b(?i:test)\b")
PROBE = "zz_probe_"
NEEDS_TICKET = ("Missing", "Wrong", "Partial")
MOST_LINES = 40


class Refused(Exception):
    pass


@dataclass
class Problem:
    path: Path
    line: int
    message: str
    fix: str

    def text(self):
        return f"{self.path}:{self.line}: {self.message} Fix: {self.fix}"


@dataclass
class Entry:
    state: str
    path: Path
    title: str
    fields: dict


@dataclass
class Gap:
    id: str
    state: str
    detail: str
    line: int

    def evidence(self):
        return self.detail.split(maxsplit=1)


@dataclass
class Ticket:
    path: Path
    number: int
    title: str
    delivers: list = field(default_factory=list)
    cited: dict = field(default_factory=dict)
    lines: int = 0
    done: bool = False


def read_lines(path):
    try:
        return path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError:
        raise Refused(f"{path}: not UTF-8 text. Fix: save it as UTF-8.") from None


def run_git(*argv):
    return subprocess.run(["git", *argv], capture_output=True, text=True, encoding="utf-8", errors="replace")


def git(*argv):
    run = run_git(*argv)
    if run.returncode:
        raise Refused(f"git {' '.join(argv)} failed: {run.stderr.strip()}")
    return run.stdout


def refuse_outside_top():
    found = run_git("rev-parse", "--show-toplevel")
    if found.returncode:
        raise Refused(f"{found.stderr.strip()} Fix: run tickets.py from the top of a git repository.")
    top = Path(found.stdout.strip()).resolve()
    if top != Path.cwd().resolve():
        raise Refused(f"tickets.py runs from the top of the repository. Fix: cd {top}, then run it again.")


def has_commits():
    return run_git("rev-parse", "--verify", "-q", "HEAD").returncode == 0


def head_fields(lines):
    found = {}
    for number, line in enumerate(lines, 1):
        if SECTION.match(line):
            break
        match = FIELD.match(line)
        if match:
            found[match[1]] = (number, match[2])
    return found


def sections(path, lines, problems):
    """Returns each '## name' section as its heading's line number and its lines, each with its line number."""
    found, body = {}, None
    for number, line in enumerate(lines, 1):
        match = SECTION.match(line)
        if match and match[1] in found:
            problems.append(Problem(path, number, f"a second '## {match[1]}' section.", "merge it into the first."))
            body = None
        elif match:
            found[match[1]] = (number, [])
            body = found[match[1]][1]
        elif body is not None:
            body.append((number, line))
    return found


def spec_status(directory):
    if not SPECTACULAR.is_file():
        raise Refused(f"{SPECTACULAR} does not exist. Fix: install the whole jacoelho plugin: this skill reads specs "
                      "with the tool of jacoelho:spectacular.")
    run = subprocess.run([sys.executable, str(SPECTACULAR), "status", "--json", "--dir", str(directory)],
                         capture_output=True, text=True, encoding="utf-8")
    try:
        if run.returncode in (0, 1):
            return json.loads(run.stdout)
    except json.JSONDecodeError:
        pass
    raise Refused(f"spectacular.py status failed: {run.stderr.strip() or f'it exited {run.returncode}.'}")


def problem_of(finding):
    return Problem(Path(finding["path"]), finding["line"], finding["message"], finding["fix"])


@dataclass
class Specs:
    entries: dict
    findings: list
    warnings: list


def read_specs(directory):
    """Returns every entry under directory, the findings of spectacular.py that do not stop it reading them, and its
    warnings."""
    status = spec_status(directory)
    blocking = [problem_of(f).text() for f in status["findings"] if f["blocking"]]
    if blocking:
        raise Refused("\n".join(blocking) + f"\nspectacular.py cannot read past these in {directory}.")
    entries = {e["id"]: Entry(e["state"], Path(e["path"]).resolve(), e["title"], e["fields"]) for e in status["entries"]}
    return Specs(entries, status["findings"], status["warnings"])


def in_scope(findings, scope, entries):
    """Returns as problems the findings on an entry in scope, and those on no entry in a file that holds one."""
    files = {entries[entry_id].path for entry_id in scope}
    return [problem_of(f) for f in findings
            if f["entry"] in scope or f["entry"] is None and Path(f["path"]).resolve() in files]


def scoped_findings(specs, scope):
    refuse_open(scope, specs.entries)
    warn(warning.text() for warning in in_scope(specs.warnings, scope, specs.entries))
    return in_scope(specs.findings, scope, specs.entries)


def scope_of(names, entries, directory):
    """Returns the IDs of the named entries and of the entries in the named spec files and directories, and what is
    wrong with the names."""
    root, scope, wrong = Path(directory).resolve(), set(), []
    for name in names:
        if re.fullmatch(ID, name):
            if name in entries:
                scope.add(name)
            else:
                wrong.append(f"{name} is not an entry under {directory}.")
            continue
        path = Path(name).resolve()
        inside = {entry_id for entry_id, entry in entries.items() if entry.path.is_relative_to(path)}
        if not path.exists():
            wrong.append(f"{name} does not exist.")
        elif not path.is_relative_to(root):
            wrong.append(f"{name} is not under {directory}.")
        elif not inside:
            wrong.append(f"{name} holds no spec entries.")
        scope |= inside
    return scope, wrong


def refuse_open(scope, entries):
    opened = sorted(entry_id for entry_id in scope if entries[entry_id].state == "Open")
    if opened:
        raise Refused(f"open questions in scope: {' '.join(opened)}. Fix: settle them with jacoelho:spectacular, "
                      "then run tickets.py again.")


def words(value):
    return value.replace(",", " ").split()


def read_scope(plan, lines, entries, directory, problems):
    fields = head_fields(lines)
    if "Specs" not in fields:
        problems.append(Problem(plan, 1, "the plan has no Specs line above its first section.",
                                "name its scope there, such as 'Specs: specs/imports.md'."))
        return set()
    number, value = fields["Specs"]
    names = words(value.replace("`", ""))
    if not names:
        problems.append(Problem(plan, number, "the Specs line names nothing.", "name the spec files in scope."))
    scope, wrong = scope_of(names, entries, directory)
    problems.extend(Problem(plan, number, message, f"name spec files, directories or entry IDs under {directory}.")
                    for message in wrong)
    return scope


def read_gaps(plan, parts, entries, scope, directory, problems):
    if "Gaps" not in parts:
        problems.append(Problem(plan, 1, "the plan has no '## Gaps' section.",
                                "give each entry in scope one line there, such as '- IMP-1 Missing'."))
        return {}
    start, body = parts["Gaps"]
    gaps, named = {}, set()
    for number, line in body:
        if not line.strip():
            continue
        match = GAP.match(line)
        if match:
            named.add(match[1])
        else:
            problems.append(Problem(plan, number, "this is not a gap line.",
                                    "write '- ID Done: <test file> <test name>', '- ID Missing', "
                                    "'- ID Wrong: <what the code does>' or '- ID Partial: <what is missing>'."))
            continue
        gap = Gap(match[1], match[2], match[3].replace("`", ""), number)
        if gap.id in gaps:
            problems.append(Problem(plan, number, f"{gap.id} already has a gap line.", "keep one line per entry."))
        elif gap.id not in entries:
            problems.append(Problem(plan, number, f"{gap.id} is not an entry under {directory}.",
                                    "remove the line, or correct the ID."))
        elif gap.id not in scope:
            problems.append(Problem(plan, number, f"{gap.id} is outside the scope the Specs line names.",
                                    "add it or its file to the Specs line, or remove the line."))
        elif gap.state == "Done" and len(gap.evidence()) < 2:
            problems.append(Problem(plan, number, f"{gap.id} is Done without a test.",
                                    f"write '- {gap.id} Done: <test file> <test name>'."))
        elif gap.state in ("Wrong", "Partial") and not gap.detail:
            needed = "what the code does instead" if gap.state == "Wrong" else "what is missing"
            problems.append(Problem(plan, number, f"{gap.id} is {gap.state} with nothing after it.",
                                    f"add {needed} after a colon."))
        elif gap.state == "Wrong" and entries[gap.id].state == "Assumed":
            problems.append(Problem(plan, number, f"{gap.id} is an assumption the code contradicts.",
                                    "ask it as an open question with jacoelho:spectacular, with what the code does "
                                    "as its default."))
        else:
            gaps[gap.id] = gap
    for entry_id in sorted(scope - named):
        problems.append(Problem(plan, start, f"{entry_id} has no gap line.", "check it against the code and add its line."))
    return gaps


def definition(text, test):
    name = re.escape(test)
    return re.search(rf"(?<![\w.]){name}\s*\(|[\"'`]{name}[\"'`]", text)


def annotated(text, found):
    """Whether an annotation such as Rust's #[test] or JUnit's @Test marks the definition found, on its line or the
    three before it."""
    return any(ANNOTATION.match(line) for line in text[:found.start()].splitlines()[-4:])


def check_done(plan, gaps, excluded, problems):
    top, candidates = Path.cwd().resolve(), {}
    for gap in gaps.values():
        if gap.state != "Done":
            continue
        name, test = gap.evidence()
        path = Path(name).resolve()
        text = path.read_text(encoding="utf-8", errors="replace") if path.is_relative_to(top) and path.is_file() else ""
        found = definition(text, test)
        if not path.is_relative_to(top):
            problems.append(Problem(plan, gap.line, f"{gap.id} names {name}, which is outside the repository.",
                                    "name a test file in this repository."))
        elif not path.is_file():
            problems.append(Problem(plan, gap.line, f"{gap.id} names {name}, which is not a file.",
                                    "name the test file, then the test, such as 'Done: imports_test.go TestImportSize'."))
        elif PROBE in path.name:
            problems.append(Problem(plan, gap.line, f"{gap.id} names {name}, which is a probe.",
                                    "keep the test in a file that follows the project's naming, and name that file."))
        elif path.suffix == ".md" or any(path.is_relative_to(root) for root in excluded) \
                or not (TEST_PATH.search(str(path.relative_to(top))) or found and annotated(text, found)):
            problems.append(Problem(plan, gap.line, f"{gap.id} names {name}, which is not a test file.",
                                    "name the file of tests that asserts the entry: its path says test or spec, or an "
                                    "annotation such as #[test] or @Test marks the test."))
        else:
            candidates[gap.id] = (os.path.relpath(path), test, found)
    tracked = set(git("ls-files", "-z", "--", *{n for n, _, _ in candidates.values()}).split("\0")) if candidates else set()
    for entry_id, (name, test, found) in candidates.items():
        line = gaps[entry_id].line
        if name not in tracked:
            problems.append(Problem(plan, line, f"{entry_id} names {name}, which git does not track.",
                                    f"git add {name}, so the test is part of the repository."))
        elif not found:
            problems.append(Problem(plan, line, f"{entry_id} names {test}, which {name} does not define.",
                                    "give the test's name as the file defines it: followed by '(', or in quotes."))


def read_ticket(path, scope, problems):
    name = TICKET_FILE.match(path.name)
    if not name:
        problems.append(Problem(path, 1, "a ticket file is not named NN-slug.md.", "rename it, such as 03-import-from-url.md."))
        return None
    lines = read_lines(path)
    first = next(((n, line) for n, line in enumerate(lines, 1) if line.strip()), (1, ""))
    heading = HEADING.match(first[1])
    if not heading or int(heading[1]) != int(name[1]):
        problems.append(Problem(path, first[0], f"the ticket does not start with '# {name[1]}: <title>'.",
                                "head it with its number from the file name and its title."))
        return None
    ticket = Ticket(path, int(name[1]), heading[2])
    fields = head_fields(lines)
    if "Delivers" not in fields:
        problems.append(Problem(path, first[0], "the ticket has no 'Delivers:' line.",
                                "add one under the heading, or 'Delivers: none'."))
    else:
        number, value = fields["Delivers"]
        none, tokens = value.lower() == "none", words(value)
        if not none and (not tokens or any(not re.fullmatch(ID, token) for token in tokens)):
            problems.append(Problem(path, number, f"'Delivers: {value}' is not a list of entry IDs.",
                                    "list them separated by spaces, or write 'Delivers: none'."))
        elif not none:
            ticket.delivers = tokens
    acceptance = sections(path, lines, problems).get("Acceptance", (0, []))[1]
    for number, line in acceptance:
        numbered = NUMBERED.match(line)
        if not numbered:
            continue
        ticket.lines += 1
        cited = CITED.search(line)
        for entry_id in re.findall(ID, cited[1]) if cited else []:
            if entry_id not in scope:
                problems.append(Problem(path, number, f"line {numbered[1]} cites {entry_id}, which is not an entry in scope.",
                                        "cite entries in the scope the plan names."))
            ticket.cited.setdefault(entry_id, []).append(int(numbered[1]))
    if not ticket.lines:
        problems.append(Problem(path, first[0], "the ticket has no numbered lines under '## Acceptance'.",
                                "add the Design lines that say when it is done."))
    return ticket


def listed(line):
    match = LISTED.match(line)
    return (os.path.normpath(match[3]), match[1] != " ") if match else None


def read_list(plan, parts, tickets, problems):
    """Marks each finished ticket done, and reports tickets the list leaves out, repeats, misorders or
    invents."""
    if "Tickets" not in parts:
        problems.append(Problem(plan, 1, "the plan has no '## Tickets' section.",
                                "link each ticket there in number order, such as '- [ ] [Import from a URL](01-import.md)'."))
        return
    start, body = parts["Tickets"]
    by_name, seen, last, waiting = {ticket.path.name: ticket for ticket in tickets}, set(), 0, None
    for number, line in body:
        if not line.strip():
            continue
        link = listed(line)
        if not link:
            problems.append(Problem(plan, number, "this is not a ticket line.",
                                    "write '- [ ] [<title>](NN-slug.md)', or '- [x]' for a finished ticket."))
            continue
        name, done = link
        ticket = by_name.get(name)
        if ticket is None:
            problems.append(Problem(plan, number, f"{name} is not a ticket in {plan.parent}.",
                                    "link a ticket file that exists, or remove the line."))
        elif name in seen:
            problems.append(Problem(plan, number, f"{name} is already listed.", "keep one line per ticket."))
        else:
            if ticket.number < last:
                problems.append(Problem(plan, number, f"{name} is listed after a higher number.",
                                        "list the tickets in number order."))
            seen.add(name)
            last = ticket.number
            if done:
                ticket.done = True
                if waiting:
                    problems.append(Problem(plan, number, f"{name} is marked done below {waiting}, which is not.",
                                            f"build the tickets in order: finish {waiting} first, or unmark {name}."))
            elif waiting is None:
                waiting = name
    for name in sorted(by_name.keys() - seen):
        problems.append(Problem(plan, start, f"{name} is not listed.", "add a line for it, in number order."))


def marked_by_commit(plan):
    """Returns, newest first, each commit that changed the plan with the ticket files its plan marks done."""
    if not has_commits():
        return []
    shown = f"./{os.path.relpath(plan)}"
    return [(commit, {link for link, done in filter(None, map(listed, run_git("show", f"{commit}:{shown}").stdout.splitlines()))
                      if done})
            for commit in git("log", "--format=%H", "--", str(plan)).split()]


def first_marked(marks, name):
    return next((commit for commit, marked in reversed(marks) if name in marked), None)


def check_finished(tickets, marks, problems):
    """Reports each finished ticket that differs from any commit whose plan marks it done, so the check does not depend
    on which line of a merged history holds the mark."""
    finished = {ticket.path.name: ticket for ticket in tickets if ticket.done}
    for commit, marked in marks:
        paths = [str(finished[name].path) for name in marked & finished.keys()]
        for changed in git("diff", "-z", "--name-only", commit, "--", *paths).split("\0") if paths else []:
            if not changed:
                continue
            ticket = finished.pop(Path(changed).name)
            problems.append(Problem(ticket.path, 1, "the ticket changed after it was marked done.",
                                    f"restore it with 'git checkout {first_marked(marks, ticket.path.name)[:12]} -- "
                                    f"{ticket.path}', and put the new work in a new ticket."))


def probe_problems():
    listed = git("ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", f":(glob)**/*{PROBE}*")
    return [Problem(Path(name), 1, "a probe is still in the tree.", "delete it: probes are not kept.")
            for name in sorted(listed.split("\0")) if name and Path(name).exists()]


def changed_since_plan(root, scope, entries, directory):
    """Returns the entries in scope whose title or lines differ from the last commit that changed the plan."""
    if not has_commits():
        return []
    base = git("log", "-1", "--format=%H", "--", str(root)).strip()
    if not base or run_git("cat-file", "-e", f"{base}:./{os.path.relpath(root / 'PLAN.md')}").returncode:
        return []
    if run_git("diff", "--quiet", base, "--", str(directory)).returncode == 0:
        return []
    earlier_files = [name for name in git("ls-tree", "-r", "-z", "--name-only", base, "--", str(directory)).split("\0")
                     if name.endswith(".md")]
    with tempfile.TemporaryDirectory() as earlier:
        for index, name in enumerate(earlier_files):
            (Path(earlier) / f"{index}-{Path(name).name}").write_text(git("show", f"{base}:{name}"), encoding="utf-8")
        before = {e["id"]: (e["title"], e["fields"]) for e in spec_status(earlier)["entries"]}
    return sorted(entry_id for entry_id in scope
                  if entry_id in before and before[entry_id] != (entries[entry_id].title, entries[entry_id].fields))


def survey(args, specs, plan):
    entries, root = specs.entries, Path(args.tickets)
    problems = []
    lines = read_lines(plan)
    scope = read_scope(plan, lines, entries, args.specs, problems)
    if problems:
        return problems, [], {}
    problems.extend(scoped_findings(specs, scope))
    parts = sections(plan, lines, problems)
    gaps = read_gaps(plan, parts, entries, scope, args.specs, problems)
    tickets, numbered, unreadable = [], {}, False
    for path in sorted(root.glob("*.md")):
        if path.name == "PLAN.md":
            continue
        ticket = read_ticket(path, scope, problems)
        if ticket is None:
            unreadable = True
            continue
        if ticket.number in numbered:
            problems.append(Problem(path, 1, f"{numbered[ticket.number].path.name} has the same number.",
                                    "give each ticket its own number."))
        numbered.setdefault(ticket.number, ticket)
        tickets.append(ticket)
        for entry_id in ticket.delivers:
            if entry_id not in scope:
                problems.append(Problem(path, 1, f"the ticket delivers {entry_id}, which is not in scope.",
                                        "deliver only entries in the scope the plan names."))
            elif entry_id not in ticket.cited:
                problems.append(Problem(path, 1, f"no acceptance line cites {entry_id}.",
                                        f"end a Design line that checks it with [{entry_id}], or drop it from Delivers."))
    if unreadable:
        return problems, [], gaps
    delivered = {entry_id for ticket in tickets for entry_id in ticket.delivers}
    for gap in gaps.values():
        if gap.state in NEEDS_TICKET and gap.id not in delivered:
            problems.append(Problem(plan, gap.line, f"{gap.id} is {gap.state} and no ticket delivers it.",
                                    "add it to a ticket's Delivers line."))
    read_list(plan, parts, tickets, problems)
    total = sum(ticket.lines for ticket in tickets if not ticket.done)
    if total > MOST_LINES:
        problems.append(Problem(plan, 1, f"the tickets hold {total} acceptance lines, more than the {MOST_LINES} "
                                "the owner reviews in one round.",
                                "merge lines, or plan fewer entries at a time: name spec files or entry IDs on the "
                                "Specs line."))
    check_done(plan, gaps, (root.resolve(), Path(args.specs).resolve()), problems)
    check_finished(tickets, marked_by_commit(plan), problems)
    problems.extend(probe_problems())
    tickets.sort(key=lambda t: t.number)
    for entry_id in changed_since_plan(root, scope, entries, args.specs):
        citing = [f"{t.number:02d}.{n}" for t in tickets if not t.done for n in t.cited.get(entry_id, [])]
        warn([f"{entry_id} changed since {root} was last committed"
              + (f"; lines {' '.join(citing)} cite it" if citing else "")
              + ". Check it against the code again, and send each line that cites it to the test author, then to "
              "the owner."])
    return problems, tickets, gaps


def report(problems):
    for problem in problems:
        print(problem.text())


def warn(messages):
    for message in messages:
        print(f"warning: {message}", file=sys.stderr)


def check(args):
    refuse_outside_top()
    specs = read_specs(args.specs)
    plan = Path(args.tickets) / "PLAN.md"
    if not plan.is_file():
        scope, wrong = scope_of(args.spec or [args.specs], specs.entries, args.specs)
        if wrong:
            raise Refused("\n".join(wrong) + f" Fix: name spec files, directories or entry IDs under {args.specs}.")
        problems = scoped_findings(specs, scope) + probe_problems()
        report(problems)
        if problems:
            return 1
        print(f"{len(scope)} entries in scope, none open; {plan} does not exist yet.")
        return 0
    if args.spec:
        raise Refused(f"{plan} names its scope on its Specs line. Fix: run check without arguments, or edit that line.")
    problems, tickets, gaps = survey(args, specs, plan)
    report(problems)
    if problems:
        return 1
    finished = sum(ticket.done for ticket in tickets)
    done = sum(gap.state == "Done" for gap in gaps.values())
    print(f"{len(tickets)} tickets, {finished} done; {len(gaps)} entries in scope, {done} recorded Done")
    return 0


def pass_two_base(plan, tickets, ticket):
    """Returns the commit the ticket's work starts from: the one that marked the ticket before it done, or for the first
    ticket the one before the plan was added."""
    earlier = [t for t in tickets if t.number < ticket.number]
    if earlier:
        return first_marked(marked_by_commit(plan), earlier[-1].path.name) or f"none yet: commit {plan}, then run next again."
    added = git("log", "-1", "--diff-filter=A", "--format=%H %P", "--", str(plan)).split() if has_commits() else []
    if not added:
        return f"none yet: commit {plan}, then run next again."
    return added[1] if len(added) > 1 else f"none: {plan} was added in the first commit."


def next_ticket(args):
    refuse_outside_top()
    specs = read_specs(args.specs)
    plan = Path(args.tickets) / "PLAN.md"
    if not plan.is_file():
        raise Refused(f"{plan} does not exist. Fix: plan the tickets as jacoelho:spectacular-to-tickets describes.")
    problems, tickets, _ = survey(args, specs, plan)
    report(problems)
    if problems:
        return 1
    waiting = [ticket for ticket in tickets if not ticket.done]
    if waiting:
        print(f"{waiting[0].number:02d} {waiting[0].title} ({waiting[0].path})")
        print(f"pass 2 base commit: {pass_two_base(plan, tickets, waiting[0])}")
    else:
        print(f"every ticket is done: give the owner the review list of jacoelho:spectacular, then delete {args.tickets}.")
    return 0


def main(argv=None):
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("--tickets", default=".tickets", help="the directory of the plan and tickets (default: .tickets)")
    shared.add_argument("--specs", default="specs", help="the directory of spec files (default: specs)")
    parser = argparse.ArgumentParser(prog="tickets.py", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    checking = commands.add_parser("check", parents=[shared],
                                   help="check the plan and tickets against specs/, and report what to fix")
    checking.add_argument("spec", nargs="*",
                          help="before a plan exists: the spec files, directories or entry IDs in scope (default: all)")
    checking.set_defaults(run=check)
    commands.add_parser("next", parents=[shared],
                        help="print the ticket to build next and the base commit for its tests").set_defaults(run=next_ticket)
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
