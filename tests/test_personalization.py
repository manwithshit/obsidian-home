"""Exercise the two interactive choices on disposable vaults."""
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

import generate_obsidian_home as g


class Personalization(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.vault = Path(tmp.name) / "example notes"
        self.settings = self.vault / ".obsidian/lazy-home.json"
        self.home = self.vault / g.HOME_FILENAME
        for i, name in enumerate("ABCDEFG"):
            note = self.vault / name / "入口.md"
            note.parent.mkdir(parents=True)
            note.write_text("# 入口", encoding="utf-8")
            os.utime(note, (10000 - i, 10000 - i))

    def adjust(self, *answers):
        with patch("builtins.input", side_effect=answers), redirect_stdout(io.StringIO()):
            return g.generate_home(self.vault, force_archetype="general", interactive=True)

    def projects(self):
        rail = self.home.read_text(encoding="utf-8").split("[!lh-pair]")[0]
        return re.findall(r"\[\[([A-G])/入口\|", rail)

    def test_enter_and_cancel_do_not_save_or_regenerate(self):
        with patch.object(g, "render_home", wraps=g.render_home) as render:
            self.adjust("1", "", "2", "", "")
            self.assertEqual(render.call_count, 1)
        self.assertFalse(self.settings.exists())
        self.assertEqual(self.projects(), list("ABCD"))

    def test_picks_survive_reranking_and_stay_in_one_vault(self):
        self.adjust("2", "7，3 1", "1", "3", "")
        self.assertEqual(self.projects(), list("GCA"))
        os.utime(self.vault / "C/入口.md", None)
        result = g.generate_home(self.vault)
        self.assertEqual(result["theme"], "studio")
        self.assertEqual(self.projects(), list("GCA"))
        other = self.vault.parent / "other"
        other.mkdir()
        self.assertEqual(g.generate_home(other, force_archetype="general")["theme"], "editorial")

    def test_invalid_picks_and_reset_each_setting(self):
        self.adjust("2", "7 7", "2", "8", "2", "1 2 3 4 5 6 7", "")
        self.assertFalse(self.settings.exists())
        self.adjust("1", "2", "2", "3", "")
        self.assertEqual(self.projects(), ["C"])
        self.assertEqual(self.adjust("2", "0", "")["theme"], "ink")
        self.assertEqual(self.projects(), list("ABCD"))
        self.assertEqual(self.adjust("1", "0", "")["theme"], "editorial")
        self.assertEqual(json.loads(self.settings.read_text()), {})

    def test_missing_projects(self):
        self.adjust("2", "3 1", "")
        (self.vault / "C/入口.md").unlink()
        g.generate_home(self.vault)
        self.assertEqual(self.projects(), ["A"])
        (self.vault / "A/入口.md").unlink()
        g.generate_home(self.vault)
        self.assertEqual(self.projects(), list("BDEF"))

    def test_color_refreshes_generated_cover_paths_only(self):
        self.adjust("2", "3 1", "")
        def covers():
            return re.findall(r"rail_[^\]]+\.svg", self.home.read_text(encoding="utf-8"))
        before = covers()
        self.assertEqual(len(before), 2)
        self.adjust("1", "3", "")
        self.assertEqual(self.projects(), list("CA"))
        self.assertEqual(len(covers()), 2)
        self.assertTrue(set(before).isdisjoint(covers()))

    def test_cli_overrides_are_temporary_and_pipe_is_quiet(self):
        self.adjust("1", "2", "2", "6 3", "")
        cmd = [sys.executable, "-B", g.__file__, str(self.vault)]
        res = subprocess.run(cmd + ["--theme", "studio", "--rail", "5"],
                             input="", capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(res.stdout)["theme"], "studio")
        self.assertEqual(self.projects(), list("ABCDE"))
        res = subprocess.run(cmd + ["--no-menu"], capture_output=True, text=True, check=True)
        self.assertEqual(json.loads(res.stdout)["theme"], "ink")
        self.assertEqual(self.projects(), list("FC"))

    def test_clean_dragged_path_handles_mac_and_windows_quotes(self):
        self.assertEqual(g.clean_dragged_path(r"/Users/demo/my\ vault\ \(1\) "), "/Users/demo/my vault (1)")
        self.assertEqual(
            g.clean_dragged_path(r"/Users/demo/Library/Mobile\ Documents/iCloud\~md\~obsidian/Documents/ObsidianMac "),
            "/Users/demo/Library/Mobile Documents/iCloud~md~obsidian/Documents/ObsidianMac",
        )
        self.assertEqual(g.clean_dragged_path('"C:\\Users\\Demo\\My Vault" '), "C:\\Users\\Demo\\My Vault")
        self.assertEqual(g.clean_dragged_path("'/Users/demo/读书 库'"), "/Users/demo/读书 库")

    def test_fresh_reading_workspace_never_overwrites_existing(self):
        ws = self.vault / ".obsidian" / "workspace.json"
        self.assertTrue(g.ensure_fresh_reading_workspace(self.vault))
        data = json.loads(ws.read_text(encoding="utf-8"))
        leaf = data["main"]["children"][0]["children"][0]
        self.assertEqual(leaf["state"]["state"]["mode"], "preview")
        self.assertTrue(leaf["pinned"])
        ws.write_text('{"keep": true}', encoding="utf-8")
        self.assertFalse(g.ensure_fresh_reading_workspace(self.vault))
        self.assertEqual(json.loads(ws.read_text(encoding="utf-8")), {"keep": True})

    def test_drag_next_vault_switches_in_same_session_and_notice_hidden_by_css(self):
        other = self.vault.parent / "second vault"
        other.mkdir()
        (other / "note.md").write_text("# 笔记", encoding="utf-8")
        with patch("builtins.input", side_effect=[f'"{other}"']), redirect_stdout(io.StringIO()):
            res = g.generate_home(self.vault, force_archetype="general", interactive=True, allow_switch=True)
        self.assertEqual(res.get("_next_vault"), str(other))
        home_md = self.home.read_text(encoding="utf-8")
        css = (self.vault / ".obsidian/snippets/lazy-home.css").read_text(encoding="utf-8")
        self.assertIn("[!lh-notice]", home_md)
        self.assertIn('[data-callout="lh-notice"]', css)
