from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from app.auth import admin_required, get_current_user
from app.extensions import get_db


admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def get_vote_or_404(vote_id):
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT *
            FROM elections
            WHERE id = %s
            LIMIT 1 {'FOR UPDATE' if request.method == 'POST' else ''}
            """,
            (vote_id,),
        )
        vote = cursor.fetchone()

    if vote is None:
        abort(404)

    return vote


@admin_bp.get("/")
@admin_required
def dashboard():
    return render_template(
        "admin/dashboard.html",
        user=get_current_user(),
    )


@admin_bp.get("/votes")
@admin_required
def votes():
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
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
                ends_at,
                created_by,
                created_at,
                updated_at
            FROM elections
            ORDER BY created_at DESC, id DESC
            """
        )
        vote_rows = cursor.fetchall()

    return render_template(
        "admin/votes.html",
        votes=vote_rows,
    )


@admin_bp.route("/votes/new", methods=["GET", "POST"])
@admin_required
def create_vote():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        voting_type = request.form.get("voting_type", "").strip()
        starts_at = request.form.get("starts_at", "").strip() or None
        ends_at = request.form.get("ends_at", "").strip() or None

        allow_vote_edit = 1 if request.form.get("allow_vote_edit") else 0
        show_results_before_close = (
            1 if request.form.get("show_results_before_close") else 0
        )

        allowed_types = {
            "single_choice",
            "multiple_choice",
            "yes_no_abstain",
        }

        if not title:
            flash("Vote title is required.", "danger")
            return render_template(
                "admin/vote_form.html",
                form=request.form,
            )

        if voting_type not in allowed_types:
            flash("Please select a valid voting method.", "danger")
            return render_template(
                "admin/vote_form.html",
                form=request.form,
            )

        if voting_type == "multiple_choice":
            try:
                max_choices = int(
                    request.form.get("max_choices", "1")
                )
            except ValueError:
                max_choices = 0

            if max_choices < 1:
                flash(
                    "Maximum choices must be at least 1.",
                    "danger",
                )
                return render_template(
                    "admin/vote_form.html",
                    form=request.form,
                )
        else:
            max_choices = 1

        if starts_at and ends_at and starts_at >= ends_at:
            flash(
                "The closing time must be later than the opening time.",
                "danger",
            )
            return render_template(
                "admin/vote_form.html",
                form=request.form,
            )

        user = get_current_user()
        created_by = user["username"]

        db = get_db()

        with db.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO elections (
                    title,
                    description,
                    status,
                    voting_type,
                    max_choices,
                    allow_vote_edit,
                    show_results_before_close,
                    starts_at,
                    ends_at,
                    created_by
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    title,
                    description or None,
                    "draft",
                    voting_type,
                    max_choices,
                    allow_vote_edit,
                    show_results_before_close,
                    starts_at,
                    ends_at,
                    created_by,
                ),
            )

            vote_id = cursor.lastrowid

            if voting_type == "yes_no_abstain":
                cursor.executemany(
                    """
                    INSERT INTO election_options (
                        election_id,
                        label,
                        display_order
                    )
                    VALUES (%s, %s, %s)
                    """,
                    [
                        (vote_id, "Yes", 1),
                        (vote_id, "No", 2),
                        (vote_id, "Abstain", 3),
                    ],
                )

        db.commit()

        flash("Vote created successfully.", "success")
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    return render_template(
        "admin/vote_form.html",
        form={},
    )


