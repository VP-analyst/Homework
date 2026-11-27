import os
import sqlite3

from flask import Flask, g, redirect, render_template, request, url_for

app = Flask(__name__)

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "games.db")

SAVE_ERROR = "Не удалось сохранить данные в базе. Попробуйте ещё раз"


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    is_new = not os.path.exists(DATABASE)

    db = sqlite3.connect(DATABASE)
    try:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS games (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                name           TEXT    NOT NULL CHECK (length(trim(name)) > 0),
                purchase_price INTEGER NOT NULL CHECK (purchase_price >= 0),
                rating         INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 10),
                favorite       INTEGER NOT NULL DEFAULT 0 CHECK (favorite IN (0, 1))
            )
            """
        )
        if is_new:
            db.executemany(
                "INSERT INTO games (name, purchase_price, rating, favorite) "
                "VALUES (?, ?, ?, ?)",
                [
                    ("Civilization 6", 700, 7, 0),
                    ("EU4", 250, 9, 1),
                ],
            )
        db.commit()
    finally:
        db.close()


def get_game_or_none(game_id):
    return get_db().execute(
        "SELECT * FROM games WHERE id = ?", (game_id,)
    ).fetchone()


def validate_game_form(form):
    name = form.get("name", "").strip()
    purchase_price_raw = form.get("purchase_price", "").strip()
    rating_raw = form.get("rating", "").strip()
    favorite = "favorite" in form

    errors = []

    if not name:
        errors.append("Нужно непустое имя")

    purchase_price = None
    if not purchase_price_raw:
        errors.append("Нужна непустая цена покупки")
    else:
        try:
            purchase_price = int(purchase_price_raw)
            if purchase_price < 0:
                errors.append("Цена не может быть отрицательной")
        except ValueError:
            errors.append("Цена должна быть целым числом")

    rating = None
    if not rating_raw:
        errors.append("Нужна непустая оценка от 1 до 10")
    else:
        try:
            rating = int(rating_raw)
            if rating < 1 or rating > 10:
                errors.append("Оценка должна быть от 1 до 10")
        except ValueError:
            errors.append("Оценка должна быть целым числом")

    raw = {
        "name": name,
        "purchase_price": purchase_price_raw,
        "rating": rating_raw,
        "favorite": favorite,
    }
    clean = {
        "name": name,
        "purchase_price": purchase_price,
        "rating": rating,
        "favorite": int(favorite),
    }
    return errors, raw, clean


@app.route("/")
def index():
    games = get_db().execute("SELECT * FROM games ORDER BY id").fetchall()
    return render_template("index.html", games=games)


@app.route("/games/<int:game_id>")
def show_game(game_id):
    game = get_game_or_none(game_id)

    if game is None:
        return not_found()

    return render_template("show_game.html", game=game)


@app.route("/games/add", methods=["GET", "POST"])
def add_game():
    if request.method == "POST":
        errors, raw, clean = validate_game_form(request.form)

        if errors:
            return render_template("add_game.html", errors=errors, **raw)

        db = get_db()
        try:
            db.execute(
                "INSERT INTO games (name, purchase_price, rating, favorite) "
                "VALUES (?, ?, ?, ?)",
                (clean["name"], clean["purchase_price"],
                 clean["rating"], clean["favorite"]),
            )
            db.commit()
        except sqlite3.Error:
            db.rollback()
            return render_template("add_game.html", errors=[SAVE_ERROR],
                                   **raw), 500

        return redirect(url_for("index"))

    return render_template("add_game.html")


@app.route("/games/<int:game_id>/edit", methods=["GET", "POST"])
def edit_game(game_id):
    game = get_game_or_none(game_id)

    if game is None:
        return not_found()

    if request.method == "POST":
        errors, raw, clean = validate_game_form(request.form)

        if errors:
            return render_template("edit_game.html", game=game,
                                   errors=errors, **raw)

        db = get_db()
        try:
            cur = db.execute(
                "UPDATE games SET name = ?, purchase_price = ?, "
                "rating = ?, favorite = ? WHERE id = ?",
                (clean["name"], clean["purchase_price"],
                 clean["rating"], clean["favorite"], game_id),
            )
            db.commit()
        except sqlite3.Error:
            db.rollback()
            return render_template("edit_game.html", game=game,
                                   errors=[SAVE_ERROR], **raw), 500

        if cur.rowcount == 0:
            return not_found()

        return redirect(url_for("show_game", game_id=game_id))

    return render_template(
        "edit_game.html",
        game=game,
        name=game["name"],
        purchase_price=game["purchase_price"],
        rating=game["rating"],
        favorite=bool(game["favorite"]),
    )


@app.route("/games/<int:game_id>/delete", methods=["POST"])
def delete_game(game_id):
    db = get_db()
    cur = db.execute("DELETE FROM games WHERE id = ?", (game_id,))
    db.commit()

    if cur.rowcount == 0:
        return not_found()

    return redirect(url_for("index"))


init_db()

if __name__ == "__main__":
    app.run(debug=True)