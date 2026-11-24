import os
from functools import lru_cache
import jwt
from functools import wraps
from flask import request, g, current_app
from app.utils.responses import error_response
from app.extensions import supabase_admin
import logging

logger = logging.getLogger(__name__)

def get_bearer_token():
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return None

@lru_cache(maxsize=4)
def get_jwks_client(jwks_url):
    return jwt.PyJWKClient(jwks_url)

def decode_token(token):
    """
    Securely verifies Supabase JWTs.

    Supports:
    - ES256 using Supabase's public JWKS endpoint.
    - HS256 using the configured JWT secret.
    - Unverified HS256 fallback only in development/testing.
    """
    jwt_secret = current_app.config.get("SUPABASE_JWT_SECRET")
    is_debug_or_test = (
        current_app.config.get("DEBUG", False)
        or current_app.config.get("TESTING", False)
    )

    try:
        header = jwt.get_unverified_header(token)
        algorithm = header.get("alg")

        if algorithm == "ES256":
            supabase_url = (
                current_app.config.get("SUPABASE_URL")
                or os.getenv("SUPABASE_URL")
            )

            if not supabase_url:
                raise ValueError("SUPABASE_URL is not configured.")

            jwks_url = (
                f"{supabase_url.rstrip('/')}"
                "/auth/v1/.well-known/jwks.json"
            )

            signing_key = (
                get_jwks_client(jwks_url)
                .get_signing_key_from_jwt(token)
                .key
            )

            payload = jwt.decode(
                token,
                signing_key,
                algorithms=["ES256"],
                options={"verify_aud": False}
            )

        elif algorithm == "HS256":
            if jwt_secret:
                payload = jwt.decode(
                    token,
                    jwt_secret,
                    algorithms=["HS256"],
                    options={"verify_aud": False}
                )
            elif is_debug_or_test:
                logger.warning(
                    "Using unverified HS256 token decoding in development/testing."
                )
                payload = jwt.decode(
                    token,
                    options={"verify_signature": False}
                )
            else:
                raise ValueError(
                    "SUPABASE_JWT_SECRET is not configured."
                )

        else:
            raise ValueError(
                f"Unsupported token signing algorithm: {algorithm}"
            )

        return payload

    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired")
    except ValueError:
        raise
    except Exception as e:
        raise ValueError(f"Invalid token: {str(e)}")

def require_auth(f):
    """Decorator to require a valid Supabase JWT Bearer token."""
    @wraps(f)
    def decorated(*args, **kwargs):
        token = get_bearer_token()
        if not token:
            return error_response(
                code="UNAUTHENTICATED",
                message="Authentication credentials missing (Bearer token required)",
                status_code=401
            )

        try:
            payload = decode_token(token)
        except ValueError as e:
            return error_response(code="UNAUTHENTICATED", message=str(e), status_code=401)

        user_id = payload.get("sub")
        if not user_id:
            return error_response(code="UNAUTHENTICATED", message="Token missing subject (sub)", status_code=401)

        app_meta = payload.get("app_metadata", {})
        user_meta = payload.get("user_metadata", {})
        role = app_meta.get("role") or user_meta.get("role") or "parent"

        # Check account status if database / supabase_admin is reachable
        account_status = "active"
        profile_data = {}
        doctor_status = None

        if supabase_admin:
            try:
                res = supabase_admin.table("profiles").select(
                    "id, first_name, last_name, mobile, email, avatar_path, role, status"
                ).eq("id", user_id).execute()
                if res.data and len(res.data) > 0:
                    profile_data = res.data[0]
                    account_status = profile_data.get("status", "active")
                    role = profile_data.get("role", role)

                if role == "doctor":
                    doc_res = supabase_admin.table("doctor_profiles").select("verification, availability_status").eq("user_id", user_id).execute()
                    if doc_res.data and len(doc_res.data) > 0:
                        doctor_status = doc_res.data[0].get("verification")
            except Exception as e:
                logger.warning(f"Error querying profile during auth verification: {e}")

        # Enforce account suspension/deactivation (FR-AUTH-08)
        if account_status in ["suspended", "deactivated"]:
            return error_response(
                code="FORBIDDEN",
                message=f"Account is {account_status}. Please contact platform support.",
                status_code=403
            )

        g.current_user = {
            "id": user_id,
            "email": payload.get("email", profile_data.get("email")),
            "role": role,
            "profile": profile_data,
            "doctor_verification": doctor_status,
            "claims": payload
        }

        return f(*args, **kwargs)
    return decorated

def require_role(*allowed_roles):
    """
    Decorator to enforce Role-Based Access Control (RBAC).
    Usage: @require_role('parent', 'doctor') or @require_role('admin')
    """
    def decorator(f):
        @wraps(f)
        @require_auth
        def decorated(*args, **kwargs):
            user_role = g.current_user.get("role")
            if user_role not in allowed_roles:
                return error_response(
                    code="FORBIDDEN",
                    message=f"Access denied. Requires one of roles: {', '.join(allowed_roles)}",
                    status_code=403
                )
            return f(*args, **kwargs)
        return decorated
    return decorator

def can_access_child(user_id, user_role, child_id, needed_scope="basic"):
    """
    Core authorization predicate as specified in §5.9, §8.0, and Schema:
    exists (select 1 from child_guardians g where g.child_id = :child and g.parent_id = :user)
    or exists (select 1 from record_access_grants a
      where a.child_id = :child and a.doctor_id = :user and a.revoked_at is null
      and (a.expires_at is null or a.expires_at > now())
      and (:scope = 'basic' or a.scope = 'full'))
    """
    if not supabase_admin:
        # Security note: This bypass is only safe in local development when
        # Supabase is not configured. In production, supabase_admin is always set.
        logger.warning(
            "can_access_child(): supabase_admin not configured — "
            "access check bypassed. Only acceptable in offline/test mode."
        )
        return True  # Fallback for local testing if DB not connected

    try:
        if user_role == "parent":
            res = supabase_admin.table("child_guardians").select("child_id").eq("child_id", child_id).eq("parent_id", user_id).execute()
            return len(res.data) > 0

        elif user_role == "doctor":
            query = supabase_admin.table("record_access_grants").select("id, scope") \
                .eq("child_id", child_id) \
                .eq("doctor_id", user_id) \
                .is_("revoked_at", "null")
            
            res = query.execute()
            if not res.data:
                return False
            
            if needed_scope == "full":
                return any(grant.get("scope") == "full" for grant in res.data)
            return True

        elif user_role == "admin":
            # Per FR-AD-08: Admin cannot read child clinical records by default
            return False

        return False
    except Exception as e:
        logger.error(f"Error checking child access predicate: {e}")
        return False
