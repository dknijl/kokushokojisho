"""Shared backup checks and private scratch space for verification."""
from hashlib import sha256
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory


def file_digest(path):
    checksum = sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            checksum.update(block)
    return checksum.hexdigest()


def run_checks(checks, run, backup_root=Path('data/backups')):
    results = []
    with ExitStack() as stack:
        scratch = None
        for name, command in checks:
            print(f'Checking {name}', flush=True)
            if name in ('backup', 'restore'):
                if scratch is None:
                    backup_root.mkdir(parents=True, exist_ok=True, mode=0o700)
                    scratch = stack.enter_context(TemporaryDirectory(dir=backup_root, prefix='.verify-'))
                command = [*command, '--root', scratch]
            code = run(command).returncode
            results.append({'check': name, 'exit_code': code, 'status': 'failed' if code else 'passed'})
            if code:
                break
    return results
