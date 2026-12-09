"""Version documentation must reflect Git facts, including deletion and merges."""
import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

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
            result = guide.render(root)
            self.assertEqual(result, guide.render(root))
            self.assertIn('**4 source commits**', result)
            for sha in (first, feature, removed, merged):
                self.assertIn(f'id="commit-{sha}"', result)
            self.assertNotIn(bookkeeping, result)
            self.assertIn('No extended commit body was recorded', result)
            self.assertIn('Why: useful', result)
            self.assertIn('````text', result, 'Authored code fences must not break Markdown')
            self.assertIn('space%20file.txt', result)
            self.assertIn('| D | 0 | 1 |', result)
            deleted_entry = result.split(f'id="commit-{removed}"')[1].split('<a id=')[0]
            self.assertIn(f'/blob/{first}/space%20file.txt', deleted_entry)
            merge_entry = result.split(f'id="commit-{merged}"')[1].split('### Authored explanation')[0]
            self.assertIn(feature[:7], merge_entry)


if __name__ == '__main__':
    unittest.main()
