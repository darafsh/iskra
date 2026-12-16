from datetime import datetime

from flask import (
    Blueprint,
    current_app,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app.auth import get_current_user, login_required, user_is_admin
from app.extensions import get_db
from zoneinfo import ZoneInfo


voting_bp = Blueprint("voting", __name__, url_prefix="/vote")


def get_open_vote_or_404(vote_id, lock=False):
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT
                id,
                title,
                description,
                status,
                voting_type,
                max_choices,
                allow_vote_edit,
                show_results_before_close,
                starts_at,
                ends_at
            FROM elections
            WHERE id = %s
            LIMIT 1 {"FOR UPDATE" if lock else ""}
            """,
            (vote_id,),
        )
        vote = cursor.fetchone()

    if vote is None:
        abort(404)

    now = datetime.now(ZoneInfo(current_app.config["VOTING_TIMEZONE"])).replace(tzinfo=None)

    if vote["status"] != "open":
        abort(404)

    if vote["starts_at"] and now < vote["starts_at"]:
        abort(404)

    if vote["ends_at"] and now > vote["ends_at"]:
        abort(404)

    return vote


def user_is_eligible(vote_id, user):
    if user_is_admin(user.get("username")):
        return True

    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT 1
            FROM sc_members
            WHERE username = %s
            LIMIT 1
            """,
            (user.get("username"),),
        )
        return cursor.fetchone() is not None


@voting_bp.get("/")
@login_required
def available_votes():
    user = get_current_user()
    username = user.get("username")
    now = datetime.now(ZoneInfo(current_app.config["VOTING_TIMEZONE"])).replace(tzinfo=None)
    db = get_db()

    eligible = user_is_eligible(None, user)

    if not eligible:
        votes = []
    else:
        with db.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    e.id,
                    e.title,
                    e.description,
                    e.voting_type,
                    e.max_choices,
                    e.allow_vote_edit,
                    e.starts_at,
                    e.ends_at,
                    EXISTS(
                        SELECT 1
                        FROM votes v
                        WHERE v.election_id = e.id
                          AND v.username = %s
                    ) AS has_voted
                FROM elections e
                WHERE e.status = 'open'
                  AND (e.starts_at IS NULL OR e.starts_at <= %s)
                  AND (e.ends_at IS NULL OR e.ends_at >= %s)
                ORDER BY e.created_at DESC, e.id DESC
                """,
                (
                    username,
                    now,
                    now,
                ),
            )
            votes = cursor.fetchall()

    return render_template(
        "voting/available_votes.html",
        votes=votes,
        user=user,
        is_admin=user_is_admin(),
    )


@voting_bp.get("/<int:vote_id>")
@login_required
def ballot(vote_id):
    user = get_current_user()
    username = user.get("username")
    vote = get_open_vote_or_404(vote_id)

    if not user_is_eligible(vote_id, user):
        abort(403)

    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                id,
                label,
                description,
                display_order
            FROM election_options
            WHERE election_id = %s
            ORDER BY display_order ASC, id ASC
            """,
            (vote_id,),
        )
        options = cursor.fetchall()

        cursor.execute(
            """
            SELECT id
            FROM votes
            WHERE election_id = %s
              AND username = %s
            LIMIT 1
            """,
            (
                vote_id,
                username,
            ),
        )
        submitted_vote = cursor.fetchone()

        selected_option_ids = []

        if submitted_vote:
            cursor.execute(
                """
                SELECT option_id
                FROM vote_choices
                WHERE vote_id = %s
                ORDER BY id ASC
                """,
                (submitted_vote["id"],),
            )
            selected_option_ids = [
                row["option_id"]
                for row in cursor.fetchall()
            ]

    return render_template(
        "voting/ballot.html",
        vote=vote,
        options=options,
        selected_option_ids=selected_option_ids,
        has_voted=submitted_vote is not None,
        is_admin=user_is_admin(),
    )


@voting_bp.post("/<int:vote_id>")
@login_required
def submit_vote(vote_id):
    user = get_current_user()
    username = user.get("username")
    vote = get_open_vote_or_404(vote_id, lock=True)

    if not user_is_eligible(vote_id, user):
        abort(403)

    raw_option_ids = request.form.getlist("option_ids")

    try:
        option_ids = [int(option_id) for option_id in raw_option_ids]
    except (TypeError, ValueError):
        abort(400)

    # Remove duplicates while preserving order.
    option_ids = list(dict.fromkeys(option_ids))

    if not option_ids:
        flash("Please choose at least one option.", "danger")
        return redirect(
            url_for("voting.ballot", vote_id=vote_id)
        )

    if vote["voting_type"] == "multiple_choice":
        max_choices = int(vote["max_choices"] or 1)

        if len(option_ids) > max_choices:
            flash(
                f"You can select up to {max_choices} options.",
                "danger",
            )
            return redirect(
                url_for("voting.ballot", vote_id=vote_id)
            )
    elif len(option_ids) != 1:
        flash("Please choose exactly one option.", "danger")
        return redirect(
            url_for("voting.ballot", vote_id=vote_id)
        )

    db = get_db()

    with db.cursor() as cursor:
        placeholders = ", ".join(["%s"] * len(option_ids))

        cursor.execute(
            f"""
            SELECT id
            FROM election_options
            WHERE election_id = %s
              AND id IN ({placeholders})
            """,
            (vote_id, *option_ids),
        )

        valid_option_ids = {
            row["id"]
            for row in cursor.fetchall()
        }

        if valid_option_ids != set(option_ids):
            abort(400)

        cursor.execute(
            """
            SELECT id
            FROM votes
            WHERE election_id = %s
              AND username = %s
            LIMIT 1
            """,
            (
                vote_id,
                username,
            ),
        )

        existing = cursor.fetchone()

        if existing:
            if not vote["allow_vote_edit"]:
                flash("Vote editing is disabled.", "warning")
                return redirect(
                    url_for("voting.ballot", vote_id=vote_id)
                )

            cursor.execute(
                """
                DELETE FROM vote_choices
                WHERE vote_id = %s
                """,
                (existing["id"],),
            )

            vote_row = existing["id"]

        else:
            cursor.execute(
                """
                INSERT INTO votes (
                    election_id,
                    username
                )
                VALUES (%s, %s)
                """,
                (
                    vote_id,
                    username,
                ),
            )

            vote_row = cursor.lastrowid

        cursor.executemany(
            """
            INSERT INTO vote_choices (
                vote_id,
                option_id
            )
            VALUES (%s, %s)
            """,
            [
                (vote_row, option_id)
                for option_id in option_ids
            ],
        )

    db.commit()

    flash("Your vote has been recorded.", "success")

    return redirect(
        url_for("voting.ballot", vote_id=vote_id)
    )

