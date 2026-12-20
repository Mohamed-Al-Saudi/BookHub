import json
import sqlite3

from pathlib import Path

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

app = Flask(__name__)
app.secret_key = "bookhub-development-key"

BASE_DIR = Path(__file__).parent
DATABASE = BASE_DIR / "bookhub.db"
CATALOG = BASE_DIR / "data" / "books.json"


def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                total REAL NOT NULL,
                items TEXT NOT NULL
            );
        """)


def load_books():
    if not CATALOG.exists():
        return []

    with open(CATALOG, encoding="utf-8") as file:
        return json.load(file)


def get_book(book_id):
    return next(
        (book for book in load_books()
         if book["id"] == book_id),
        None
    )


def cart_items():
    cart = session.get("cart", {})
    items = []

    for book_id, quantity in cart.items():
        book = get_book(int(book_id))

        if book:
            items.append({
                **book,
                "quantity": quantity,
                "subtotal": book["price"] * quantity
            })

    return items


@app.context_processor
def global_variables():
    return {
        "cart_count": sum(
            session.get("cart", {}).values()
        ),
        "categories": sorted({
            b["category"] for b in load_books()
        })
    }


@app.route("/")
def home():
    books = load_books()

    query = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    page = max(1, request.args.get("page", 1, type=int))

    if query:
        books = [
            b for b in books
            if query.lower() in b["title"].lower()
            or query.lower() in b["author"].lower()
        ]

    if category:
        books = [
            b for b in books
            if b["category"] == category
        ]

    total = len(books)
    per_page = 24
    pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, pages)

    start = (page - 1) * per_page

    return render_template(
        "home.html",
        books=books[start:start + per_page],
        query=query,
        category=category,
        page=page,
        pages=pages,
        total=total
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        if not username or not password:
            flash("Please complete all fields.")
            return render_template("register.html")

        try:
            with get_db() as db:
                db.execute(
                    "INSERT INTO users (username, password) "
                    "VALUES (?, ?)",
                    (username, generate_password_hash(password))
                )

            flash("Account created. Please log in.")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("Username already exists.")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]

        with get_db() as db:
            user = db.execute(
                "SELECT * FROM users WHERE username = ?",
                (username,)
            ).fetchone()

        if user and check_password_hash(
            user["password"], password
        ):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("home"))

        flash("Invalid username or password.")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("username", None)
    return redirect(url_for("home"))


@app.route("/add-to-cart/<int:book_id>", methods=["POST"])
def add_to_cart(book_id):
    if not get_book(book_id):
        flash("Book not found.")
        return redirect(url_for("home"))

    cart = session.get("cart", {})
    key = str(book_id)
    cart[key] = cart.get(key, 0) + 1
    session["cart"] = cart

    flash("Book added to your cart.")
    return redirect(request.referrer or url_for("home"))


@app.route("/cart")
def cart():
    items = cart_items()
    total = sum(item["subtotal"] for item in items)

    return render_template(
        "cart.html",
        items=items,
        total=total
    )


@app.route("/remove/<int:book_id>", methods=["POST"])
def remove_from_cart(book_id):
    cart = session.get("cart", {})
    cart.pop(str(book_id), None)
    session["cart"] = cart

    return redirect(url_for("cart"))


@app.route("/checkout", methods=["POST"])
def checkout():
    if "user_id" not in session:
        flash("Please log in before checkout.")
        return redirect(url_for("login"))

    items = cart_items()

    if not items:
        return redirect(url_for("cart"))

    total = sum(item["subtotal"] for item in items)

    with get_db() as db:
        cursor = db.execute(
            "INSERT INTO orders (user_id, total, items) "
            "VALUES (?, ?, ?)",
            (
                session["user_id"],
                total,
                json.dumps(items, ensure_ascii=False)
            )
        )

        order_id = cursor.lastrowid

    session["cart"] = {}

    return render_template(
        "receipt.html",
        items=items,
        total=total,
        order_id=order_id
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
