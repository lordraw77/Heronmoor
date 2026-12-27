#!/usr/bin/env python3
"""Consistent copy of the database, even while the game runs.  python3 scripts/backup.py DESTINATION [SOURCE]"""
import os, sqlite3, sys

if len(sys.argv) < 2: sys.exit(__doc__)
src = sys.argv[2] if len(sys.argv) > 2 else os.getenv('HERONMOOR_DB', 'games.db')
if not os.path.exists(src): sys.exit(f'database not found: {src}')
a, b = sqlite3.connect(src), sqlite3.connect(sys.argv[1])
with b: a.backup(b)
ok = b.execute('pragma integrity_check').fetchone()[0]
a.close(); b.close()
print(f'{sys.argv[1]}: {ok}')
sys.exit(0 if ok == 'ok' else 1)
