"""Smoke tests only. Run the separate safety checks before distribution."""
import json
import re
import shutil
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import generate_obsidian_home as g


class Generation(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.vault = Path(sandbox.name).resolve() / 'my notes'

    def check_example(self, folder, role, theme, bottom):
        src = Path(__file__).resolve().parents[1] / 'examples' / folder
        shutil.copytree(src, self.vault)
        files = {f: f.read_bytes() for f in self.vault.rglob('*') if f.is_file()}
        for _ in range(2):
            result = g.generate_home(self.vault)
            self.assertEqual((result['archetype'], result['theme'], result['bottom_module']),
                             (role, theme, bottom))
            self.assertEqual(result['rail_count'], 4)
            self.assertGreater(result['todos_total'], 0)
            self.assertEqual(result['real_covers_used'] > 0, role != 'study')
            text = (self.vault / g.HOME_FILENAME).read_text(encoding='utf-8')
            for target in re.findall(r'\[\[([^\]|]+)', text):
                path = self.vault / target
                self.assertTrue(path.is_file() or Path(str(path) + '.md').is_file(), target)
            for f in (self.vault / g.ASSET_REL_DIR).glob('*.svg'):
                ET.parse(f)
            for f, before in files.items():
                self.assertEqual(f.read_bytes(), before)
            self.assertFalse((self.vault / '.obsidian/workspace.json').exists())

    def test_reader(self):
        self.check_example('01_读书爱好者', 'reading', 'ink', 'gallery')

    def test_student(self):
        self.check_example('02_学生党', 'study', 'editorial', 'gallery')

    def test_work(self):
        self.check_example('03_工作狂', 'work', 'studio', 'folders')

    def test_valid_settings_preserved(self):
        cfg = self.vault / '.obsidian'
        cfg.mkdir(parents=True)
        (self.vault / 'note.md').write_text('example', encoding='utf-8')
        appearance = cfg / 'appearance.json'
        core = cfg / 'core-plugins.json'
        appearance.write_text('{"theme":"moonstone","enabledCssSnippets":["custom"]}')
        core.write_text('{"bases":false,"graph":false}')
        for _ in range(2):
            g.generate_home(self.vault)
        self.assertEqual(json.loads(appearance.read_text()), {
            'theme':'moonstone', 'enabledCssSnippets':['custom', 'lazy-home']})
        self.assertEqual(json.loads(core.read_text()), {'bases':True, 'graph':False})

    def test_options(self):
        self.vault.mkdir()
        for i in range(6):
            (self.vault / f'note-{i}.md').write_text('---\ntags: [example]\n---\nNote')
        for k in range(2, 7):
            r = g.generate_home(self.vault, rail_limit=k, theme_key='studio', bottom_mode='none')
            self.assertEqual(r['rail_count'], k)
            self.assertEqual(r['theme'], 'studio')
            self.assertNotIn('[!lh-shelf]', Path(r['home']).read_text(encoding='utf-8'))

    def test_dark_mode_css_and_theme_palettes(self):
        editorial_dark = g.THEMES['editorial']['dark']
        for theme_key, spec in g.THEMES.items():
            with self.subTest(theme=theme_key):
                css = g.build_theme_css(theme_key)
                m_light = re.search(r'(?m)^\.markdown-preview-view\.lazy-home\s*\{([^}]+)\}', css)
                m_dark = re.search(r'(?m)^\.theme-dark\s+\.markdown-preview-view\.lazy-home\s*\{([^}]+)\}', css)
                self.assertIsNotNone(m_light)
                self.assertIsNotNone(m_dark)
                light_block, dark_block = m_light.group(1), m_dark.group(1)

                for token, value in spec['light'].items():
                    self.assertIn(f'--{token}: {value};', light_block)
                for token, value in spec['dark'].items():
                    self.assertIn(f'--{token}: {value};', dark_block)

                if theme_key != 'editorial':
                    for token, default_val in editorial_dark.items():
                        if spec['dark'][token] != default_val:
                            self.assertNotIn(f'--{token}: {default_val};', dark_block)

                self.assertIn('--callout-blend-mode: normal;', dark_block)
                self.assertIn('--card-bg:', dark_block)
                self.assertIn('--checkbox-size: 13px;', dark_block)
                self.assertIn('.theme-dark .lazy-home.markdown-preview-view .callout', css)
                self.assertIn('mix-blend-mode: normal !important;', css)
                self.assertIn('.theme-dark .lazy-home [data-callout="lh-header"] p:last-child code:first-child', css)
                self.assertIn('.theme-dark .lazy-home.markdown-preview-view [data-callout="lh-rail"] .callout:hover', css)
                self.assertIn('.theme-dark .lazy-home [data-callout="lh-recent"] .bases-list-property:first-child::before', css)
                self.assertIn('.internal-embed[src$=".svg" i] img, img[src*=".svg" i]', css)

        self.vault.mkdir()
        (self.vault / 'note.md').write_text('# Dark Mode Test', encoding='utf-8')
        for theme_key in g.THEMES:
            g.generate_home(self.vault, theme_key=theme_key)
            written = (self.vault / '.obsidian/snippets/lazy-home.css').read_text(encoding='utf-8')
            self.assertEqual(written, g.build_theme_css(theme_key))


if __name__ == '__main__':
    unittest.main()
