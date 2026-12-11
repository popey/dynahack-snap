"""Exercise the recipe's source guard with real local Git refs; no build runs."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

RECIPE = Path(__file__).resolve().parents[1] / 'snap/snapcraft.yaml'


class SourcePolicyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.repo = self.root / 'source'
        self.env = {**os.environ, 'HOME': str(self.root), 'GIT_CONFIG_NOSYSTEM': '1',
                    'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_AUTHOR_NAME': 'Fixture',
                    'GIT_AUTHOR_EMAIL': 'fixture@example.invalid', 'GIT_COMMITTER_NAME': 'Fixture',
                    'GIT_COMMITTER_EMAIL': 'fixture@example.invalid'}
        self.git('init', str(self.repo))
        (self.repo / 'source').write_text('reviewed source\n')
        self.git('-C', str(self.repo), 'add', 'source')
        self.git('-C', str(self.repo), 'commit', '-m', 'reviewed')
        self.first = self.git('-C', str(self.repo), 'rev-parse', 'HEAD')
        self.git('-C', str(self.repo), 'tag', 'v0.6.0')
        (self.repo / 'source').write_text('changed source\n')
        self.git('-C', str(self.repo), 'commit', '-am', 'changed')
        self.second = self.git('-C', str(self.repo), 'rev-parse', 'HEAD')
        self.git('-C', str(self.repo), 'checkout', '--detach', self.first)
        tools = self.root / 'tools'
        tools.mkdir()
        craftctl = tools / 'craftctl'
        craftctl.write_text('#!/bin/sh\n[ "$*" = default ]\n')
        craftctl.chmod(0o700)
        self.env['PATH'] = str(tools) + ':' + self.env['PATH']
        script = yaml.safe_load(RECIPE.read_text())['parts']['dynahack']['override-pull']
        # Substitute only the immutable fixture identity; execute the actual guard.
        pinned = '25aaf2ab6a27a9104864d22337d7117c7d261571'
        self.assertEqual(script.count(pinned), 1)
        self.script = script.replace(pinned, self.first)

    def git(self, *args):
        return subprocess.check_output(['git', *args], env=self.env, stderr=subprocess.DEVNULL, text=True).strip()

    def invoke(self):
        return subprocess.run(['bash', '-c', self.script], cwd=self.repo, env=self.env,
                              capture_output=True, text=True, timeout=10)

    def test_reviewed_head_and_tag_pass(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_annotated_tag_peels_to_reviewed_commit(self):
        self.git('-C', str(self.repo), 'tag', '-f', '-a', 'v0.6.0',
                 self.first, '-m', 'Reviewed release')
        self.assertNotEqual(self.git('-C', str(self.repo), 'rev-parse', 'v0.6.0'), self.first)
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_moved_annotated_tag_is_rejected(self):
        self.git('-C', str(self.repo), 'tag', '-f', '-a', 'v0.6.0',
                 self.second, '-m', 'Moved release')
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_changed_head_is_rejected(self):
        self.git('-C', str(self.repo), 'checkout', '--detach', self.second)
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_moved_tag_is_rejected(self):
        self.git('-C', str(self.repo), 'tag', '-f', 'v0.6.0', self.second)
        self.assertNotEqual(self.invoke().returncode, 0)

    def test_missing_tag_is_rejected(self):
        self.git('-C', str(self.repo), 'tag', '-d', 'v0.6.0')
        self.assertNotEqual(self.invoke().returncode, 0)


if __name__ == '__main__':
    unittest.main()
