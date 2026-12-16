from functools import wraps

from flask import abort, redirect, session, url_for

from app.extensions import get_db


def get_current_user():
    return session.get("user")


def user_is_admin(username=None):
    if username is None:
        user = session.get("user")
        if not user:
            return False
        username = user.get("username")

    if not username:
        return False

    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1
            FROM admins
            WHERE username = %s
            LIMIT 1
            """,
            (username,),
        )
        return cursor.fetchone() is not None

def login_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not get_current_user():
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not get_current_user():
            return redirect(url_for("auth.login"))

        if not user_is_admin():
            abort(403)

        return view(*args, **kwargs)

    return wrapped_view
