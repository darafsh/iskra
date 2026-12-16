from urllib.parse import urlencode

from flask import (
    Blueprint,
    current_app,
    redirect,
    request,
    session,
    url_for,
)
from mwoauth import (
    ConsumerToken,
    RequestToken,
    complete,
    identify,
    initiate,
)


auth_bp = Blueprint("auth", __name__, url_prefix="/auth")

MEDIAWIKI_INDEX = "https://meta.wikimedia.org/w/index.php"


def get_consumer_token():
    return ConsumerToken(
        current_app.config["OAUTH_CONSUMER_KEY"],
        current_app.config["OAUTH_CONSUMER_SECRET"],
    )


@auth_bp.get("/login")
def login():
    consumer_token = get_consumer_token()

    redirect_url, request_token = initiate(
        MEDIAWIKI_INDEX,
        consumer_token,
    )

    session["oauth_request_token"] = request_token.key
    session["oauth_request_secret"] = request_token.secret

    return redirect(redirect_url)


@auth_bp.get("/callback")
def callback():
    token_key = session.get("oauth_request_token")
    token_secret = session.get("oauth_request_secret")

    if not token_key or not token_secret:
        return "OAuth session is missing or expired.", 400

    if request.args.get("oauth_token") != token_key:
        session.clear()
        return "OAuth token does not match the login session.", 400

    if not request.args.get("oauth_verifier"):
        return "OAuth authorization was cancelled or failed.", 400

    request_token = RequestToken(token_key, token_secret)
    consumer_token = get_consumer_token()

    response_query_string = urlencode(request.args.to_dict()).encode("utf-8")

    try:
        access_token = complete(
            MEDIAWIKI_INDEX,
            consumer_token,
            request_token,
            response_query_string,
        )

        identity = identify(
            MEDIAWIKI_INDEX,
            consumer_token,
            access_token,
        )
    except Exception:
        current_app.logger.warning("Wikimedia OAuth callback failed")
        session.clear()
        return "Wikimedia login failed. Please try again.", 500

    username = identity.get("username")

    if not username:
        session.clear()
        return "Wikimedia did not return a username.", 500

    session.clear()
    session["user"] = {
        "username": username,
        "central_id": identity.get("sub"),
    }

    return redirect(url_for("elections.index"))


@auth_bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("elections.index"))
