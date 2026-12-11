#!/usr/bin/env python3
"""Strict installed DynaHack terminal gameplay with a newly created save directory."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import pexpect
import pyte
import yaml
from validation import identity, require, turn


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class Terminal:
    def __init__(self, args, env, evidence, phase):
        self.phase = phase
        self.evidence = evidence
        self.screen = pyte.Screen(120, 40)
        self.stream = pyte.Stream(self.screen)
        self.raw = (evidence / (phase + '.ansi')).open('w')
        self.child = pexpect.spawn('snap', ['run', 'dynahack'] + args, env=env,
                                   encoding='utf-8', codec_errors='replace', dimensions=(40, 120), timeout=20)
        self.bytes = 0

    def wait(self, label, predicate, more=False):
        deadline = time.monotonic() + 30
        advanced = 0
        while time.monotonic() < deadline:
            try:
                text = self.child.read_nonblocking(65536, timeout=.2)
            except pexpect.TIMEOUT:
                text = ''
            except pexpect.EOF:
                raise RuntimeError('Game exited before ' + label)
            if not text:
                continue
            self.bytes += len(text.encode())
            require(self.bytes <= 2 << 20, 'Unexpectedly large terminal output')
            self.raw.write(text); self.raw.flush()
            self.stream.feed(text)
            rendered = '\n'.join(self.screen.display)
            (self.evidence / (self.phase + '-last-screen.txt')).write_text(rendered)
            if more and '--More--' in rendered:
                require(advanced < 5, 'Unexpected repeated message prompts')
                self.child.send(' '); advanced += 1
                continue
            if predicate(rendered):
                (self.evidence / (self.phase + '-' + label + '.txt')).write_text(rendered)
                return rendered
        raise RuntimeError('Timed out waiting for ' + label)

    def confinement(self):
        proc = Path('/proc') / str(self.child.pid)
        require((proc / 'attr/current').read_text().strip() == 'snap.dynahack.dynahack (enforce)',
                'Game process is not strictly confined')
        require(str((proc / 'exe').resolve()).startswith('/snap/dynahack/'), 'Unexpected game process')

    def menu(self):
        return self.wait('menu', lambda text: 'new game' in text and 'load game' in text and 'quit' in text)

    def gameplay(self, minimum=None):
        def ready(text):
            if 'Snapstead' not in text or 'HP:' not in text or not re.search(r'\bT:\s*\d+', text):
                return False
            return minimum is None or turn(text) > minimum
        return self.wait('gameplay', ready, more=True)

    def save(self):
        self.child.send('S')
        self.wait('save-prompt', lambda text: 'Really save?' in text)
        self.child.send('y')
        self.menu()

    def exit(self):
        self.child.send('q')
        self.child.expect(pexpect.EOF, timeout=15)
        self.child.close()
        require(self.child.exitstatus == 0 and self.child.signalstatus is None, 'Game did not exit cleanly')

    def close(self):
        if self.child.isalive():
            self.child.terminate(force=True)
        self.raw.close()


def main():
    evidence = Path('test-results').resolve(); evidence.mkdir(exist_ok=True)
    result = {'passed': False, 'checks': [], 'runner': 'strict installed amd64 snap'}
    terminal = None
    workspace = None
    try:
        require(os.geteuid() != 0, 'Run the game as an unprivileged disposable test account')
        root = Path('/snap/dynahack/current')
        meta = yaml.safe_load((root / 'meta/snap.yaml').read_text())
        source = (root / 'usr/share/dynahack/upstream-revision').read_text().strip()
        identity(meta, source)
        artifact = Path('/var/lib/snapd/snaps') / ('dynahack_' + root.resolve().name + '.snap')
        # snapd's stored blob is root-readable. Elevate only this read-only hash
        # command; terminal gameplay and all fixture files stay unprivileged.
        stored_hash = subprocess.check_output(['sudo', '-n', 'sha256sum', str(artifact)], text=True, timeout=15).split()
        require(len(stored_hash) == 2 and re.fullmatch(r'[0-9a-f]{64}', stored_hash[0])
                and stored_hash[1] == str(artifact), 'Unexpected installed artifact hash receipt')
        result.update(version=meta['version'], source_commit=source, artifact_sha256=stored_hash[0], binary_sha256=sha(root / 'dynahack'))
        if os.environ.get('SNAP_FILE'):
            require(sha(os.environ['SNAP_FILE']) == result['artifact_sha256'], 'Installed bytes differ from CI artifact')
        result['checks'].append('installed-identity')
        env = {key: os.environ[key] for key in ('HOME', 'USER', 'LOGNAME') if key in os.environ}
        env.update(PATH='/usr/local/bin:/usr/bin:/bin:/snap/bin', TERM='xterm-256color', LANG='C.UTF-8', LC_ALL='C.UTF-8')
        version = subprocess.check_output(['snap', 'run', 'dynahack', '--version'], text=True, env=env, timeout=15)
        require(version.strip() == 'DynaHack version 0.6.0', 'Unexpected installed version output')
        (evidence / 'version.txt').write_text(version)
        common = Path.home() / 'snap/dynahack/common'
        require(common.is_dir() and not common.is_symlink(), 'Unexpected snap data directory')
        # -V and -U override the launcher's defaults. Only this newly created
        # directory is used or removed; existing user saves are never selected.
        workspace = tempfile.TemporaryDirectory(prefix='snapstead-game-', dir=common)
        tmp = workspace.name
        work = Path(tmp)
        args = ['-V', str(work), '-U', str(work), '-u', 'Snapstead', '-@']
        terminal = Terminal(args, env, evidence, 'first')
        terminal.menu(); terminal.confinement()
        terminal.child.send('n')
        initial = turn(terminal.gameplay())
        terminal.child.send('.')
        advanced = turn(terminal.gameplay(initial))
        require(advanced == initial + 1, 'Wait action did not advance exactly one turn')
        terminal.save()
        saves = list((work / 'save').glob('*.nhgame'))
        require(len(saves) == 1 and saves[0].stat().st_size > 0, 'Missing owned saved game')
        result['saved_game_sha256'] = sha(saves[0])
        terminal.exit(); terminal.close(); terminal = None
        result['checks'].extend(['terminal-startup', 'process-confinement', 'new-game-and-turn', 'save-and-clean-exit'])
        terminal = Terminal(args, env, evidence, 'reopen')
        terminal.menu(); terminal.confinement()
        terminal.child.send('l')
        terminal.wait('saved-games', lambda text: 'saved games' in text and 'Snapstead' in text)
        terminal.child.send('a')
        require(turn(terminal.gameplay()) == advanced, 'Reopened save lost the turn count')
        terminal.save(); terminal.exit(); terminal.close(); terminal = None
        result['checks'].append('reopen-saved-game-and-clean-exit')
        workspace.cleanup(); workspace = None
        result['checks'].append('owned-fixture-cleanup')
        result['passed'] = True
    except Exception as error:
        result['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        if terminal is not None:
            terminal.close()
        if workspace is not None:
            workspace.cleanup()
        (evidence / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print('Installed identity, strict terminal gameplay, save/reopen and clean exit passed')


if __name__ == '__main__':
    main()