@admin_bp.get("/votes/<int:vote_id>")
@admin_required
def vote_detail(vote_id):
    vote = get_vote_or_404(vote_id)
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                id,
                label,
                description,
                display_order,
                created_at
            FROM election_options
            WHERE election_id = %s
            ORDER BY display_order ASC, id ASC
            """,
            (vote_id,),
        )
        options = cursor.fetchall()

    return render_template(
        "admin/vote_detail.html",
        vote=vote,
        options=options,
    )


@admin_bp.post("/votes/<int:vote_id>/options")
@admin_required
def add_vote_option(vote_id):
    vote = get_vote_or_404(vote_id)

    if vote["status"] != "draft":
        flash(
            "Options can only be changed while the vote is in draft.",
            "danger",
        )
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    if vote["voting_type"] == "yes_no_abstain":
        flash(
            "Yes / No / Abstain options are managed automatically.",
            "warning",
        )
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    label = request.form.get("label", "").strip()
    description = request.form.get("description", "").strip()

    if not label:
        flash("Option label is required.", "danger")
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT COALESCE(MAX(display_order), 0) + 1 AS next_order
            FROM election_options
            WHERE election_id = %s
            """,
            (vote_id,),
        )
        next_order = cursor.fetchone()["next_order"]

        cursor.execute(
            """
            INSERT INTO election_options (
                election_id,
                label,
                description,
                display_order
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                vote_id,
                label,
                description or None,
                next_order,
            ),
        )

    db.commit()

    flash("Option added.", "success")
    return redirect(
        url_for("admin.vote_detail", vote_id=vote_id)
    )


@admin_bp.route(
    "/votes/<int:vote_id>/options/<int:option_id>/edit",
    methods=["GET", "POST"],
)
@admin_required
def edit_vote_option(vote_id, option_id):
    vote = get_vote_or_404(vote_id)

    if vote["status"] != "draft":
        flash(
            "Options can only be edited while the vote is in draft.",
            "danger",
        )
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    if vote["voting_type"] == "yes_no_abstain":
        flash(
            "Yes / No / Abstain options are managed automatically.",
            "warning",
        )
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                id,
                election_id,
                label,
                description,
                display_order
            FROM election_options
            WHERE id = %s
              AND election_id = %s
            LIMIT 1
            """,
            (option_id, vote_id),
        )
        option = cursor.fetchone()

    if option is None:
        abort(404)

    if request.method == "POST":
        label = request.form.get("label", "").strip()
        description = request.form.get("description", "").strip()

        if not label:
            flash("Option label is required.", "danger")
            return render_template(
                "admin/option_edit.html",
                vote=vote,
                option=option,
                form=request.form,
            )

        with db.cursor() as cursor:
            cursor.execute(
                """
                UPDATE election_options
                SET
                    label = %s,
                    description = %s
                WHERE id = %s
                  AND election_id = %s
                """,
                (
                    label,
                    description or None,
                    option_id,
                    vote_id,
                ),
            )

        db.commit()

        flash("Option updated.", "success")
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    form = {
        "label": option["label"],
        "description": option["description"] or "",
    }

    return render_template(
        "admin/option_edit.html",
        vote=vote,
        option=option,
        form=form,
    )



@admin_bp.post("/votes/<int:vote_id>/options/<int:option_id>/delete")
@admin_required
def delete_vote_option(vote_id, option_id):
    vote = get_vote_or_404(vote_id)

    if vote["status"] != "draft":
        flash(
            "Options can only be deleted while the vote is in draft.",
            "danger",
        )
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    if vote["voting_type"] == "yes_no_abstain":
        flash(
            "Yes / No / Abstain options cannot be deleted.",
            "warning",
        )
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM election_options
            WHERE id = %s
              AND election_id = %s
            """,
            (option_id, vote_id),
        )

    db.commit()

    flash("Option deleted.", "success")
    return redirect(
        url_for("admin.vote_detail", vote_id=vote_id)
    )


@admin_bp.post("/votes/<int:vote_id>/status")
@admin_required
def change_vote_status(vote_id):
    vote = get_vote_or_404(vote_id)
    new_status = request.form.get("status", "").strip()

    allowed_transitions = {
        "draft": {"open", "archived"},
        "open": {"closed"},
        "closed": {"archived"},
        "archived": set(),
    }

    if new_status not in allowed_transitions.get(vote["status"], set()):
        flash("This status change is not allowed.", "danger")
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*) AS option_count
            FROM election_options
            WHERE election_id = %s
            """,
            (vote_id,),
        )
        option_count = cursor.fetchone()["option_count"]

        if new_status == "open" and option_count < 2:
            flash(
                "Add at least two voting options before opening the vote.",
                "danger",
            )
            return redirect(
                url_for("admin.vote_detail", vote_id=vote_id)
            )

        cursor.execute(
            """
            UPDATE elections
            SET status = %s
            WHERE id = %s
            """,
            (new_status, vote_id),
        )

    db.commit()

    flash(
        f"Vote status changed to {new_status}.",
        "success",
    )

    return redirect(
        url_for("admin.vote_detail", vote_id=vote_id)
    )



