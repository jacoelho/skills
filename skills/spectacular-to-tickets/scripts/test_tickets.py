#!/usr/bin/env python3
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parent / "tickets.py"

IMPORTS = """# Imports

## IMP-1 Import source

Rule: Recipes can be imported from a URL.

## IMP-2 Unreachable URL

Rule: A URL import whose host does not answer is refused with 422.

## IMP-3 Import size

Rule: An import over 1 MB is refused with 413.
"""

RECIPES = """# Recipes

## REC-1 Duplicate names

Rule: The second recipe named "Pancakes" in a group is refused with 409.
"""

OPEN_SEARCH = """
## REC-2 Search terms

Open: A search has several words.
Case: search "lemon beef".
Options: Every word must match. | Any word may match.
Default: Every word must match.
Reason: Usual for recipe search.
"""

PLAN = """# Plan: URL imports

Specs: specs/imports.md

## Interface

POST /imports with {"url": ...}.

## Tickets

- [ ] [Import a recipe from a URL](01-import-from-url.md)
- [ ] [Refuse an unreachable host](02-unreachable-host.md)

## Gaps

- IMP-1 Missing
- IMP-2 Wrong: an unreachable host returns 500.
- IMP-3 Tested: imports_test.go TestImportOverOneMegabyteIsRefused
"""

SKELETON = """# 01: Import a recipe from a URL

Delivers: IMP-1
Tests: tests/acceptance/01

## Acceptance

1. POST /imports with a reachable page returns 201, with the header [UTF-8] charset. [IMP-1]
"""

UNREACHABLE = """# 02: Refuse an unreachable host

Delivers: IMP-2
Tests: tests/acceptance/02

## Acceptance

1. POST /imports with a host that does not answer returns 422. [IMP-2]
"""


DENY_01 = "deny while building: Edit(/.tickets/01-import-from-url.md) Edit(/tests/acceptance/01/**)\n"
DENY_02 = "deny while building: Edit(/.tickets/02-unreachable-host.md) Edit(/tests/acceptance/02/**)\n"
PASSING = "2 tickets, 0 done; 3 entries in scope, 1 recorded Tested\n"


class TicketsTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        self.git("init", "-q", "-b", "main")
        self.write("specs/imports.md", IMPORTS)
        self.write("specs/recipes.md", RECIPES)
        self.write("imports_test.go", "func TestImportOverOneMegabyteIsRefused(t *testing.T) {}\n")
        self.commit()
        self.code = self.head()
        self.write(".tickets/PLAN.md", PLAN)
        self.write(".tickets/01-import-from-url.md", SKELETON)
        self.write(".tickets/02-unreachable-host.md", UNREACHABLE)
        self.commit()
        self.write("tests/acceptance/01/import_test.go", "func TestImport(t *testing.T) {}\n")
        self.commit()
        self.lock01 = self.head()
        self.write("tests/acceptance/02/unreachable_test.go", "func TestUnreachable(t *testing.T) {}\n")
        self.commit()
        self.planned = self.head()

    def replan(self):
        plan = {path.name: path.read_text() for path in (self.root / ".tickets").iterdir()}
        self.git("rm", "-rq", ".tickets")
        self.git("commit", "-qm", "drop the plan")
        for name, text in plan.items():
            self.write(f".tickets/{name}", text)

    def move_tests(self, to):
        self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02", f"Tests: {to}")
        self.commit()

    def reset(self):
        self.git("reset", "-q", "--hard", self.planned)
        self.git("clean", "-qfdx")

    def git(self, *argv, **env):
        return subprocess.run(["git", *argv], cwd=self.root, env={**self.env, **env}, check=True, capture_output=True,
                              text=True).stdout

    def tool_alone(self):
        alone = self.root / "elsewhere/skills/spectacular-to-tickets/scripts/tickets.py"
        alone.parent.mkdir(parents=True)
        shutil.copy(TOOL, alone)
        return alone

    def commit(self, message="plan"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def head(self):
        return self.git("rev-parse", "HEAD").strip()

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def edit(self, name, old, new):
        text = (self.root / name).read_text()
        self.assertIn(old, text)
        self.write(name, text.replace(old, new))

    def run_tool(self, *argv, tool=TOOL, cwd=None):
        run = subprocess.run([sys.executable, str(tool), *argv], cwd=cwd or self.root, env=self.env,
                             capture_output=True, text=True)
        return run.returncode, run.stdout, run.stderr

    def assert_problem(self, text):
        code, out, _ = self.run_tool("check")
        self.assertEqual(code, 1, out)
        self.assertIn(text, out)

    def assert_refused(self, text, *argv, **where):
        code, out, err = self.run_tool(*argv, **where)
        self.assertEqual((code, out), (2, ""), err)
        self.assertIn(text, err)

    def cases(self, cases, check):
        for name, case in cases.items():
            with self.subTest(name):
                self.reset()
                check(*case)


class GateTest(TicketsTest):
    def test_an_open_question_in_scope_stops_check_and_next(self):
        self.write("specs/imports.md", IMPORTS + OPEN_SEARCH.replace("REC-2", "IMP-4"))
        for command in ("check", "next"):
            self.assert_refused("open questions in scope: IMP-4. Fix: settle them with jacoelho:spectacular, "
                                "then run tickets.py again.", command)

    def test_an_open_question_outside_the_plan_scope_does_not_stop_it(self):
        self.write("specs/recipes.md", RECIPES + OPEN_SEARCH)
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_before_a_plan_exists_check_reports_settled_specs_in_the_named_scope(self):
        shutil.rmtree(self.root / ".tickets")
        self.write("specs/recipes.md", RECIPES + OPEN_SEARCH)
        self.assertEqual(self.run_tool("check", "specs/imports.md"),
                         (0, "3 entries in scope, none open; .tickets/PLAN.md does not exist yet.\n", ""))
        self.assert_refused("open questions in scope: REC-2. Fix: settle them with jacoelho:spectacular, "
                            "then run tickets.py again.", "check")

    def test_before_a_plan_exists_a_finding_spectacular_reads_past_stops_only_its_scope(self):
        shutil.rmtree(self.root / ".tickets")
        self.edit("specs/recipes.md", "refused with 409.\n", "refused with 409.\nComment: only within one group.\n")
        self.assertEqual(self.run_tool("check", "specs/imports.md")[0], 0)
        code, out, _ = self.run_tool("check")
        self.assertEqual(code, 1)
        self.assertIn("specs/recipes.md:3: REC-1 was answered with an option and a comment.", out)

    def test_before_a_plan_exists_a_scope_outside_the_specs_is_refused(self):
        shutil.rmtree(self.root / ".tickets")
        self.assert_refused("imports_test.go is not under specs.", "check", "imports_test.go")
        self.assert_refused("specs/none.md does not exist.", "check", "specs/none.md")

    def test_once_a_plan_exists_its_specs_line_is_the_scope(self):
        self.assert_refused("names its scope on its Specs line", "check", "specs/recipes.md")

    def test_next_without_a_plan_is_refused(self):
        shutil.rmtree(self.root / ".tickets")
        self.assert_refused(".tickets/PLAN.md does not exist.", "next")

    def test_an_entry_spectacular_cannot_read_refuses_wherever_it_is(self):
        self.write("specs/recipes.md", RECIPES + "\n## REC-2 Search terms\n\nAssumed: Every word.\nRule: Any word.\n")
        self.assert_refused("REC-2 has Assumed and Rule lines.", "check")

    def test_without_the_spectacular_tool_beside_it_the_tool_refuses_with_a_fix(self):
        self.assert_refused("Fix: install the whole jacoelho plugin", "check", tool=self.tool_alone())

    def test_a_ticket_that_is_not_utf8_is_refused_with_a_fix(self):
        (self.root / ".tickets/02-unreachable-host.md").write_bytes(b"# 02: Caf\xe9\n")
        self.assert_refused("02-unreachable-host.md: not UTF-8 text. Fix: save it as UTF-8.", "check")


class CheckTest(TicketsTest):
    def test_a_plan_that_covers_every_entry_passes(self):
        self.assertEqual(self.run_tool("check"), (0, PASSING, ""))

    def test_an_assumption_the_code_contradicts_must_become_a_question(self):
        self.edit("specs/imports.md", "Rule: A URL import", "Assumed: A URL import")
        self.edit("specs/imports.md", "refused with 422.\n", "refused with 422.\nCase: import from a host that is down.\n")
        self.assert_problem("IMP-2 is an assumption the code contradicts.")
        self.edit(".tickets/PLAN.md", "- IMP-2 Wrong: an unreachable host returns 500.", "- IMP-2 Missing")
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_a_finding_spectacular_reads_past_is_a_problem_only_in_scope(self):
        self.edit("specs/recipes.md", "refused with 409.\n", "refused with 409.\nComment: only within one group.\n")
        self.assertEqual(self.run_tool("check")[0], 0)
        self.edit("specs/imports.md", "imported from a URL.\n", "imported from a URL.\nComment: http and https.\n")
        self.assert_problem("IMP-1 was answered with an option and a comment.")

    def test_each_entry_in_scope_needs_exactly_one_gap_line_with_its_evidence(self):
        tested = "- IMP-3 Tested: imports_test.go TestImportOverOneMegabyteIsRefused"
        self.cases({
            "an entry with no line": (tested + "\n", "", "IMP-3 has no gap line."),
            "a second line": ("- IMP-1 Missing\n", "- IMP-1 Missing\n- IMP-1 Missing\n", "IMP-1 already has a gap line."),
            "an entry outside the named files": ("- IMP-1 Missing\n", "- IMP-1 Missing\n- REC-1 Missing\n",
                                                 "REC-1 is outside the scope the Specs line names."),
            "an ID with no entry": ("- IMP-1 Missing\n", "- IMP-1 Missing\n- IMP-9 Missing\n", "IMP-9 is not an entry"),
            "a wrong entry with no observation": ("- IMP-2 Wrong: an unreachable host returns 500.", "- IMP-2 Wrong",
                                                  "IMP-2 is Wrong with nothing after it."),
            "a partial entry with nothing missing named": ("- IMP-1 Missing", "- IMP-1 Partial",
                                                           "IMP-1 is Partial with nothing after it."),
            "a status the plan does not know": ("- IMP-1 Missing", "- IMP-1 Unverified", "this is not a gap line."),
            "a second gaps section": (tested, tested + "\n\n## Gaps\n\n- REC-1 Missing", "a second '## Gaps' section."),
        }, lambda old, new, problem: (self.edit(".tickets/PLAN.md", old, new), self.assert_problem(problem)))

    def test_the_specs_line_names_spec_files_or_directories_under_specs(self):
        self.cases({
            "nothing": ("Specs: specs/imports.md", "Specs:", "the Specs line names nothing."),
            "an ID with no entry": ("Specs: specs/imports.md", "Specs: specs/imports.md IMP-9", "IMP-9 is not an entry under specs."),
            "entry IDs that leave one out": ("Specs: specs/imports.md", "Specs: IMP-1 IMP-3",
                                             "IMP-2 is outside the scope the Specs line names."),
            "a file outside specs": ("Specs: specs/imports.md", "Specs: imports_test.go", "imports_test.go is not under specs."),
            "a file that does not exist": ("Specs: specs/imports.md", "Specs: specs/import.md", "specs/import.md does not exist."),
            "the specs directory": ("Specs: specs/imports.md", "Specs: specs", "REC-1 has no gap line."),
            "files separated by commas": ("Specs: specs/imports.md", "Specs: specs/imports.md, specs/recipes.md",
                                          "REC-1 has no gap line."),
            "a line below a section": ("Specs: specs/imports.md\n", "## Notes\n\nSpecs: specs/imports.md\n",
                                       "the plan has no Specs line above its first section."),
        }, lambda old, new, problem: (self.edit(".tickets/PLAN.md", old, new), self.assert_problem(problem)))

    def test_the_specs_line_may_name_entries_and_quote_names_in_backticks(self):
        for specs in ("Specs: IMP-1 IMP-2 IMP-3", "Specs: `specs/imports.md`"):
            with self.subTest(specs):
                self.edit(".tickets/PLAN.md", "Specs: specs/imports.md", specs)
                self.assertEqual(self.run_tool("check")[:2], (0, PASSING))
                self.reset()

    def test_a_tested_entry_names_a_tracked_test_file_that_defines_the_test(self):
        tested = "- IMP-3 Tested: imports_test.go TestImportOverOneMegabyteIsRefused"
        def check(new, problem, setup=lambda: None):
            setup()
            self.edit(".tickets/PLAN.md", tested, new)
            self.assert_problem(problem)
        self.cases({
            "no test name": ("- IMP-3 Tested: imports_test.go", "IMP-3 is Tested without a test."),
            "a file that does not exist": ("- IMP-3 Tested: size_test.go TestSize", "names size_test.go, which is not a file."),
            "a markdown file": ("- IMP-3 Tested: specs/imports.md IMP-3", "names specs/imports.md, which is not a test file."),
            "a name the file holds only as a prefix": ("- IMP-3 Tested: imports_test.go TestImportOver",
                                                       "names TestImportOver, which imports_test.go does not define."),
            "a name the file only mentions": ("- IMP-3 Tested: imports_test.go TestSize", "names TestSize, which imports_test.go does not define.",
                                              lambda: (self.write("imports_test.go", "// TestSize covers sizes\n"), self.commit())),
            "a file that is not a test": ("- IMP-3 Tested: imports.go ImportSize", "names imports.go, which is not a test file.",
                                          lambda: (self.write("imports.go", "func ImportSize(n int) {}\n"), self.commit())),
            "a file whose name only contains the word": ("- IMP-3 Tested: inspect.go Inspect", "names inspect.go, which is not a test file.",
                                                         lambda: (self.write("inspect.go", "func Inspect() {}\n"), self.commit())),
            "a probe": ("- IMP-3 Tested: zz_probe_1_test.go TestSize", "names zz_probe_1_test.go, which is a probe.",
                        lambda: self.write("zz_probe_1_test.go", "func TestSize(t *testing.T) {}\n")),
            "a file outside the repository": ("- IMP-3 Tested: ../size_test.go TestSize",
                                              "names ../size_test.go, which is outside the repository."),
            "an untracked file": ("- IMP-3 Tested: size_test.go TestSize", "names size_test.go, which git does not track.",
                                  lambda: self.write("size_test.go", "func TestSize(t *testing.T) {}\n")),
        }, check)

    def test_a_tested_entry_may_name_a_test_defined_by_a_quoted_title(self):
        self.write("web/imports.spec.ts", "it('refuses an import over 1 MB', () => {})\n")
        self.commit()
        self.edit(".tickets/PLAN.md", "imports_test.go TestImportOverOneMegabyteIsRefused",
                  "web/imports.spec.ts refuses an import over 1 MB")
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_a_probe_left_in_the_tree_is_a_problem(self):
        self.write("zz_probe_2_test.go", "func TestProbe(t *testing.T) {}\n")
        self.assert_problem("zz_probe_2_test.go:1: a probe is still in the tree.")

    def test_a_tested_entry_may_quote_its_file_and_test_in_backticks(self):
        self.edit(".tickets/PLAN.md", "imports_test.go TestImportOverOneMegabyteIsRefused",
                  "`imports_test.go` `TestImportOverOneMegabyteIsRefused`")
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_every_missing_wrong_or_partial_entry_is_delivered_by_a_ticket(self):
        def check(gap_old, gap_new, ticket, problem):
            self.edit(".tickets/PLAN.md", gap_old, gap_new)
            (self.root / ".tickets" / ticket).unlink()
            self.edit(".tickets/PLAN.md", f"]({ticket})", "](01-import-from-url.md)")
            self.assert_problem(problem)
        self.cases({
            "wrong": ("Plan:", "Plan:", "02-unreachable-host.md", "IMP-2 is Wrong and no ticket delivers it."),
            "partial": ("- IMP-1 Missing", "- IMP-1 Partial: only http", "01-import-from-url.md",
                        "IMP-1 is Partial and no ticket delivers it."),
        }, check)

    def test_a_ticket_may_deliver_only_entries_in_scope(self):
        self.cases({
            "an entry outside scope": ("Delivers: IMP-1", "Delivers: IMP-1, REC-1", "delivers REC-1, which is not in scope."),
            "a word that is not an ID": ("Delivers: IMP-1", "Delivers: the import", "is not a list of entry IDs."),
        }, lambda old, new, problem: (self.edit(".tickets/01-import-from-url.md", old, new), self.assert_problem(problem)))

    def test_an_acceptance_line_cites_the_entries_it_checks_at_its_end(self):
        self.cases({
            "no citation": ("returns 422. [IMP-2]", "returns 422.", "no acceptance line cites IMP-2."),
            "a longer ID": ("returns 422. [IMP-2]", "returns 422. [IMP-20]", "line 1 cites IMP-20, which is not an entry in scope."),
            "an entry outside scope": ("returns 422. [IMP-2]", "returns 422. [IMP-2, REC-1]",
                                       "line 1 cites REC-1, which is not an entry in scope."),
            "a citation before the end": ("returns 422. [IMP-2]", "returns [IMP-2] 422.", "no acceptance line cites IMP-2."),
        }, lambda old, new, problem: (self.edit(".tickets/02-unreachable-host.md", old, new), self.assert_problem(problem)))
        self.reset()
        self.write(".tickets/02-unreachable-host.md", UNREACHABLE.split("## Acceptance")[0])
        self.assert_problem("the ticket has no numbered lines under '## Acceptance'.")

    def test_the_plan_lists_every_ticket_once_in_number_order(self):
        first, second = "- [ ] [Import a recipe from a URL](01-import-from-url.md)\n", "- [ ] [Refuse an unreachable host](02-unreachable-host.md)\n"
        self.cases({
            "a ticket left out": (second, "", "02-unreachable-host.md is not listed."),
            "a link to no ticket": (second, second + "- [ ] [Retry](03-retry.md)\n", "03-retry.md is not a ticket in .tickets."),
            "a ticket listed twice": (second, second + second, "02-unreachable-host.md is already listed."),
            "a lower number listed later": (first + second, second + first, "01-import-from-url.md is listed after a higher number."),
            "a line without a mark": (second, "- [Refuse an unreachable host](02-unreachable-host.md)\n", "this is not a ticket line."),
        }, lambda old, new, problem: (self.edit(".tickets/PLAN.md", old, new), self.assert_problem(problem)))

    def test_a_ticket_file_is_named_and_headed_with_one_number(self):
        self.cases({
            "a heading that disagrees with the file": (".tickets/01-import-from-url.md", "# 01:", "# 03:",
                                                       "the ticket does not start with '# 01: <title>'."),
            "a missing Delivers line": (".tickets/01-import-from-url.md", "Delivers: IMP-1\n", "",
                                        "the ticket has no 'Delivers:' line."),
        }, lambda path, old, new, problem: (self.edit(path, old, new), self.assert_problem(problem)))
        self.reset()
        self.write(".tickets/notes.md", "# notes\n")
        self.assert_problem("a ticket file is not named NN-slug.md.")
        self.reset()
        self.write(".tickets/1-again.md", SKELETON)
        self.assert_problem("01-import-from-url.md has the same number.")

    def test_open_tickets_hold_at_most_forty_acceptance_lines(self):
        lines = "".join(f"{n}. POST /imports case {n} returns 201. [IMP-1]\n" for n in range(2, 41))
        self.write(".tickets/01-import-from-url.md", SKELETON + lines)
        self.assert_problem("the tickets hold 41 acceptance lines, more than the 40 the owner reviews in one round.")
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.assertEqual(self.run_tool("check")[0], 0)
        self.reset()
        self.write(".tickets/01-import-from-url.md", SKELETON + lines.replace("40. POST /imports case 40 returns 201. [IMP-1]\n", ""))
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_tickets_are_finished_in_number_order(self):
        self.edit(".tickets/PLAN.md", "- [ ] [Refuse", "- [x] [Refuse")
        self.assert_problem("02-unreachable-host.md is marked done below 01-import-from-url.md, which is not.")

    def test_a_finished_ticket_stays_as_it_was_when_marked_done(self):
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.edit(".tickets/01-import-from-url.md", "returns 201", "returns 200")
        self.assertEqual(self.run_tool("check")[0], 0)
        self.edit(".tickets/01-import-from-url.md", "returns 200", "returns 201")
        self.commit()
        self.edit(".tickets/01-import-from-url.md", "returns 201", "returns 200")
        self.assert_problem(".tickets/01-import-from-url.md:1: the ticket changed after it was marked done.")

    def test_a_ticket_that_cannot_be_read_reports_only_its_own_problem(self):
        self.edit(".tickets/02-unreachable-host.md", "# 02:", "# 03:")
        code, out, _ = self.run_tool("check")
        self.assertEqual((code, out.splitlines()), (1, [".tickets/02-unreachable-host.md:1: the ticket does not start with "
                                                        "'# 02: <title>'. Fix: head it with its number from the file name and its title."]))

    def test_an_entry_changed_since_the_plan_was_committed_is_flagged_for_a_new_check(self):
        self.edit("specs/imports.md", "Rule: Recipes can be imported from a URL.", "Rule: Recipes can be imported from a file.")
        self.assertEqual(self.run_tool("check"), (0, PASSING,
                         "warning: IMP-1 changed since .tickets was last committed; lines 01.1 cite it. Check it against "
                         "the code again, and send each line that cites it to the test author, then to the owner.\n"))

    def test_a_changed_title_or_line_of_an_entry_is_flagged(self):
        self.cases({
            "title": ("## IMP-2 Unreachable URL", "## IMP-2 Host that never answers"),
            "case line": ("refused with 422.\n", "refused with 422.\nCase: import from a host that is down.\n"),
        }, lambda old, new: (self.edit("specs/imports.md", old, new),
                             self.assertIn("warning: IMP-2 changed", self.run_tool("check")[2])))

    def test_a_changed_entry_in_a_spec_file_whose_name_has_a_space_is_flagged(self):
        self.git("mv", "specs/imports.md", "specs/url imports.md")
        self.edit(".tickets/PLAN.md", "Specs: specs/imports.md", "Specs: IMP-1 IMP-2 IMP-3")
        self.commit()
        self.edit("specs/url imports.md", "refused with 422", "refused with 424")
        self.assertIn("warning: IMP-2 changed", self.run_tool("check")[2])

    def test_spectacular_warnings_are_shown_only_in_scope(self):
        semicolon = "Assumed: {}; the rest pass.\nCase: a 2 MB page.\n"
        self.edit("specs/imports.md", "Rule: An import over 1 MB is refused with 413.\n",
                  semicolon.format("An import over 1 MB is refused with 413"))
        self.edit("specs/recipes.md", 'Rule: The second recipe named "Pancakes" in a group is refused with 409.\n',
                  semicolon.format("A second recipe with a taken name is refused with 409"))
        self.commit()
        code, out, err = self.run_tool("check")
        self.assertEqual((code, out), (0, PASSING), err)
        self.assertIn("warning: specs/imports.md:", err)
        self.assertIn("IMP-3 Assumed joins clauses with a semicolon.", err)
        self.assertNotIn("REC-1", err)

    def test_a_finished_ticket_edited_before_its_plan_line_was_reworded_is_still_reported(self):
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.commit()
        self.edit(".tickets/01-import-from-url.md", "returns 201", "returns 200")
        self.commit()
        self.edit(".tickets/PLAN.md", "[Import a recipe from a URL]", "[Import one recipe from a URL]")
        self.commit()
        self.assert_problem("the ticket changed after it was marked done.")

    def test_a_probe_deleted_from_the_working_tree_is_not_reported(self):
        self.write("zz_probe_1_test.go", "package x\n")
        self.commit()
        (self.root / "zz_probe_1_test.go").unlink()
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_a_ticket_title_may_hold_brackets(self):
        self.edit(".tickets/PLAN.md", "[Import a recipe from a URL]", "[Import a [beta] recipe from a URL]")
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_a_finding_on_an_entry_outside_a_scope_of_entry_ids_is_left_out(self):
        self.write("specs/imports.md", IMPORTS + "\n## IMP-5 Retry\n\nRule: a\nComment: only once.\n")
        self.edit(".tickets/PLAN.md", "Specs: specs/imports.md", "Specs: IMP-1 IMP-2 IMP-3")
        self.commit()
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))
        self.edit(".tickets/PLAN.md", "Specs: IMP-1 IMP-2 IMP-3", "Specs: IMP-1 IMP-2 IMP-3 IMP-5")
        self.edit(".tickets/PLAN.md", "- IMP-3 Tested", "- IMP-5 Tested: imports_test.go TestImportOverOneMegabyteIsRefused\n- IMP-3 Tested")
        self.assert_problem("IMP-5 was answered with an option and a comment.")

    def test_a_spectacular_tool_that_crashes_is_a_refusal(self):
        alone = self.tool_alone()
        fake = self.root / "elsewhere/skills/spectacular/scripts/spectacular.py"
        fake.parent.mkdir(parents=True)
        fake.write_text("raise SystemExit('cannot read specs/imports.md')\n")
        self.assert_refused("spectacular.py status failed: cannot read specs/imports.md", "check", tool=alone)

    def test_a_changed_entry_in_a_renamed_spec_file_is_flagged(self):
        self.git("mv", "specs/imports.md", "specs/url-imports.md")
        self.edit(".tickets/PLAN.md", "Specs: specs/imports.md", "Specs: specs/url-imports.md")
        self.edit("specs/url-imports.md", "refused with 422", "refused with 424")
        self.assertIn("warning: IMP-2 changed", self.run_tool("check")[2])

    def test_before_a_plan_exists_a_probe_left_in_the_tree_is_a_problem(self):
        shutil.rmtree(self.root / ".tickets")
        self.write("zz_probe_3_test.go", "package x\n")
        code, out, _ = self.run_tool("check", "specs/imports.md")
        self.assertEqual(code, 1, out)
        self.assertIn("zz_probe_3_test.go:1: a probe is still in the tree.", out)

    def test_a_finished_ticket_edited_before_a_merge_into_the_plan_is_still_reported(self):
        base = self.head()
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.commit()
        self.edit(".tickets/01-import-from-url.md", "returns 201", "returns 200")
        self.commit()
        self.git("checkout", "-qb", "side", base)
        self.edit(".tickets/PLAN.md", "## Interface", "## Interface\n\nAlso GET /imports.")
        later = {"GIT_COMMITTER_DATE": "2099-01-01T00:00:00", "GIT_AUTHOR_DATE": "2099-01-01T00:00:00"}
        self.git("commit", "-qam", "side", **later)
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-edit", "side", **later)
        self.assert_problem("the ticket changed after it was marked done.")

    def test_messages_name_the_specs_directory_in_use(self):
        os.rename(self.root / "specs", self.root / "decisions")
        self.edit(".tickets/PLAN.md", "Specs: specs/imports.md", "Specs: decisions/imports.md")
        self.edit(".tickets/PLAN.md", "- IMP-3 Tested", "- IMP-9 Missing\n- IMP-3 Tested")
        code, out, _ = self.run_tool("check", "--specs", "decisions")
        self.assertIn("IMP-9 is not an entry under decisions.", out)

    def test_a_tested_entry_may_name_a_test_an_annotation_marks_in_a_source_file(self):
        self.write("src/imports.rs", "fn import_size() {}\n\n#[cfg(test)]\nmod tests {\n    #[test]\n"
                   "    fn rejects_large_import() {}\n}\n")
        self.commit()
        self.edit(".tickets/PLAN.md", "imports_test.go TestImportOverOneMegabyteIsRefused", "src/imports.rs rejects_large_import")
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))
        self.edit(".tickets/PLAN.md", "src/imports.rs rejects_large_import", "src/imports.rs import_size")
        self.assert_problem("IMP-3 names src/imports.rs, which is not a test file.")

    def test_a_new_plan_after_an_earlier_one_was_deleted_is_not_compared_with_it(self):
        self.git("rm", "-rq", ".tickets")
        self.commit()
        self.write(".tickets/PLAN.md", PLAN)
        self.write(".tickets/01-import-from-url.md", SKELETON)
        self.write(".tickets/02-unreachable-host.md", UNREACHABLE)
        self.edit("specs/imports.md", "Rule: Recipes can be imported from a URL.", "Rule: Recipes can be imported from a file.")
        self.assertEqual(self.run_tool("check")[2], "")

    def test_a_repository_with_no_commits_is_checked_without_history(self):
        shutil.rmtree(self.root / ".git")
        self.git("init", "-q", "-b", "main")
        self.git("add", "-A")
        self.assertEqual(self.run_tool("check"), (0, PASSING, ""))
        self.assertEqual(self.run_tool("next")[1].splitlines()[1],
                         "pass 2 base commit: none yet: commit .tickets/PLAN.md, then run next again.")

    def test_the_tool_runs_only_from_the_top_of_the_repository(self):
        self.assert_refused("tickets.py runs from the top of the repository.", "check", cwd=self.root / "specs")

    def test_a_file_with_a_byte_order_mark_and_dotted_links_is_read(self):
        (self.root / ".tickets/01-import-from-url.md").write_bytes(b"\xef\xbb\xbf" + SKELETON.encode())
        self.edit(".tickets/PLAN.md", "](01-", "](./01-")
        self.assertEqual(self.run_tool("check")[0], 0)


