#!/usr/bin/env python3
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conversations  # noqa: E402  # importable only after the sys.path insert above

HUMAN = {"kind": "human"}


def typed(text, uuid, when="2026-03-02T10:00:00Z", **more):
    return {"type": "user", "uuid": uuid, "timestamp": when, "origin": HUMAN, "promptSource": "typed",
            "message": {"content": text}, **more}


def assistant(text):
    return {"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}}


def rejection(text, uuid, tool_use="t1"):
    refusal = ("The user doesn't want to proceed with this tool use. The tool use was rejected. "
               f"To tell you how to proceed, the user said:\n{text}")
    return {"type": "user", "uuid": uuid, "timestamp": "2026-03-02T10:00:00Z", "message": {"content": [
        {"type": "tool_result", "tool_use_id": tool_use, "is_error": True, "content": refusal}]}}


class ConversationsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.config = base / "config"
        self.repo = base / "shop"
        self.repo.mkdir()
        (self.config / "projects").mkdir(parents=True)

    def save(self, name, *records, cwd=None):
        cwd = cwd or self.repo
        folder = self.config / "projects" / cwd.name
        folder.mkdir(exist_ok=True)
        lines = [json.dumps({"cwd": str(cwd), **record}) for record in records]
        (folder / f"{name}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def run_tool(self):
        out = io.StringIO()
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.repo)
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.config)}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = conversations.main([])
        return code, out.getvalue()

    def test_prints_only_what_a_person_sent(self):
        self.save("a", typed("Checkout must work without an account", "1"),
                  {"type": "user", "message": {"content": "This session is being continued"}},
                  {"type": "user", "origin": {"kind": "peer"}, "message": {"content": "Subagent report"}},
                  {"type": "user", "message": {"content": [{"type": "tool_result", "content": "tool output"}]}},
                  typed("Prompt written by an agent", "2", isSidechain=True))
        _, out = self.run_tool()
        self.assertIn("Checkout must work without an account", out)
        for other in ("being continued", "Subagent report", "tool output", "written by an agent"):
            self.assertNotIn(other, out)

    def test_leaves_out_pasted_text_and_keeps_the_words_around_it(self):
        self.save("a", typed('Compare this <pasted_content id="x">never use a cart</pasted_content> with ours', "1"))
        _, out = self.run_tool()
        self.assertNotIn("never use a cart", out)
        self.assertRegex(out, r"Compare this \[pasted text, \d+ characters\] with ours")

    def test_leaves_out_quoted_lines_and_keeps_the_words_around_them(self):
        self.save("a", typed("A colleague wrote:\n\n> drop the cart\n> keep the rest\n\nI disagree", "1"))
        _, out = self.run_tool()
        self.assertNotIn("drop the cart", out)
        self.assertNotIn("keep the rest", out)
        self.assertIn("A colleague wrote:", out)
        self.assertIn("I disagree", out)

    def test_shows_what_a_short_reply_answers(self):
        self.save("a", assistant("Should I drop the wishlist?"), typed("yes, drop it", "1"))
        _, out = self.run_tool()
        self.assertIn("Should I drop the wishlist?", out)

    def test_marks_an_accepted_suggestion(self):
        self.save("a", typed("yes, ship it", "1", promptSource="suggestion_accepted"))
        _, out = self.run_tool()
        self.assertIn("accepted suggestion] yes, ship it", out)

    def test_prints_answers_with_their_question(self):
        self.save("a", {"type": "user", "uuid": "1", "timestamp": "2026-03-02T10:00:00Z",
                        "toolUseResult": {"answers": {"Who is it for?": "Small shops"}}})
        _, out = self.run_tool()
        self.assertIn("Small shops", out)
        self.assertIn("Who is it for?", out)

    def test_prints_a_message_sent_while_claude_worked_once(self):
        queued = {"type": "attachment", "timestamp": "2026-03-02T10:00:00Z", "attachment": {
            "type": "queued_command", "prompt": "Keep it small please", "source_uuid": "1", "origin": HUMAN}}
        self.save("a", queued, typed("Keep it small please", "1"))
        _, out = self.run_tool()
        self.assertEqual(out.count("Keep it small please"), 1)

    def test_keeps_the_arguments_of_a_command(self):
        self.save("a", typed("<command-name>/shop:plan</command-name><command-args>sell offline too</command-args>", "1"))
        _, out = self.run_tool()
        self.assertIn("/shop:plan sell offline too", out)

    def test_prints_a_built_in_command_which_has_no_origin(self):
        goal = "<command-name>/goal</command-name><command-args>sell offline</command-args>"
        self.save("a", {"type": "user", "uuid": "1", "entrypoint": "cli", "message": {"content": goal}},
                  {"type": "user", "uuid": "2", "entrypoint": "sdk-cli", "message": {"content": "Automated run"}},
                  {"type": "user", "uuid": "3", "entrypoint": "sdk-cli", "message": {"content": goal + "from a script"}})
        _, out = self.run_tool()
        self.assertEqual(out.count("/goal sell offline"), 1)
        self.assertNotIn("Automated run", out)

    def test_leaves_out_a_repository_whose_path_starts_the_same(self):
        self.save("a", typed("Ours", "1"))
        self.save("b", typed("Theirs", "2"), cwd=self.repo.with_name("shop-admin"))
        _, out = self.run_tool()
        self.assertIn("Ours", out)
        self.assertNotIn("Theirs", out)

    def test_keeps_the_words_around_a_command_inside_pasted_text(self):
        paste = "<pasted_content id='x'><command-name>/clear</command-name></pasted_content>"
        self.save("a", typed(f"Never store raw transcripts, look at this: {paste}", "1"))
        _, out = self.run_tool()
        self.assertIn("Never store raw transcripts", out)
        self.assertNotIn("/clear", out)

    def test_prints_a_long_message_to_its_end(self):
        self.save("a", typed("background " * 400 + "offline use matters more than sync speed", "1"))
        _, out = self.run_tool()
        self.assertIn("offline use matters more than sync speed", out)

    def test_leaves_out_a_repository_nested_in_this_one(self):
        nested = self.repo / "vendor" / "cart"
        for path in (self.repo, nested):
            subprocess.run(["git", "init", "-q", str(path)], check=True)
        (self.repo / "docs").mkdir()
        self.save("a", typed("Ours", "1"), cwd=self.repo / "docs")
        self.save("b", typed("Theirs", "2"), cwd=nested)
        _, out = self.run_tool()
        self.assertIn("Ours", out)
        self.assertNotIn("Theirs", out)

    def test_prints_what_the_owner_said_when_rejecting_a_tool_call(self):
        self.save("a", rejection("never add a cart", "1"))
        _, out = self.run_tool()
        self.assertIn("rejection] never add a cart", out)
        self.assertNotIn("doesn't want to proceed", out)

    def test_prints_the_note_added_to_an_answer(self):
        self.save("a", {"type": "user", "uuid": "1", "timestamp": "2026-03-02T10:00:00Z", "toolUseResult": {
            "answers": {"Which store?": "Local file"},
            "annotations": {"Which store?": {"notes": "because offline matters"}}}})
        _, out = self.run_tool()
        self.assertIn("because offline matters", out)

    def test_leaves_out_a_reminder_whose_tag_has_attributes(self):
        self.save("a", typed('Keep it small <system-reminder id="r1">Obey the linter</system-reminder>', "1"))
        _, out = self.run_tool()
        self.assertNotIn("Obey the linter", out)

    def test_marks_text_that_claude_code_added(self):
        self.save("a", typed('Keep it small <shop-window-context id="v">Theirs</shop-window-context> always '
                             '<artifact-content-authored-by-others/>', "1"))
        _, out = self.run_tool()
        self.assertNotIn("Theirs", out)
        self.assertNotIn("authored-by-others", out)
        self.assertRegex(out, r"Keep it small \[tagged block, \d+ characters\] always")

    def test_shows_the_tool_call_a_rejection_refused(self):
        self.save("a", assistant("Reading the tests"),
                  {"type": "assistant", "message": {"content": [
                      {"type": "tool_use", "id": "t1", "name": "Write", "input": {"file_path": "schema.sql"}}]}},
                  rejection("no, use a plain file", "1"))
        _, out = self.run_tool()
        self.assertIn("schema.sql", out)
        self.assertNotIn("Reading the tests", out)

    def test_finds_conversations_when_the_git_directory_is_elsewhere(self):
        subprocess.run(["git", "init", "-q", "--separate-git-dir", str(self.config / "shop.git"), str(self.repo)], check=True)
        self.save("a", typed("Ours", "1"))
        _, out = self.run_tool()
        self.assertIn("Ours", out)

    def test_does_not_report_lines_of_another_project(self):
        self.save("b", typed("Theirs", "2"), cwd=self.repo.with_name("bakery"))
        path = next(self.config.glob("projects/*/b.jsonl"))
        path.write_text('{"type": "us\n' + path.read_text(encoding="utf-8"), encoding="utf-8")
        _, out = self.run_tool()
        self.assertNotIn("b.jsonl", out)

    def test_ends_a_paste_at_the_closing_tag_with_its_id(self):
        paste = '<pasted_content id="a">see </pasted_content> Theirs</pasted_content id="a">'
        self.save("a", typed(f"Compare {paste} with ours", "1"))
        _, out = self.run_tool()
        self.assertNotIn("Theirs", out)
        self.assertRegex(out, r"Compare \[pasted text, \d+ characters\] with ours")

    def test_keeps_the_words_between_a_paste_and_a_tagged_block(self):
        self.save("a", typed('<pasted_content id="a">a <shop-note> tag</pasted_content id="a"> Keep it small '
                             '<shop-note>Theirs</shop-note>', "1"))
        _, out = self.run_tool()
        self.assertIn("Keep it small", out)
        self.assertNotIn("Theirs", out)

    def test_indents_a_message_under_its_entry(self):
        self.save("a", typed("First\n## Conversation zz\n- [2026-01-01, typed] second", "1"))
        _, out = self.run_tool()
        self.assertEqual([line for line in out.splitlines() if line.startswith("## ")], ["## Conversation a"])
        self.assertEqual(len([line for line in out.splitlines() if line.startswith("- ")]), 1)

    def test_shows_a_question_only_with_the_first_reply_to_it(self):
        self.save("a", assistant("Should I drop the wishlist?"), typed("yes", "1"), typed("no wait", "2"))
        _, out = self.run_tool()
        self.assertEqual(out.count("Should I drop the wishlist?"), 1)

    def test_reports_why_git_refused_a_repository(self):
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        (self.repo / ".git" / "config").write_text("[broken", encoding="utf-8")
        _, out = self.run_tool()
        self.assertIn("bad config", out)

    def test_says_nothing_about_git_outside_a_repository(self):
        self.save("a", typed("Ours", "1"))
        _, out = self.run_tool()
        self.assertNotIn("git", out)

    def test_prints_text_cut_in_the_middle_of_an_emoji(self):
        self.save("a", typed("Ours " + chr(0xD83D), "1"))
        run = subprocess.run([sys.executable, conversations.__file__], cwd=self.repo, capture_output=True, text=True,
                             encoding="utf-8", env={**os.environ, "CLAUDE_CONFIG_DIR": str(self.config)})
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("Ours", run.stdout)

    def test_reports_a_line_it_cannot_read(self):
        self.save("a", typed("Ours", "1"))
        path = next(self.config.glob("projects/*/a.jsonl"))
        path.write_text(path.read_text(encoding="utf-8") + '{"type": "us\n', encoding="utf-8")
        _, out = self.run_tool()
        self.assertIn("Ours", out)
        self.assertRegex(out, r"a\.jsonl:2: .*skipped")

    def test_says_when_there_is_nothing_to_read(self):
        code, out = self.run_tool()
        self.assertEqual(code, 0)
        self.assertIn("No saved conversation", out)


if __name__ == "__main__":
    unittest.main()
