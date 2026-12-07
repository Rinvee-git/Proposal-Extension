"""Create an institution account interactively; passwords never appear in command arguments."""

import argparse
import getpass

from app.core.db import SessionLocal
from app.models import User
from app.modules.auth.service import hasher
from sqlalchemy import select

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("email")
parser.add_argument("--role", choices=["admin", "reviewer", "author"], default="author")
args = parser.parse_args()
password = getpass.getpass("New password (at least 12 characters): ")
confirmation = getpass.getpass("Confirm password: ")
if len(password) < 12 or password != confirmation:
    parser.error("Password is too short or confirmation differs")
with SessionLocal.begin() as db:
    if db.scalar(select(User.id).where(User.email == args.email.lower())):
        parser.error("Account already exists")
    db.add(User(email=args.email.lower(), password_hash=hasher.hash(password), role=args.role))
print("Account created")
