"""Create local credentials once; never replace an existing environment."""
import os
import secrets
from pathlib import Path

path = Path('.env')
if not path.exists():
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'w') as out:
        for name in ('POSTGRES_PASSWORD', 'API_DB_PASSWORD', 'ETL_DB_PASSWORD', 'PUBLISH_DB_PASSWORD'):
            out.write(f'{name}={secrets.token_hex(24)}\n')
    print('Created .env with local credentials.')
else:
    print('Keeping existing .env.')
