from __future__ import annotations

from functools import wraps

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from .db import get_db

VALID_STATUSES = {"new", "assigned", "in_progress", "done", "canceled"}
VALID_USER_ROLES = {"dispatcher", "master"}
STATUS_LABELS = {
    "new": "Новая",
    "assigned": "Назначена",
    "in_progress": "В работе",
    "done": "Завершена",
    "canceled": "Отменена",
}

bp = Blueprint("main", __name__)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("main.login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(role: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("main.login"))
            if g.user["role"] != role:
                abort(403, description="Недостаточно прав.")
            return view(*args, **kwargs)

        return wrapped

    return decorator


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("main.login"))
        if g.user["is_admin"] != 1:
            abort(403, description="Только администратор имеет доступ к этой странице.")
        return view(*args, **kwargs)

    return wrapped


@bp.before_app_request
def load_logged_in_user() -> None:
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
        return

    db = get_db()
    g.user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()


@bp.app_errorhandler(409)
def conflict_handler(error):
    if request.path.startswith("/api/"):
        return jsonify({"error": error.description}), 409
    return render_template("error.html", code=409, message=error.description), 409


@bp.route("/")
def index():
    return redirect(url_for("main.create_request"))


@bp.route("/login", methods=["GET", "POST"])
def login():
    db = get_db()
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        user = db.execute(
            "SELECT * FROM users WHERE username = ? AND password = ?",
            (username, password),
        ).fetchone()
        if user is None:
            flash("Неверный логин или пароль.", "error")
            return render_template("login.html")
        session.clear()
        session["user_id"] = user["id"]
        if user["is_admin"] == 1:
            return redirect(url_for("main.admin_dashboard"))
        if user["role"] == "dispatcher":
            return redirect(url_for("main.dispatcher_dashboard"))
        return redirect(url_for("main.master_dashboard"))
    return render_template("login.html")


@bp.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    users = db.execute(
        "SELECT id, name, username, role, is_admin FROM users ORDER BY is_admin DESC, name"
    ).fetchall()
    return render_template("admin.html", users=users, roles=sorted(VALID_USER_ROLES))


@bp.route("/admin/users", methods=["POST"])
@admin_required
def create_user():
    name = request.form.get("name", "").strip()
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    role = request.form.get("role", "").strip()

    if not name or not username or not password or role not in VALID_USER_ROLES:
        flash("Заполните все поля корректно.", "error")
        return redirect(url_for("main.admin_dashboard"))

    db = get_db()
    try:
        db.execute(
            """
            INSERT INTO users (name, username, password, role, is_admin)
            VALUES (?, ?, ?, ?, 0)
            """,
            (name, username, password, role),
        )
        db.commit()
        flash("Пользователь создан.", "success")
    except Exception:
        flash("Не удалось создать пользователя. Проверьте уникальность логина/имени.", "error")
    return redirect(url_for("main.admin_dashboard"))


@bp.route("/admin/users/<int:user_id>/role", methods=["POST"])
@admin_required
def update_user_role(user_id: int):
    role = request.form.get("role", "").strip()
    if role not in VALID_USER_ROLES:
        flash("Выберите корректную роль.", "error")
        return redirect(url_for("main.admin_dashboard"))

    db = get_db()
    target_user = db.execute("SELECT id, is_admin FROM users WHERE id = ?", (user_id,)).fetchone()
    if target_user is None:
        flash("Пользователь не найден.", "error")
        return redirect(url_for("main.admin_dashboard"))
    if target_user["is_admin"] == 1:
        flash("Нельзя менять роль администратора.", "error")
        return redirect(url_for("main.admin_dashboard"))

    db.execute("UPDATE users SET role = ? WHERE id = ?", (role, user_id))
    db.commit()
    flash("Роль обновлена.", "success")
    return redirect(url_for("main.admin_dashboard"))


@bp.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id: int):
    if user_id == g.user["id"]:
        flash("Нельзя удалить текущего администратора.", "error")
        return redirect(url_for("main.admin_dashboard"))

    db = get_db()
    target_user = db.execute("SELECT id, is_admin FROM users WHERE id = ?", (user_id,)).fetchone()
    if target_user is None:
        flash("Пользователь не найден.", "error")
        return redirect(url_for("main.admin_dashboard"))
    if target_user["is_admin"] == 1:
        flash("Нельзя удалить администратора.", "error")
        return redirect(url_for("main.admin_dashboard"))

    db.execute(
        """
        UPDATE requests
        SET assigned_to = NULL,
            status = CASE WHEN status IN ('assigned', 'in_progress') THEN 'new' ELSE status END,
            updated_at = CURRENT_TIMESTAMP
        WHERE assigned_to = ?
        """,
        (user_id,),
    )
    db.execute("DELETE FROM users WHERE id = ?", (user_id,))
    db.commit()
    flash("Пользователь удален.", "success")
    return redirect(url_for("main.admin_dashboard"))


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("main.login"))