class LockTest(TicketsTest):
    def test_a_ticket_without_a_tests_line_is_a_problem(self):
        self.replan()
        self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02\n", "")
        self.commit()
        self.assert_problem("02-unreachable-host.md:1: the ticket has no 'Tests:' line.")

    def test_a_tests_directory_must_be_one_of_its_own_in_the_repository(self):
        def check(where, message):
            self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02", f"Tests: {where}")
            self.assert_problem(message)
        self.cases({
            "above the repository": ("..", "'Tests: ..' is not a directory of its own in the repository."),
            "outside the repository": ("../elsewhere", "'Tests: ../elsewhere' is not a directory of its own in the repository."),
            "the repository itself": (".", "'Tests: .' overlaps .tickets/."),
            "inside the plan": (".tickets/tests", "'Tests: .tickets/tests' overlaps .tickets/."),
            "holding the plan": ("tests/../.tickets/..", "'Tests: .' overlaps .tickets/."),
            "a glob": ("tests/acceptance/[02]", "'Tests: tests/acceptance/[02]' does not name one directory."),
            "several directories": ("tests/a tests/b", "'Tests: tests/a tests/b' does not name one directory."),
            "a file": ("tests/acceptance/02/unreachable_test.go",
                       "'Tests: tests/acceptance/02/unreachable_test.go' is not a directory of its own in the repository."),
            "inside the specs": ("specs/acceptance", "'Tests: specs/acceptance' overlaps specs/."),
            "inside another ticket's": ("tests/acceptance/01/more",
                                        "'Tests: tests/acceptance/01/more' overlaps tests/acceptance/01/ of 01-import-from-url.md."),
            "holding another ticket's": ("tests/acceptance",
                                         "'Tests: tests/acceptance' overlaps tests/acceptance/01/ of 01-import-from-url.md."),
        }, check)

    def test_the_deny_rule_and_the_lock_name_the_tests_directory_in_one_form(self):
        self.edit(".tickets/01-import-from-url.md", "Tests: tests/acceptance/01", "Tests: tests/x/../acceptance/01/")
        self.assertIn("Edit(/tests/acceptance/01/**)", self.run_tool("next")[1])

    def test_a_ticket_marked_done_before_its_tests_were_committed_is_a_problem(self):
        self.replan()
        self.commit()
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.assert_problem("the ticket is marked done, but its tests in tests/acceptance/01 were never committed.")

    def test_a_test_marked_to_skip_is_warned_about_at_its_line_before_and_after_the_lock(self):
        cases = {
            "go": ("skip_test.go", "func TestA(t *testing.T) {\n\tt.Skipf(\"later\")\n}\n", "t.Skipf("),
            "go handle": ("handle_test.go", "func TestA(tt *testing.T) {\n\ttt.SkipNow()\n}\n", "tt.SkipNow("),
            "go suite": ("suite_test.go", "func (s *Suite) TestA() {\n\ts.T().Skip()\n}\n", "s.T().Skip("),
            "rust": ("skip.rs", "#[test]\n#[ignore]\nfn a() {}\n", "#[ignore"),
            "rust when": ("skip_when.rs", "#[test]\n#[cfg_attr(windows, ignore)]\nfn a() {}\n", "#[cfg_attr(windows, ignore"),
            "typescript": ("skip.test.ts", "import { it } from 'vitest'\nit.skip('a', () => {})\n", "it.skip"),
            "only": ("only.test.tsx", "\ndescribe.only('a', () => {})\n", "describe.only"),
            "typescript when": ("when.test.ts", "\nit.skipIf(process.env.CI)('a', () => {})\n", "it.skipIf"),
            "python": ("test_skip.py", "import pytest\n@pytest.mark.skipif(True, reason='x')\ndef test_a(): pass\n",
                       "pytest.mark.skipif"),
            "java": ("SkipTest.java", "class SkipTest {\n  @Disabled void a() {}\n}\n", "@Disabled"),
            "java when": ("OsTest.java", "class OsTest {\n  @DisabledOnOs(OS.LINUX) void a() {}\n}\n", "@DisabledOnOs"),
            "python module": ("test_mod.py", "import pytest\npytestmark = pytest.mark.skip\n", "pytest.mark.skip"),
            "concurrent": ("concurrent.test.ts", "\ntest.concurrent.skip('a', () => {})\n", "test.concurrent.skip"),
            "jasmine": ("focus.test.ts", "describe('a', () => {\n  fit('b', () => {})\n})\n", "fit("),
            "jasmine inline": ("inline.test.ts", "\ndescribe('a', () => { xit('b', () => {}) })\n", "xit("),
            "go after another receiver": ("line_test.go", "func TestA(t *testing.T) {\n\tdec.Skip(); t.Skip()\n}\n", "t.Skip("),
        }

        def check(name, text, marker):
            self.write(f"tests/acceptance/02/{name}", text)
            warning = (f"warning: tests/acceptance/02/{name}:2: '{marker}' may keep an acceptance test from running. "
                       "Fix: remove it before the lock, or through the dispute route after it.")
            self.assertIn(warning, self.run_tool("check")[2])
            self.commit("dispute\n\nDispute: 02.1")
            self.assertEqual(self.run_tool("check"), (0, PASSING, warning + "\n"))

        self.cases(cases, check)

    def test_a_skip_through_a_testing_handle_from_another_file_is_warned_about_at_its_line(self):
        self.write("tests/acceptance/02/env_test.go", "type env struct{ tb testing.TB }\n")
        self.write("tests/acceptance/02/skip_test.go", "// page\x0cbreak\nfunc TestA(t *testing.T) {\n\tenv{t}.tb.Skip()\n}\n")
        self.assertIn("tests/acceptance/02/skip_test.go:3: 'tb.Skip(' may keep an acceptance test from running.",
                      self.run_tool("check")[2])

    def test_a_skip_marker_in_a_comment_a_string_or_a_file_of_another_kind_is_not_warned_about(self):
        self.write("tests/acceptance/02/notes_test.go", "// t.Skip(\"not yet\")\nfunc TestB(t *testing.T) {\n"
                   "\tdec.Skip() // t.Skip() once IMP-4 lands\n}\n")
        self.write("tests/acceptance/02/fit.test.ts", "const fit = (m) => train(m)\ntest('a', () => { model.fit(data) })\n"
                   "test('b', () => { expect(fit(model)).toBe(1) })\n/*\nit.skip('c')\n*/\n")
        self.write("tests/acceptance/02/test_doc.py", '"""Never call pytest.skip( here."""\n')
        self.write("tests/acceptance/02/glob_test.go", 'var pattern = "**/*.go"\nvar url = "http://x" + "it.skip("\n'
                   "func TestC(t *testing.T) {}\n")
        self.write("tests/acceptance/02/fixture.json", "{\"steps\": \"it.skip(\"}\n")
        self.write("tests/acceptance/02/fixture.rs", "const QUOTE: char = '\"';\nconst SRC: &str = \"\n#[ignore]\nfn a() {}\n\";\n"
                   "#[cfg_attr(feature = \"serde\", derive(Debug))] struct S { ignore: bool }\n")
        self.write("tests/acceptance/02/model.test.ts", "interface Model {\n  fit(data: number[]): void\n}\n"
                   "const fence = `\\`\\`\\`js\nit.skip('c')\n`\n")
        self.commit("dispute\n\nDispute: 02.1")
        self.assertEqual(self.run_tool("check"), (0, PASSING, ""))

    def test_tests_changed_after_their_lock_are_a_problem_committed_or_not(self):
        lock = self.planned[:12]
        changed = f"the tests in tests/acceptance/02 changed after {lock}, which locked them."
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Skip() }")
        self.assert_problem(changed)
        self.commit()
        self.assert_problem(changed)
        self.reset()
        self.write("tests/acceptance/02/extra_test.go", "func TestExtra(t *testing.T) {}\n")
        self.assert_problem(changed)
        self.reset()
        self.write("imports.go", "package imports\n")
        self.commit()
        self.assertEqual(self.run_tool("check")[0], 0)

    def test_a_commit_whose_dispute_trailer_names_a_line_of_the_ticket_approves_the_change(self):
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Log() }")
        self.git("commit", "-qam", "Fix the expected status\n\nDispute: 01.1")
        self.assert_problem("the tests in tests/acceptance/02 changed after")
        self.git("commit", "-q", "--amend", "-m", "Fix the expected status\n\nDispute: 02.0")
        self.assert_problem("the tests in tests/acceptance/02 changed after")
        self.git("commit", "-q", "--amend", "-m", "Fix the expected status\n\nDispute: 02.1, 01.3")
        self.assertEqual(self.run_tool("check")[0], 0)
        disputed = self.head()[:12]
        self.edit("tests/acceptance/02/unreachable_test.go", "t.Log()", "t.Skip()")
        self.assert_problem(f"the tests in tests/acceptance/02 changed after {disputed}, which holds the last approved dispute.")

    def test_a_change_before_a_dispute_is_not_approved_by_it(self):
        lock = self.planned[:12]
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Skip() }")
        self.git("commit", "-qam", "skip")
        self.write("tests/acceptance/02/other_test.go", "func TestOther(t *testing.T) {}\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "fix\n\nDispute: 02.1")
        self.assert_problem(f"the tests in tests/acceptance/02 changed after {lock}, which locked them.")

    def test_a_dispute_from_the_approved_state_approves_after_a_restored_change(self):
        lock = self.planned
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ }")
        self.git("commit", "-qam", "reformat")
        self.git("checkout", lock, "--", "tests/acceptance/02")
        self.git("commit", "-qam", "restore")
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Log() }")
        self.git("commit", "-qam", "fix\n\nDispute: 02.1")
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_moving_the_tests_line_back_to_its_locked_tests_passes(self):
        self.move_tests("tests/acceptance/02b")
        self.write("tests/acceptance/02b/unreachable_test.go", "func TestUnreachable(t *testing.T) {}\n")
        self.commit()
        self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02b", "Tests: tests/acceptance/02")
        self.commit()
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_a_move_is_reported_when_the_tickets_directory_is_absolute(self):
        self.move_tests("tests/acceptance/02b")
        code, out, _ = self.run_tool("check", "--tickets", str(self.root / ".tickets"))
        self.assertIn("the Tests line no longer names tests/acceptance/02, which holds the ticket's locked tests.", out)

    def test_an_uncommitted_move_of_the_tests_line_is_a_problem(self):
        self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02", "Tests: tests/acceptance/02x")
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Skip() }")
        self.assert_problem("the Tests line no longer names tests/acceptance/02, which holds the ticket's locked tests.")

    def test_removing_the_tests_line_when_marking_the_ticket_done_is_a_problem(self):
        self.edit(".tickets/01-import-from-url.md", "Tests: tests/acceptance/01\n", "")
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.commit()
        self.assert_problem("the Tests line no longer names tests/acceptance/01, which holds the ticket's locked tests.")

    def test_an_earlier_tests_line_naming_another_tickets_directory_is_not_its_lock(self):
        self.replan()
        self.commit()
        self.move_tests("tests/acceptance/two")
        self.edit(".tickets/01-import-from-url.md", "Tests: tests/acceptance/01", "Tests: tests/acceptance/02")
        self.commit()
        self.write("tests/acceptance/02/other_test.go", "func TestOther(t *testing.T) {}\n")
        self.commit()
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_an_earlier_tests_line_outside_the_repository_is_passed_over(self):
        self.move_tests("../acceptance/02")
        self.edit(".tickets/02-unreachable-host.md", "Tests: ../acceptance/02", "Tests: tests/acceptance/02")
        self.commit()
        self.assertEqual(self.run_tool("check"), (0, PASSING, ""))

    def test_re_adding_the_plan_while_its_tickets_remain_keeps_the_locks(self):
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Skip() }")
        self.commit()
        plan = (self.root / ".tickets/PLAN.md").read_text()
        self.git("rm", "-q", ".tickets/PLAN.md")
        self.git("commit", "-qm", "drop the plan")
        self.write(".tickets/PLAN.md", plan)
        self.commit()
        self.assert_problem(f"the tests in tests/acceptance/02 changed after {self.planned[:12]}, which locked them.")

    def test_a_finished_ticket_needs_no_tests_line(self):
        self.replan()
        self.edit(".tickets/01-import-from-url.md", "Tests: tests/acceptance/01\n", "")
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.commit()
        self.assertEqual(self.run_tool("check")[:2], (0, "2 tickets, 1 done; 3 entries in scope, 1 recorded Tested\n"))

    def test_moving_the_tests_line_away_from_committed_tests_is_a_problem(self):
        self.move_tests("tests/acceptance/02b")
        self.write("tests/acceptance/02b/unreachable_test.go", "func TestUnreachable(t *testing.T) { t.Fail() }\n")
        self.commit()
        code, out, _ = self.run_tool("check")
        self.assertEqual((code, out), (1, ".tickets/02-unreachable-host.md:4: the Tests line no longer names tests/acceptance/02, "
                                          "which holds the ticket's locked tests. Fix: name tests/acceptance/02 again: a "
                                          "locked test changes only through the dispute route.\n"))

    def test_a_tests_line_may_quote_its_directory_in_backticks(self):
        self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02", "Tests: `tests/acceptance/02`")
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Skip() }")
        self.assert_problem(f"the tests in tests/acceptance/02 changed after {self.planned[:12]}, which locked them.")

    def test_tests_in_the_directory_before_the_plan_are_not_its_lock(self):
        self.replan()
        self.write("tests/kept/size_test.go", "func TestSize(t *testing.T) {}\n")
        self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02", "Tests: tests/kept")
        self.commit()
        self.write("tests/kept/unreachable_test.go", "func TestUnreachable(t *testing.T) {}\n")
        self.commit()
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_a_dispute_trailer_may_end_a_sentence(self):
        self.edit("tests/acceptance/02/unreachable_test.go", "{}", "{ t.Log() }")
        self.git("commit", "-qam", "fix\n\nDispute: 02.1.")
        self.assertEqual(self.run_tool("check")[:2], (0, PASSING))

    def test_a_version_number_in_a_trailer_is_not_a_dispute(self):
        lock = self.lock01[:12]
        self.edit("tests/acceptance/01/import_test.go", "{}", "{ t.Log() }")
        self.git("commit", "-qam", "bump\n\nDispute: go 1.1")
        self.assert_problem(f"the tests in tests/acceptance/01 changed after {lock}, which locked them.")

    def test_tests_committed_with_other_changes_are_a_problem(self):
        self.replan()
        self.edit(".tickets/01-import-from-url.md", "Tests: tests/acceptance/01", "Tests: tests/acceptance/one")
        self.commit()
        self.write("tests/acceptance/one/import_test.go", "func TestImport(t *testing.T) {}\n")
        self.write("imports.go", "package imports\n")
        self.commit()
        self.assert_problem(f"{self.head()[:12]}, which locked the tests in tests/acceptance/one, also changed imports.go.")

    def test_a_second_tests_line_is_a_problem(self):
        self.edit(".tickets/02-unreachable-host.md", "Tests: tests/acceptance/02\n",
                  "Tests: tests/acceptance/02\n\nTests: cover the timeout path.\n")
        self.assert_problem("02-unreachable-host.md:6: a second 'Tests:' line.")


