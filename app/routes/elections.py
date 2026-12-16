from flask import Blueprint, render_template

from app.auth import get_current_user, user_is_admin


elections_bp = Blueprint("elections", __name__)


@elections_bp.get("/")
def index():
    user = get_current_user()

    return render_template(
        "index.html",
        user=user,
        is_admin=user_is_admin() if user else False,
    )