@admin_bp.route("/votes/<int:vote_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_vote(vote_id):
    vote = get_vote_or_404(vote_id)

    if vote["status"] != "draft":
        flash(
            "Only draft votes can be edited.",
            "danger",
        )
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        voting_type = request.form.get("voting_type", "").strip()
        starts_at = request.form.get("starts_at", "").strip() or None
        ends_at = request.form.get("ends_at", "").strip() or None

        allow_vote_edit = 1 if request.form.get("allow_vote_edit") else 0
        show_results_before_close = (
            1 if request.form.get("show_results_before_close") else 0
        )

        allowed_types = {
            "single_choice",
            "multiple_choice",
            "yes_no_abstain",
        }

        if not title:
            flash("Vote title is required.", "danger")
            return render_template(
                "admin/vote_edit.html",
                vote=vote,
                form=request.form,
            )

        if voting_type not in allowed_types:
            flash("Please select a valid voting method.", "danger")
            return render_template(
                "admin/vote_edit.html",
                vote=vote,
                form=request.form,
            )

        if voting_type == "multiple_choice":
            try:
                max_choices = int(
                    request.form.get("max_choices", "1")
                )
            except ValueError:
                max_choices = 0

            if max_choices < 1:
                flash(
                    "Maximum choices must be at least 1.",
                    "danger",
                )
                return render_template(
                    "admin/vote_edit.html",
                    vote=vote,
                    form=request.form,
                )
        else:
            max_choices = 1

        if starts_at and ends_at and starts_at >= ends_at:
            flash(
                "The closing time must be later than the opening time.",
                "danger",
            )
            return render_template(
                "admin/vote_edit.html",
                vote=vote,
                form=request.form,
            )

        starts_at_db = (
            starts_at.replace("T", " ") if starts_at else None
        )
        ends_at_db = (
            ends_at.replace("T", " ") if ends_at else None
        )

        db = get_db()

        with db.cursor() as cursor:
            cursor.execute(
                """
                UPDATE elections
                SET
                    title = %s,
                    description = %s,
                    voting_type = %s,
                    max_choices = %s,
                    allow_vote_edit = %s,
                    show_results_before_close = %s,
                    starts_at = %s,
                    ends_at = %s
                WHERE id = %s
                  AND status = 'draft'
                """,
                (
                    title,
                    description or None,
                    voting_type,
                    max_choices,
                    allow_vote_edit,
                    show_results_before_close,
                    starts_at_db,
                    ends_at_db,
                    vote_id,
                ),
            )

            if voting_type == "yes_no_abstain":
                cursor.execute(
                    """
                    DELETE FROM election_options
                    WHERE election_id = %s
                    """,
                    (vote_id,),
                )

                cursor.executemany(
                    """
                    INSERT INTO election_options (
                        election_id,
                        label,
                        display_order
                    )
                    VALUES (%s, %s, %s)
                    """,
                    [
                        (vote_id, "Yes", 1),
                        (vote_id, "No", 2),
                        (vote_id, "Abstain", 3),
                    ],
                )

        db.commit()

        flash("Vote settings updated.", "success")
        return redirect(
            url_for("admin.vote_detail", vote_id=vote_id)
        )

    form = {
        "title": vote["title"],
        "description": vote["description"] or "",
        "voting_type": vote["voting_type"],
        "max_choices": vote["max_choices"],
        "allow_vote_edit": vote["allow_vote_edit"],
        "show_results_before_close": vote[
            "show_results_before_close"
        ],
        "starts_at": (
            vote["starts_at"].strftime("%Y-%m-%dT%H:%M")
            if vote["starts_at"]
            else ""
        ),
        "ends_at": (
            vote["ends_at"].strftime("%Y-%m-%dT%H:%M")
            if vote["ends_at"]
            else ""
        ),
    }

    return render_template(
        "admin/vote_edit.html",
        vote=vote,
        form=form,
    )



@admin_bp.route("/votes/<int:vote_id>/delete", methods=["POST"])
@admin_required
def delete_vote(vote_id):
    vote = get_vote_or_404(vote_id)
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT COUNT(*) AS vote_count
            FROM votes
            WHERE election_id = %s
            """,
            (vote_id,),
        )
        vote_count = cursor.fetchone()["vote_count"]

        cursor.execute(
            """
            DELETE FROM eligible_voters
            WHERE election_id = %s
            """,
            (vote_id,),
        )

        cursor.execute(
            """
            DELETE FROM election_options
            WHERE election_id = %s
            """,
            (vote_id,),
        )

        cursor.execute(
            """
            DELETE FROM elections
            WHERE id = %s
            """,
            (vote_id,),
        )

        deleted = cursor.rowcount

    if not deleted:
        db.rollback()
        flash("The vote could not be deleted.", "danger")
        return redirect(url_for("admin.votes"))

    db.commit()

    flash(
        f'Vote "{vote["title"]}" was permanently deleted.',
        "success",
    )
    return redirect(url_for("admin.votes"))



@admin_bp.get("/sc-members")
@admin_required
def sc_members():
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                id,
                username,
                added_by,
                created_at
            FROM sc_members
            ORDER BY username ASC
            """
        )
        members = cursor.fetchall()

        cursor.execute(
            """
            SELECT
                id,
                username,
                added_by,
                created_at
            FROM admins
            ORDER BY username ASC
            """
        )
        admins = cursor.fetchall()

    return render_template(
        "admin/sc_members.html",
        members=members,
        admins=admins,
    )


