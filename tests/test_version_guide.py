"""Version documentation must reflect Git facts, including deletion and merges."""
import importlib.util
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('version_guide', ROOT / 'tools/build_version_guide.py')
guide = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guide)


class VersionGuideTests(unittest.TestCase):
    def test_history_is_complete_deterministic_and_does_not_invent_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            def git(*args):
                return subprocess.check_output(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', *args], cwd=root, stderr=subprocess.STDOUT).decode().strip()
            git('init', '-b', 'main')
            (root / 'space file.txt').write_text('first\n')
            git('add', '.'); git('commit', '-m', 'Initial import')
            first = git('rev-parse', 'HEAD')
            git('checkout', '-b', 'feature')
            (root / 'feature.txt').write_text('feature\n')
            git('add', '.'); git('commit', '-m', 'Add feature', '-m', 'Why: useful\nVerification: example only; not a real product test.\n```')
            feature = git('rev-parse', 'HEAD')
            git('checkout', 'main')
            (root / 'space file.txt').unlink()
            git('add', '-u'); git('commit', '-m', 'Remove old file')
            removed = git('rev-parse', 'HEAD')
            git('merge', '--no-ff', 'feature', '-m', 'Merge feature')
            merged = git('rev-parse', 'HEAD')
            git('commit', '--allow-empty', '-m', guide.BOOKKEEPING)
            bookkeeping = git('rev-parse', 'HEAD')
            git('commit', '--allow-empty', '-m', guide.BOOKKEEPING_PREFIX + 'Add feature')
            newer_bookkeeping = git('rev-parse', 'HEAD')
            result = guide.render(root)
            self.assertEqual(result, guide.render(root))
            self.assertIn('**4 source commits**', result)
            for sha in (first, feature, removed, merged):
                self.assertIn(f'id="commit-{sha}"', result)
            self.assertNotIn(bookkeeping, result)
            self.assertNotIn(newer_bookkeeping, result)
            self.assertIn('No extended commit body was recorded', result)
            self.assertIn('Why: useful', result)
            self.assertIn('````text', result, 'Authored code fences must not break Markdown')
            self.assertIn('space file.txt', result)
            self.assertIn('| D | 0 | 1 |', result)
            deleted_entry = result.split(f'id="commit-{removed}"')[1].split('<a id=')[0]
            self.assertIn('space file.txt | D | 0 | 1 |', deleted_entry)
            self.assertIn(f'/commit/{first}', deleted_entry)
            merge_entry = result.split(f'id="commit-{merged}"')[1].split('### Authored explanation')[0]
            self.assertIn(feature[:7], merge_entry)

    def test_refresh_preserves_report_and_rejects_missing_or_duplicate_markers(self):
        original = 'Technical chapters\n' + guide.HISTORY_START + '\nold history\n' + guide.HISTORY_END + '\nHistorical evidence'
        updated = guide.replace_history(original, 'new history\n')
        self.assertTrue(updated.startswith('Technical chapters\n'))
        self.assertTrue(updated.endswith('\nHistorical evidence'))
        self.assertNotIn('old history', updated)
        self.assertEqual(updated, guide.replace_history(updated, 'new history\n'))
        for damaged in ('no markers', original + guide.HISTORY_START, guide.HISTORY_END + guide.HISTORY_START):
            with self.assertRaises(ValueError):
                guide.replace_history(damaged, 'new')

    def test_repository_keeps_one_report_and_valid_local_links(self):
        allowed = {'README.md', 'docs/POWERPLAY_COMPLETE_REPORT.md'}
        tracked = guide.git(ROOT, 'ls-files', '*.md').splitlines()
        self.assertFalse([name for name in tracked if (ROOT / name).exists() and name not in allowed])
        report = ROOT / 'docs/POWERPLAY_COMPLETE_REPORT.md'
        text = report.read_text(encoding='utf8')
        ordered_sections = [
            '<a id="project-overview"></a>',
            '<a id="feature-implementation-map"></a>',
            '<a id="technical-implementation"></a>',
            '<a id="source-docs-engineering_reference"></a>',
            '<a id="historical-material"></a>',
            '<a id="imported-document-inventory"></a>',
            '<a id="version-history"></a>',
        ]
        positions = [text.index(section) for section in ordered_sections]
        self.assertEqual(positions, sorted(positions), 'Explain the project and implementation before development records')
        self.assertEqual(text.count(guide.HISTORY_START), 1)
        self.assertEqual(text.count(guide.HISTORY_END), 1)
        ids = set(re.findall(r'<a\s+id="([^"]+)"', text))
        for target in re.findall(r'\]\(([^)\n]+)\)', text):
            path, _, anchor = target.strip('<>').partition('#')
            if path.startswith(('https:', 'http:', 'mailto:', 'data:')):
                continue
            if path:
                self.assertTrue((report.parent / unquote(path)).exists(), target)
            else:
                self.assertIn(unquote(anchor), ids, target)


if __name__ == '__main__':
    unittest.main()
