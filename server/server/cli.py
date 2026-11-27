"""python -m server.cli create-user <username> <role> | sync-catalog"""
import argparse
import getpass
import sys

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth.passwords import hash_password
from .config import Settings
from .db.models import Role, User
from .db.session import make_engine
from .services.catalog_sync import sync_catalog


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="server.cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cu = sub.add_parser("create-user")
    cu.add_argument("username")
    cu.add_argument("role", choices=[r.value for r in Role])
    sub.add_parser("sync-catalog")
    args = ap.parse_args(argv)

    settings = Settings()
    engine = make_engine(settings.database_url)
    with Session(engine) as db:
        if args.cmd == "create-user":
            pw = getpass.getpass("Password (min 12 chars): ")
            if len(pw) < 12:
                print("password too short", file=sys.stderr)
                return 1
            db.add(User(username=args.username, password_hash=hash_password(pw), role=args.role))
            try:
                db.commit()
            except IntegrityError:
                print("username already exists", file=sys.stderr)
                return 1
            print(f"created {args.username} ({args.role})")
        else:
            r = sync_catalog(db, settings.repo_root)
            print(f"guides={r.guides} processes={r.processes} modules={r.modules} "
                  f"questions={r.questions} skipped={len(r.skipped)}")
            for s in r.skipped:
                print("  skipped:", s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