@admin_bp.post("/sc-members/add")
@admin_required
def add_sc_member():
    username = request.form.get("username", "").strip()

    if not username:
        flash("Username is required.", "danger")
        return redirect(url_for("admin.sc_members"))

    user = get_current_user()
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM sc_members
            WHERE username = %s
            LIMIT 1
            """,
            (username,),
        )

        if cursor.fetchone():
            flash(
                "This user is already an SC member.",
                "warning",
            )
            return redirect(url_for("admin.sc_members"))

        cursor.execute(
            """
            INSERT INTO sc_members (
                username,
                added_by
            )
            VALUES (%s, %s)
            """,
            (
                username,
                user["username"],
            ),
        )

    db.commit()

    flash("Committee member added.", "success")
    return redirect(url_for("admin.sc_members"))


@admin_bp.post("/sc-members/<int:member_id>/delete")
@admin_required
def delete_sc_member(member_id):
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM sc_members
            WHERE id = %s
            """,
            (member_id,),
        )

        if cursor.rowcount == 0:
            abort(404)

    db.commit()

    flash("Committee member removed.", "success")
    return redirect(url_for("admin.sc_members"))




@admin_bp.post("/admins/add")
@admin_required
def add_admin():
    username = request.form.get("username", "").strip()

    if not username:
        flash("Username is required", "danger")
        return redirect(url_for("admin.sc_members"))

    user = get_current_user()
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT id
            FROM admins
            WHERE username = %s
            LIMIT 1
            """,
            (username,),
        )

        if cursor.fetchone():
            flash("This user is already an admin", "warning")
            return redirect(url_for("admin.sc_members"))

        cursor.execute(
            """
            INSERT INTO admins (
                username,
                added_by
            )
            VALUES (%s, %s)
            """,
            (
                username,
                user["username"],
            ),
        )

    db.commit()

    flash("Admin added", "success")
    return redirect(url_for("admin.sc_members"))


@admin_bp.post("/admins/<int:admin_id>/delete")
@admin_required
def delete_admin(admin_id):
    db = get_db()

    with db.cursor() as cursor:
        # Lock the current administrator rows before checking the last-admin rule.
        cursor.execute("SELECT id FROM admins ORDER BY id FOR UPDATE")
        admin_ids = {row["id"] for row in cursor.fetchall()}
        if admin_id not in admin_ids:
            abort(404)
        if len(admin_ids) <= 1:
            flash("The last administrator cannot be removed.", "warning")
            return redirect(url_for("admin.sc_members"))

        cursor.execute(
            """
            DELETE FROM admins
            WHERE id = %s
            """,
            (admin_id,),
        )

        if cursor.rowcount == 0:
            abort(404)

    db.commit()

    flash("Admin removed", "success")
    return redirect(url_for("admin.sc_members"))

@admin_bp.get("/votes/<int:vote_id>/results")
@admin_required
def results(vote_id):
    vote = get_vote_or_404(vote_id)

    db = get_db()

    with db.cursor() as cursor:

        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM votes
            WHERE election_id=%s
            """,
            (vote_id,),
        )
        total_votes = cursor.fetchone()["total"]

        cursor.execute(
            """
            SELECT
                o.id,
                o.label,
                COUNT(vc.id) AS votes
            FROM election_options o
            LEFT JOIN vote_choices vc
              ON vc.option_id=o.id
            LEFT JOIN votes v
              ON v.id=vc.vote_id
             AND v.election_id=%s
            WHERE o.election_id=%s
            GROUP BY o.id,o.label
            ORDER BY votes DESC,o.display_order,o.id
            """,
            (vote_id, vote_id),
        )

        results = cursor.fetchall()

    return render_template(
        "admin/results.html",
        vote=vote,
        results=results,
        total_votes=total_votes,
    )


@admin_bp.get("/results")
@admin_required
def results_list():
    db = get_db()

    with db.cursor() as cursor:
        cursor.execute(
            """
            SELECT
                e.id,
                e.title,
                e.status,
                e.voting_type,
                e.created_at,
                COUNT(DISTINCT v.id) AS total_votes
            FROM elections e
            LEFT JOIN votes v
              ON v.election_id = e.id
            GROUP BY
                e.id,
                e.title,
                e.status,
                e.voting_type,
                e.created_at
            ORDER BY e.created_at DESC, e.id DESC
            """
        )

        votes = cursor.fetchall()

    return render_template(
        "admin/results_list.html",
        votes=votes,
    )