class NextTest(TicketsTest):
    def test_the_lowest_ticket_not_marked_done_is_next_with_the_commit_its_work_starts_from(self):
        first = "01 Import a recipe from a URL (.tickets/01-import-from-url.md)\n"
        self.assertEqual(self.run_tool("next")[:2], (0, first + f"pass 2 base commit: {self.code}\n" + DENY_01))
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        second = "02 Refuse an unreachable host (.tickets/02-unreachable-host.md)\n"
        self.assertEqual(self.run_tool("next")[:2],
                         (0, second + "pass 2 base commit: none yet: commit .tickets/PLAN.md, then run next again.\n" + DENY_02))
        self.write("imports.go", "package imports\n")
        self.commit()
        finished = self.head()
        self.write("later.go", "package imports\n")
        self.commit()
        self.assertEqual(self.run_tool("next")[:2], (0, second + f"pass 2 base commit: {finished}\n" + DENY_02))

    def test_a_finished_ticket_edited_on_the_branch_that_marked_it_is_reported_after_a_merge(self):
        self.git("checkout", "-qb", "side")
        self.edit(".tickets/PLAN.md", "- [ ] [Import a recipe", "- [x] [Import a recipe")
        self.commit()
        self.edit(".tickets/01-import-from-url.md", "returns 201", "returns 200")
        self.commit()
        self.git("checkout", "-q", "main")
        self.write("other.go", "package imports\n")
        self.commit()
        self.git("merge", "-q", "--no-ff", "--no-edit", "side")
        self.assert_problem("the ticket changed after it was marked done.")

    def test_with_every_ticket_done_it_says_to_hand_over_the_review_and_remove_the_plan(self):
        self.edit(".tickets/PLAN.md", "- [ ]", "- [x]")
        self.assertEqual(self.run_tool("next"), (0, "every ticket is done: give the owner the review list of "
                                                    "jacoelho:spectacular, then delete .tickets.\n", ""))


if __name__ == "__main__":
    unittest.main()
