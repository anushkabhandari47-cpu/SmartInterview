"""
SmartInterview - Admin Setup CLI Tool
Creates a new Admin account or promotes an existing user to Admin.
"""
import sys
import argparse
from pathlib import Path

# Add project root to sys.path
root_dir = Path(__file__).resolve().parent.parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))

from database import SessionLocal, init_db
from app.services.auth_service import AuthService


def main():
    parser = argparse.ArgumentParser(description="Create or promote an admin account for SmartInterview.")
    parser.add_argument("--email", "-e", type=str, help="Admin email address")
    parser.add_argument("--password", "-p", type=str, help="Admin password (min 6 chars)")
    parser.add_argument("--name", "-n", type=str, default="System Administrator", help="Admin display name")

    args = parser.parse_args()

    init_db()
    db = SessionLocal()

    try:
        email = args.email
        if not email:
            email = input("Enter Admin Email: ").strip()
        while not email or "@" not in email:
            print("Invalid email. Please enter a valid email address.")
            email = input("Enter Admin Email: ").strip()

        password = args.password
        if not password:
            import getpass
            password = getpass.getpass("Enter Admin Password (min 6 chars): ").strip()
        while not password or len(password) < 6:
            print("Password must be at least 6 characters.")
            if not args.password:
                import getpass
                password = getpass.getpass("Enter Admin Password (min 6 chars): ").strip()
            else:
                sys.exit(1)

        name = args.name or "System Administrator"

        admin = AuthService.create_or_update_admin(
            db=db,
            email=email,
            password=password,
            name=name,
        )

        print("\n" + "=" * 60)
        print("  [SUCCESS] Admin Account Configured Successfully!")
        print("=" * 60)
        print(f"  Name:     {admin.name}")
        print(f"  Email:    {admin.email}")
        print(f"  Role:     {admin.role}")
        print(f"  User ID:  {admin.id}")
        print("=" * 60)
        print("  You can now log in directly on the standard login screen:")
        print("  http://localhost:5173/ or http://127.0.0.1:8000/")
        print("=" * 60 + "\n")

    finally:
        db.close()


if __name__ == "__main__":
    main()
