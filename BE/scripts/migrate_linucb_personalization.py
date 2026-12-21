"""Operate on an explicitly named local SQLite file; ignores DATABASE_URL."""
import argparse
import asyncio
import json
import os
import _bootstrap
# Model imports register metadata via the application database module. Keep that
# unused bootstrap engine in memory even if the shell has production settings.
os.environ['DATABASE_URL'] = 'sqlite+aiosqlite://'
from foodorder.services.linucb_migration import migrate_local


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', required=True)
    parser.add_argument('--confirm-database', required=True,
                        help='Exact absolute local SQLite file path')
    parser.add_argument('--action', choices=['status', 'upgrade', 'rollback'], default='status')
    parser.add_argument('--backup-dir')
    parser.add_argument('--target-generation', type=int)
    args = parser.parse_args()
    result = asyncio.run(migrate_local(args.database, confirmation=args.confirm_database,
        action=args.action, backup_directory=args.backup_dir,
        target_generation=args.target_generation))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
