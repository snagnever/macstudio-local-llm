"""Prepare the database of the router: the tables, and the key of the apps. run-router.sh calls it before each start.

usage: python -I migrate.py <directory of litellm_proxy_extras/migrations> <file of the client key>     reads DATABASE_URL

LiteLLM does this with the Prisma command line, which needs Node and packages of npm. This script runs the same SQL files
in the same order and writes the same table, _prisma_migrations. A file and its line in the table are one transaction: an
error or an interruption changes nothing. No client uses the tables at this time, so CONCURRENTLY, which refuses a
transaction, is left out.
The client key becomes a key that can only call models. It is registered once: a change or a deletion in the panel stays.
Exit 1: no database after 60 s, a file failed, or a file that already ran is different now.
"""
import hashlib
import os
import re
import sys
import time
import uuid
from pathlib import Path

import psycopg

LEDGER = """CREATE TABLE IF NOT EXISTS "_prisma_migrations" (
  id VARCHAR(36) PRIMARY KEY NOT NULL, checksum VARCHAR(64) NOT NULL, finished_at TIMESTAMPTZ,
  migration_name VARCHAR(255) NOT NULL, logs TEXT, rolled_back_at TIMESTAMPTZ,
  started_at TIMESTAMPTZ NOT NULL DEFAULT now(), applied_steps_count INTEGER NOT NULL DEFAULT 0)"""

CLIENT_KEY = """INSERT INTO "LiteLLM_VerificationToken" (token, key_name, key_alias, allowed_routes, key_type, key_id)
  SELECT %(hash)s, %(name)s, 'apps', ARRAY['llm_api_routes'], 'llm_api', %(id)s
  WHERE NOT EXISTS (SELECT 1 FROM "LiteLLM_DeletedVerificationToken" WHERE token = %(hash)s)
  ON CONFLICT (token) DO NOTHING"""


def connect():
    for attempt in range(60):       # the database is another service, and it can start later
        try:
            return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        except psycopg.OperationalError as e:
            error = e
            time.sleep(1)
    sys.exit(f"migrate: no database: {error}")


def main(directory, key_file):
    files = sorted(Path(directory).glob("*/migration.sql"), key=lambda f: f.parent.name)
    if not files:
        print(f"migrate: no migration in {directory}", file=sys.stderr)
        return 1
    new = 0
    with connect() as db:
        db.execute(LEDGER)
        done = dict(db.execute('SELECT migration_name, checksum FROM "_prisma_migrations" WHERE finished_at IS NOT NULL').fetchall())
        for f in files:
            sql, name = f.read_bytes(), f.parent.name
            checksum = hashlib.sha256(sql).hexdigest()
            if name in done:
                if done[name] != checksum:
                    print(f"migrate: {name} already ran with other content", file=sys.stderr)
                    return 1
                continue
            try:
                with db.transaction():
                    db.execute(re.sub(rb"(?i)\b(CREATE (?:UNIQUE )?INDEX|DROP INDEX) CONCURRENTLY\b", rb"\1", sql))
                    db.execute('INSERT INTO "_prisma_migrations" (id, checksum, finished_at, migration_name, '
                               "applied_steps_count) VALUES (%s, %s, now(), %s, 1)", (str(uuid.uuid4()), checksum, name))
            except psycopg.Error as e:
                print(f"migrate: {name} failed: {e}", file=sys.stderr)
                return 1
            new += 1
        key = Path(key_file).read_text().strip()
        db.execute(CLIENT_KEY, {"hash": hashlib.sha256(key.encode()).hexdigest(), "name": f"sk-...{key[-4:]}",
                                "id": str(uuid.uuid4())})
    print(f"migrate: {new} new, {len(files)} in total")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
