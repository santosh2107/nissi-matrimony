"""Create a staff account from the server's command line.

    python -m app.modules.auth.create_staff admin@example.com super_admin

There is no API for this until the admin panel's staff management (SRS Sprint
11), so nobody can gain a staff role over the network.
"""

import argparse
import getpass
import sys

from pydantic import TypeAdapter, ValidationError

from app.db.session import SessionLocal
from app.modules.auth.schemas import Identifier, NewPassword
from app.modules.auth.security import hash_password
from app.modules.users.models import STAFF_ROLES, User, UserRole
from app.modules.users.repository import UserRepository


def main() -> int:
    parser = argparse.ArgumentParser(description="Create a staff account")
    parser.add_argument("email")
    parser.add_argument("role", choices=sorted(STAFF_ROLES))
    args = parser.parse_args()

    password = getpass.getpass("Password: ")
    if password != getpass.getpass("Repeat password: "):
        print("The passwords do not match", file=sys.stderr)
        return 1
    try:
        email = TypeAdapter(Identifier).validate_python(args.email)
        TypeAdapter(NewPassword).validate_python(password)
    except ValidationError as exc:
        print(exc.errors()[0]["msg"], file=sys.stderr)
        return 1
    if "@" not in email:
        print("Staff accounts need an email address", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        users = UserRepository(db)
        if users.get_by_identifier(email):
            print("An account with this email already exists", file=sys.stderr)
            return 1
        users.add(
            User(
                email=email,
                password_hash=hash_password(password),
                role_links=[UserRole(role_name=args.role)],
            )
        )
        db.commit()
    print(f"Created {args.role} account for {email}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
