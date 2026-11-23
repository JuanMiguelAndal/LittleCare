import argparse
import sys
import os

# Ensure backend root is in Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from app.extensions import supabase_admin

def create_admin_account(email, password, first_name, last_name):
    """Securely provisions an admin account with role='admin' locked in app_metadata."""
    app = create_app()
    with app.app_context():
        if not supabase_admin:
            print("ERROR: Supabase admin client is not configured. Check SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env.")
            sys.exit(1)

        print(f"Creating administrator account for: {email}...")
        try:
            auth_res = supabase_admin.auth.admin.create_user({
                "email": email,
                "password": password,
                "email_confirm": True,
                "app_metadata": {"role": "admin"},
                "user_metadata": {
                    "first_name": first_name,
                    "last_name": last_name
                }
            })
            admin_user = auth_res.user
            admin_id = admin_user.id

            supabase_admin.table("profiles").upsert({
                "id": admin_id,
                "role": "admin",
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "status": "active"
            }).execute()

            print(f"SUCCESS: Admin account created! ID: {admin_id}, Email: {email}, Role: admin")
        except Exception as e:
            print(f"ERROR: Failed to create admin account: {e}")
            sys.exit(1)

def main():
    parser = argparse.ArgumentParser(description="LittleCare Backend Management CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    admin_parser = subparsers.add_parser("create-admin", help="Create an administrator account")
    admin_parser.add_argument("--email", required=True, help="Admin email address")
    admin_parser.add_argument("--password", required=True, help="Admin account password")
    admin_parser.add_argument("--first-name", default="Admin", help="First name")
    admin_parser.add_argument("--last-name", default="User", help="Last name")

    args = parser.parse_args()
    if args.command == "create-admin":
        create_admin_account(args.email, args.password, args.first_name, args.last_name)

if __name__ == "__main__":
    main()
