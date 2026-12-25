#!/usr/bin/env python3
"""Copia coerente del database, anche a gioco acceso.  python3 scripts/backup.py DESTINAZIONE [ORIGINE]"""
import os, sqlite3, sys

if len(sys.argv) < 2: sys.exit(__doc__)
src = sys.argv[2] if len(sys.argv) > 2 else os.getenv('HERONMOOR_DB', 'partite.db')
if not os.path.exists(src): sys.exit(f'database non trovato: {src}')
a, b = sqlite3.connect(src), sqlite3.connect(sys.argv[1])
with b: a.backup(b)
ok = b.execute('pragma integrity_check').fetchone()[0]
a.close(); b.close()
print(f'{sys.argv[1]}: {ok}')
sys.exit(0 if ok == 'ok' else 1)
