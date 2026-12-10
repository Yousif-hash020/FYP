#!/usr/bin/env python3
"""NeuroProctor Admin Bootstrap CLI.

Restricted operational command to create or reactivate institutional administrators
with cryptographically secure Argon2id password hashing and RBAC assignment.

SECURITY NOTICE:
Passwords are NEVER accepted through command-line arguments to prevent leakage
via process listings (ps), execution logs, or shell history.
All password entry occurs through secure interactive prompts or protected stdin.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path
from uuid import UUID

# Ensure backend/src and ai_services are on the import path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR.parent / "ai_services"))

from neuroproctor.modules.demo_university.models import DEMO_DEFAULT_INSTITUTION_ID
from neuroproctor.modules.identity.admin_service import AdminAuthService
from neuroproctor.modules.identity.passwords import validate_password_strength


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bootstrap or reactivate an administrator account with secure Argon2id credentials."
    )
    parser.add_argument(
        "--email",
        required=True,
        type=str,
        help="Institutional email address for the administrator",
    )
    parser.add_argument(
        "--full-name",
        type=str,
        default="System Administrator",
        help="Full legal or administrative name (default: 'System Administrator')",
    )
    parser.add_argument(
        "--staff-number",
        type=str,
        default="ADM-BOOTSTRAP",
        help="Institutional staff or employee identifier (default: 'ADM-BOOTSTRAP')",
    )
    parser.add_argument(
        "--institution-id",
        type=str,
        default=str(DEMO_DEFAULT_INSTITUTION_ID),
        help=f"Target institution UUID (default: {DEMO_DEFAULT_INSTITUTION_ID})",
    )
    parser.add_argument(
        "--role",
        type=str,
        choices=["university_admin", "exam_admin"],
        default="university_admin",
        help="Administrative RBAC role (default: 'university_admin')",
    )
    parser.add_argument(
        "--reset-password",
        action="store_true",
        help="Reset password and reactivate an existing administrator account",
    )
    return parser.parse_args()


def read_secure_password(prompt: str = "Enter administrator password: ") -> str:
    """Read password securely without echoing to terminal or command history."""
    if sys.stdin.isatty():
        return getpass.getpass(prompt)
    # Piped or redirected input (e.g. test harness / automation)
    line = sys.stdin.readline()
    if not line:
        raise ValueError("Password input stream ended unexpectedly")
    return line.rstrip("\r\n")


def main() -> int:
    args = parse_args()

    email = args.email.strip().lower()
    if not email or "@" not in email:
        print(f"[-] Error: Invalid email address '{args.email}'.", file=sys.stderr)
        return 1

    try:
        inst_id = UUID(args.institution_id)
    except ValueError:
        print(f"[-] Error: Invalid institution UUID '{args.institution_id}'.", file=sys.stderr)
        return 1

    service = AdminAuthService()
    existing = service.get_admin_by_email(email)

    if existing is not None and not args.reset_password:
        print(
            f"[-] Error: Administrator with email '{email}' already exists (ID: {existing.id}, Status: {existing.status}). "
            f"Overwriting is prohibited. Use --reset-password to securely reactivate with a new password.",
            file=sys.stderr,
        )
        return 2

    if existing is None and args.reset_password:
        print(
            f"[-] Error: Administrator with email '{email}' does not exist. Cannot reset password.",
            file=sys.stderr,
        )
        return 1

    # Secure interactive password input
    try:
        password = read_secure_password("Enter administrator password: ")
        confirm = read_secure_password("Confirm administrator password: ")
    except Exception as exc:
        print(f"[-] Error reading password: {exc}", file=sys.stderr)
        return 1

    if password != confirm:
        print("[-] Error: Passwords do not match.", file=sys.stderr)
        return 1

    # Validate password complexity
    valid, message = validate_password_strength(password)
    if not valid:
        print(f"[-] Error: Password does not meet institutional policy: {message}", file=sys.stderr)
        return 1

    try:
        if args.reset_password:
            admin = service.reset_admin_password(
                email=email,
                new_password=password,
                client_ip="cli.localhost",
            )
            action_desc = "PASSWORD RESET & REACTIVATION"
        else:
            admin = service.create_admin(
                email=email,
                password=password,
                full_name=args.full_name,
                staff_number=args.staff_number,
                institution_id=inst_id,
                role=args.role,
                client_ip="cli.localhost",
            )
            action_desc = "BOOTSTRAP INITIALIZATION"

        print("================================================================")
        print(f"  NEUROPROCTOR ADMIN CLI — {action_desc} SUCCESS")
        print("================================================================")
        print(f"  Administrator ID: {admin.id}")
        print(f"  Email:            {admin.email}")
        print(f"  Full Name:        {admin.full_name}")
        print(f"  Staff Number:     {admin.staff_number}")
        print(f"  Institution ID:   {admin.institution_id}")
        print(f"  Role:             {admin.role}")
        print(f"  Status:           {admin.status}")
        print(f"  Password Hashing: Argon2id (OWASP: 64MiB, 3 iter, 4 lanes)")
        print("================================================================")
        return 0
    except Exception as exc:
        print(f"[-] Unexpected error during admin provisioning: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
