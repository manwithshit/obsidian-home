"""Release checks for the reviewed baseline. Run with python3 -m unittest tests.audit."""
import json
import tempfile
import unittest
from pathlib import Path

import generate_obsidian_home as g


class ReleaseChecks(unittest.TestCase):
    def setUp(self):
        sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(sandbox.cleanup)
        self.v = Path(sandbox.name).resolve()
        self.note = self.put('notes/agenda.md', '- [ ] prepare agenda')
        self.home = self.v / g.HOME_FILENAME

    def put(self, rel, text):
        p = self.v / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')
        return p

    def preserve(self, rel):
        f = self.put(rel, 'user data')
        try:
            g.generate_home(self.v, pin_home=True)
        except (FileExistsError, ValueError, json.JSONDecodeError):
            pass
        self.assertTrue(f.exists(), str(rel))
        self.assertEqual(f.read_text(encoding='utf-8'), 'user data', str(rel))

    def test_preexisting_home(self):
        self.preserve(g.HOME_FILENAME)

    def test_preexisting_css(self):
        self.preserve('.obsidian/snippets/lazy-home.css')

    def test_unrelated_svg(self):
        self.preserve(g.ASSET_REL_DIR / 'personal-drawing.svg')

    def test_malformed_settings(self):
        for f in ['appearance.json', 'core-plugins.json', 'workspace.json']:
            with self.subTest(f=f):
                self.preserve('.obsidian/' + f)

    def test_pinned_leaf(self):
        g.generate_home(self.v, pin_home=True)
        ws = json.loads((self.v / '.obsidian/workspace.json').read_text(encoding='utf-8'))
        self.assertIs(ws['main']['children'][0]['children'][0].get('pinned'), True)

    def test_nested_split(self):
        tab = dict(type='tabs', id='tabs', children=[dict(type='leaf',id='original',state={'type':'empty'})])
        split = dict(type='split', id='sub', children=[tab])
        f = self.put('.obsidian/workspace.json', json.dumps({'main':dict(type='split',children=[split])}))
        g.generate_home(self.v, pin_home=True)
        children = json.loads(f.read_text(encoding='utf-8'))['main']['children'][0]['children']
        self.assertEqual(children[0]['type'], 'tabs')
        self.assertEqual(children[0]['children'][0]['state']['state']['file'], g.HOME_FILENAME)

    def test_no_detached_checkboxes(self):
        g.generate_home(self.v)
        self.assertNotIn('- [ ] [[notes/agenda|', self.home.read_text(encoding='utf-8'))

    def test_no_fake_tasks(self):
        self.note.write_text('no tasks')
        result = g.generate_home(self.v)
        self.assertEqual(result['todos_total'], 0)
        self.assertNotIn('- [ ]', self.home.read_text(encoding='utf-8'))

    def test_resume_after_closed_section(self):
        self.note.write_text('## 已完成\n- [x] done\n## Next\n- [ ] still pending', encoding='utf-8')
        self.assertEqual(g.generate_home(self.v)['todos_total'], 1)

    def test_example_code_is_not_a_task(self):
        self.note.write_text('~~~md\n- [ ] example\n~~~')
        self.assertEqual(g.generate_home(self.v)['todos_total'], 0)

    def test_archived_note_excluded_from_small_gallery(self):
        self.put('archive/private.md', 'old')
        g.generate_home(self.v, bottom_mode='gallery')
        self.assertNotIn('[[archive/private|', self.home.read_text(encoding='utf-8'))

    def test_first_image_in_source_order(self):
        self.note.write_text('![](first.jpg)\n![[later.jpg]]')
        for name in ['first.jpg', 'later.jpg']:
            self.put('notes/' + name, 'placeholder')
        self.assertEqual(g.scan_vault(self.v)[0][0].first_image, 'notes/first.jpg')

    def test_space_in_markdown_image_path(self):
        self.note.write_text('![](travel%20map.jpg)')
        self.put('notes/travel map.jpg', 'placeholder')
        self.assertEqual(g.scan_vault(self.v)[0][0].first_image, 'notes/travel map.jpg')