@bp.route("/requests/new", methods=["GET", "POST"])
def create_request():
    if request.method == "POST":
        client_name = request.form.get("clientName", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        problem_text = request.form.get("problemText", "").strip()

        if not all([client_name, phone, address, problem_text]):
            flash("Все поля обязательны для заполнения.", "error")
            return render_template("new_request.html")

        db = get_db()
        db.execute(
            """
            INSERT INTO requests (client_name, phone, address, problem_text, status)
            VALUES (?, ?, ?, ?, 'new')
            """,
            (client_name, phone, address, problem_text),
        )
        db.commit()
        flash("Заявка создана.", "success")
        return redirect(url_for("main.create_request"))

    return render_template("new_request.html")


@bp.route("/dispatcher")
@role_required("dispatcher")
def dispatcher_dashboard():
    status_filter = request.args.get("status", "").strip()
    db = get_db()
    masters = db.execute(
        "SELECT id, name FROM users WHERE role = 'master' ORDER BY name"
    ).fetchall()

    query = """
        SELECT r.*, u.name AS assigned_to_name
        FROM requests r
        LEFT JOIN users u ON r.assigned_to = u.id
    """
    params: tuple = ()
    if status_filter and status_filter in VALID_STATUSES:
        query += " WHERE r.status = ?"
        params = (status_filter,)
    query += " ORDER BY r.created_at DESC"

    requests_data = db.execute(query, params).fetchall()
    return render_template(
        "dispatcher.html",
        requests=requests_data,
        masters=masters,
        status_filter=status_filter,
        statuses=sorted(VALID_STATUSES),
        status_labels=STATUS_LABELS,
    )


@bp.route("/dispatcher/requests/<int:request_id>/assign", methods=["POST"])
@role_required("dispatcher")
def assign_master(request_id: int):
    master_id = request.form.get("master_id", type=int)
    return _assign_master_to_request(request_id=request_id, master_id=master_id)


@bp.route("/dispatcher/assign", methods=["POST"])
@role_required("dispatcher")
def assign_master_from_modal():
    request_id = request.form.get("request_id", type=int)
    master_id = request.form.get("master_id", type=int)
    if request_id is None:
        flash("Не выбрана заявка для назначения.", "error")
        return redirect(url_for("main.dispatcher_dashboard"))
    return _assign_master_to_request(request_id=request_id, master_id=master_id)


def _assign_master_to_request(request_id: int, master_id: int | None):
    db = get_db()
    master = db.execute(
        "SELECT id FROM users WHERE id = ? AND role = 'master'", (master_id,)
    ).fetchone()
    if master is None:
        flash("Мастер не найден.", "error")
        return redirect(url_for("main.dispatcher_dashboard"))

    result = db.execute(
        """
        UPDATE requests
        SET assigned_to = ?, status = 'assigned', updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND status = 'new'
        """,
        (master_id, request_id),
    )
    db.commit()
    if result.rowcount == 0:
        flash("Назначение невозможно: заявка не в статусе new.", "error")
    else:
        flash("Мастер назначен.", "success")
    return redirect(url_for("main.dispatcher_dashboard"))


@bp.route("/dispatcher/requests/<int:request_id>/cancel", methods=["POST"])
@role_required("dispatcher")
def cancel_request(request_id: int):
    db = get_db()
    result = db.execute(
        """
        UPDATE requests
        SET status = 'canceled', updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND status IN ('new', 'assigned', 'in_progress')
        """,
        (request_id,),
    )
    db.commit()
    if result.rowcount == 0:
        flash("Отмена невозможна для текущего статуса.", "error")
    else:
        flash("Заявка отменена.", "success")
    return redirect(url_for("main.dispatcher_dashboard"))


@bp.route("/master")
@role_required("master")
def master_dashboard():
    db = get_db()
    requests_data = db.execute(
        """
        SELECT *
        FROM requests
        WHERE assigned_to = ?
        ORDER BY created_at DESC
        """,
        (g.user["id"],),
    ).fetchall()
    return render_template("master.html", requests=requests_data, status_labels=STATUS_LABELS)


def _take_request_in_work(db, request_id: int, master_id: int) -> bool:
    result = db.execute(
        """
        UPDATE requests
        SET status = 'in_progress', updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND assigned_to = ? AND status = 'assigned'
        """,
        (request_id, master_id),
    )
    db.commit()
    return result.rowcount == 1


@bp.route("/master/requests/<int:request_id>/take", methods=["POST"])
@role_required("master")
def take_request(request_id: int):
    db = get_db()
    success = _take_request_in_work(db, request_id, g.user["id"])
    if not success:
        abort(409, description="Заявка уже взята в работу или недоступна.")
    flash("Заявка переведена в работу.", "success")
    return redirect(url_for("main.master_dashboard"))


@bp.route("/master/requests/<int:request_id>/complete", methods=["POST"])
@role_required("master")
def complete_request(request_id: int):
    db = get_db()
    result = db.execute(
        """
        UPDATE requests
        SET status = 'done', updated_at = CURRENT_TIMESTAMP
        WHERE id = ? AND assigned_to = ? AND status = 'in_progress'
        """,
        (request_id, g.user["id"]),
    )
    db.commit()
    if result.rowcount == 0:
        flash("Нельзя завершить заявку в текущем статусе.", "error")
    else:
        flash("Заявка завершена.", "success")
    return redirect(url_for("main.master_dashboard"))


@bp.route("/api/requests/<int:request_id>/take", methods=["POST"])
def take_request_api(request_id: int):
    payload = request.get_json(silent=True) or {}
    master_id = payload.get("masterId")
    if not isinstance(master_id, int):
        return jsonify({"error": "Поле masterId (int) обязательно."}), 400

    db = get_db()
    success = _take_request_in_work(db, request_id, master_id)
    if not success:
        return (
            jsonify({"ok": False, "message": "Заявка уже взята в работу или недоступна."}),
            409,
        )
    return jsonify({"ok": True, "message": "Заявка взята в работу."}), 200
