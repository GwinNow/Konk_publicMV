from backend.services.storage_service import get_conn
from backend.store.auth.jwt_middleware import verify_jwt
from backend.store.auth.permissions import check_permission


# ============================================================
# BUSINESS LOGIC (PURE)
# ============================================================

def promote_user(
    *,
    supermarket_code: str,
    target_email: str,
    new_role: str,
):
    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                if new_role not in {"OWNER", "MANAGER", "STAFF"}:
                    raise ValueError("Invalid role.")

                cur.execute(
                    """
                    UPDATE bringit.store_owner_users
                    SET role = %s,
                        updated_at = now()
                    WHERE supermarket_code = %s
                      AND dashboard_email = %s
                      AND is_active = true
                    """,
                    (new_role, supermarket_code, target_email),
                )

                if cur.rowcount == 0:
                    raise ValueError("User not found.")

    return {"status": "success"}


def deactivate_user(
    *,
    supermarket_code: str,
    target_email: str,
):
    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                # Check OWNER count
                cur.execute(
                    """
                    SELECT role
                    FROM bringit.store_owner_users
                    WHERE supermarket_code = %s
                      AND dashboard_email = %s
                    """,
                    (supermarket_code, target_email),
                )

                row = cur.fetchone()
                if not row:
                    raise ValueError("User not found.")

                role = row[0]

                if role == "OWNER":
                    cur.execute(
                        """
                        SELECT COUNT(*)
                        FROM bringit.store_owner_users
                        WHERE supermarket_code = %s
                          AND role = 'OWNER'
                          AND is_active = true
                        """,
                        (supermarket_code,),
                    )

                    owner_count = cur.fetchone()[0]

                    if owner_count <= 1:
                        raise ValueError(
                            "Cannot deactivate last OWNER."
                        )

                cur.execute(
                    """
                    UPDATE bringit.store_owner_users
                    SET is_active = false,
                        updated_at = now()
                    WHERE supermarket_code = %s
                      AND dashboard_email = %s
                    """,
                    (supermarket_code, target_email),
                )

    return {"status": "success"}

def reactivate_user(
    *,
    supermarket_code: str,
    target_email: str,
):

    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                cur.execute(
                    """
                    UPDATE bringit.store_owner_users
                    SET is_active = true,
                        updated_at = now()
                    WHERE supermarket_code = %s
                      AND dashboard_email = %s
                    """,
                    (supermarket_code, target_email),
                )

                if cur.rowcount == 0:
                    raise ValueError("User not found.")

    return {"status": "success"}


def demote_user(
    *,
    supermarket_code: str,
    target_email: str,
):

    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                cur.execute(
                    """
                    UPDATE bringit.store_owner_users
                    SET role = 'STAFF',
                        updated_at = now()
                    WHERE supermarket_code = %s
                      AND dashboard_email = %s
                      AND role = 'MANAGER'
                    """,
                    (supermarket_code, target_email),
                )

                if cur.rowcount == 0:
                    raise ValueError("User not found or not a manager.")

    return {"status": "success"}


def delete_user(
    *,
    supermarket_code: str,
    target_email: str,
):

    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                cur.execute(
                    """
                    DELETE FROM bringit.store_owner_users
                    WHERE supermarket_code = %s
                      AND dashboard_email = %s
                      AND role != 'OWNER'
                    """,
                    (supermarket_code, target_email),
                )

                if cur.rowcount == 0:
                    raise ValueError("Cannot delete OWNER.")

    return {"status": "success"}



def list_users(*, supermarket_code: str):

    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                cur.execute(
                    """
                    SELECT
                        dashboard_email,
                        role,
                        is_active
                    FROM bringit.store_owner_users
                    WHERE supermarket_code = %s
                    ORDER BY role DESC, dashboard_email
                    """,
                    (supermarket_code,),
                )

                rows = cur.fetchall()

    users = []

    for r in rows:
        users.append(
            {
                "dashboard_email": r[0],
                "role": r[1],
                "is_active": r[2],
            }
        )

    return users


def add_user(
    *,
    supermarket_code: str,
    email: str,
    role: str,
):

    if role not in {"OWNER", "MANAGER", "STAFF"}:
        raise ValueError("Invalid role.")

    with get_conn() as conn:
        with conn:
            with conn.cursor() as cur:

                # remove any existing invite for this email
                cur.execute(
                    """
                    DELETE FROM bringit.store_registration_tokens
                    WHERE supermarket_code = %s
                      AND auth_email = %s
                    """,
                    (
                        supermarket_code,
                        email,
                    ),
                )

                # create registration token
                cur.execute(
                    """
                    INSERT INTO bringit.store_registration_tokens
                    (
                        supermarket_code,
                        auth_email,
                        expires_at
                    )
                    VALUES (%s,%s, now() + interval '24 hours')
                    RETURNING token
                    """,
                    (
                        supermarket_code,
                        email,
                    ),
                )

                token = cur.fetchone()[0]

    # send invite email using existing email sender
    from backend.store.auth.email_sender import send_registration_email

    print(
    "INVITE LINK:",
    f"https://dashboard.bringitnow.site/complete.html?token={token}"
    )

    send_registration_email(
        email=email,
        token=token
    )

    return {
        "status": "invite_sent",
        "email": email
    }


# ============================================================
# HTTP ENDPOINTS (SECURED)
# ============================================================

def promote_user_endpoint(request):

    token = request.headers.get("Authorization")

    if not token:
        raise ValueError("Missing Authorization header.")

    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1]

    auth = verify_jwt(token)

    check_permission(auth["role"], "MANAGE_USERS")

    supermarket_code = auth["supermarket_code"]

    data = request.json or {}

    target_email = data.get("target_email")
    new_role = data.get("new_role")

    if not target_email or not new_role:
        raise ValueError("Missing required fields.")

    return promote_user(
        supermarket_code=supermarket_code,
        target_email=target_email,
        new_role=new_role,
    )


def deactivate_user_endpoint(request):

    token = request.headers.get("Authorization")

    if not token:
        raise ValueError("Missing Authorization header.")

    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1]

    auth = verify_jwt(token)

    check_permission(auth["role"], "MANAGE_USERS")

    supermarket_code = auth["supermarket_code"]

    data = request.json or {}

    target_email = data.get("target_email")

    if not target_email:
        raise ValueError("Missing target_email.")

    return deactivate_user(
        supermarket_code=supermarket_code,
        target_email=target_email,
    )


def list_users_endpoint(request):

    token = request.headers.get("Authorization")

    if not token:
        raise ValueError("Missing Authorization header.")

    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1]

    auth = verify_jwt(token)

    check_permission(auth["role"], "MANAGE_USERS")

    supermarket_code = auth["supermarket_code"]

    users = list_users(
        supermarket_code=supermarket_code
    )

    return {
        "status": "ok",
        "users": users
    }


def add_user_endpoint(request):

    token = request.headers.get("Authorization")

    if not token:
        raise ValueError("Missing Authorization header.")

    if token.startswith("Bearer "):
        token = token.split(" ", 1)[1]

    auth = verify_jwt(token)

    check_permission(auth["role"], "MANAGE_USERS")

    supermarket_code = auth["supermarket_code"]

    data = request.json or {}

    email = data.get("email")
    role = data.get("role")

    if not email or not role:
        raise ValueError("Missing required fields.")

    return add_user(
        supermarket_code=supermarket_code,
        email=email,
        role=role,
    )