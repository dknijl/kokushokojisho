import hashlib
from pathlib import Path
import json
import subprocess
import sys
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.backup_files import file_digest, run_checks


class VerificationBackupTests(TestCase):
    def test_verification_only_dumps_when_explicitly_requested(self):
        for flags in ([], ['--live-data'], ['--check-restore'], ['--live-data','--check-restore']):
            with self.subTest(flags=flags):
                plan = json.loads(subprocess.check_output(
                    [sys.executable, 'scripts/verify.py', '--plan', *flags]))
                steps = [name for name, _ in plan if name in ('backup', 'restore')]
                self.assertEqual(steps, ['backup', 'restore'] if '--check-restore' in flags else [])

    def test_routine_checks_do_not_touch_backup_directory(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)/'absent'
            run_checks([('tests',['tests'])], lambda cmd: CompletedProcess(cmd, 0), root)
            self.assertFalse(root.exists())

    def test_only_the_current_scratch_copy_is_removed(self):
        steps = [('setup', ['setup']), ('backup', ['backup']), ('restore', ['restore'])]
        for failure in (None, 'backup', 'restore'):
            with self.subTest(failure=failure), TemporaryDirectory() as tmp:
                root = Path(tmp)
                existing = root/'earlier'
                existing.mkdir()
                (existing/'manifest.json').write_bytes(b'preserve')

                def run(cmd):
                    if cmd[0] == 'setup':
                        self.assertEqual(cmd, ['setup'])
                    else:
                        self.assertEqual(cmd[1], '--root')
                        target = Path(cmd[2])
                        self.assertEqual(target.parent, root)
                        self.assertNotEqual(target, existing)
                        file = target/'database.dump'
                        if cmd[0] == 'backup':
                            file.write_bytes(b'check')
                        else:
                            self.assertEqual(file_digest(file), hashlib.sha256(b'check').hexdigest())
                    return CompletedProcess(cmd, int(failure == cmd[0]))

                results = run_checks(steps, run, root)
                self.assertEqual(results[-1]['check'], failure or 'restore')
                self.assertEqual(results[-1]['exit_code'], int(bool(failure)))
                self.assertEqual(list(root.iterdir()), [existing])
                self.assertEqual((existing/'manifest.json').read_bytes(), b'preserve')
