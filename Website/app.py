import json
import os
import re
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "bookhub-development-key")

BASE_DIR = Path(__file__).parent
DATABASE = BASE_DIR / "bookhub.db"
CATALOG = BASE_DIR / "data" / "books.json"

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8


# ----------------------------------------------------------------- database
def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


def init_db():
    with get_db() as db:
        columns = [r["name"] for r in db.execute("PRAGMA table_info(users)")]

        # Old versions stored a "username"; the new one uses name + email.
        if columns and "email" not in columns:
            db.execute("DROP TABLE users")

        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                total REAL NOT NULL,
                items TEXT NOT NULL,
                created_at TEXT
            );
        """)

        order_columns = [r["name"] for r in db.execute("PRAGMA table_info(orders)")]
        if "created_at" not in order_columns:
            db.execute("ALTER TABLE orders ADD COLUMN created_at TEXT")


# ------------------------------------------------------------------ catalog
_catalog_cache = {"mtime": None, "books": []}


def load_books():
    """Reads data/books.json and reloads it automatically when it changes."""
    if not CATALOG.exists():
        return []

    mtime = CATALOG.stat().st_mtime
    if _catalog_cache["mtime"] != mtime:
        with open(CATALOG, encoding="utf-8") as file:
            _catalog_cache["books"] = json.load(file)
        _catalog_cache["mtime"] = mtime

    return _catalog_cache["books"]


def get_book(book_id):
    return next((b for b in load_books() if b["id"] == book_id), None)


def store_currency():
    books = load_books()
    if not books:
        return "USD"
    return Counter(b.get("currency", "USD") for b in books).most_common(1)[0][0]


def cart_items():
    items = []
    for book_id, quantity in session.get("cart", {}).items():
        book = get_book(int(book_id))
        if book:
            items.append({
                **book,
                "quantity": quantity,
                "subtotal": round(book["price"] * quantity, 2),
            })
    return items


@app.context_processor
def global_variables():
    # Categories keep the order in which they appear in the catalog.
    categories = list(dict.fromkeys(b["category"] for b in load_books()))
    return {
        "cart_count": sum(session.get("cart", {}).values()),
        "categories": categories,
        "currency": store_currency(),
    }


# ------------------------------------------------------------------- helpers
def safe_next_url(target):
    """Only allow redirects to pages inside this site."""
    if target:
        parsed = urlparse(target)
        if not parsed.netloc and not parsed.scheme and target.startswith("/"):
            return target
    return url_for("home")


# ------------------------------------------------------------------- routes
@app.route("/")
def home():
    books = load_books()

    query = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    page = max(1, request.args.get("page", 1, type=int))

    if query:
        q = query.lower()
        books = [b for b in books
                 if q in b["title"].lower() or q in b["author"].lower()]

    if category:
        books = [b for b in books if b["category"] == category]

    total = len(books)
    per_page = 24
    pages = max(1, (total + per_page - 1) // per_page)
    page = min(page, pages)
    start = (page - 1) * per_page

    return render_template(
        "home.html",
        books=books[start:start + per_page],
        query=query, category=category,
        page=page, pages=pages, total=total,
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("home"))

    form = {"name": "", "email": ""}

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        form = {"name": name, "email": email}

        error = None
        if not name or not email or not password:
            error = "Please complete all fields."
        elif not EMAIL_PATTERN.match(email):
            error = "Please enter a valid email address."
        elif len(password) < MIN_PASSWORD_LENGTH:
            error = f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
        elif password != confirm:
            error = "Passwords do not match."

        if error:
            flash(error, "error")
            return render_template("register.html", form=form)

        try:
            with get_db() as db:
                db.execute(
                    "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                    (name, email, generate_password_hash(password)),
                )
        except sqlite3.IntegrityError:
            flash("An account with this email already exists.", "error")
            return render_template("register.html", form=form)

        flash("Account created successfully. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form=form)


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("home"))

    email = ""
    next_url = request.args.get("next") or request.form.get("next", "")

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        with get_db() as db:
            user = db.execute(
                "SELECT * FROM users WHERE email = ?", (email,)
            ).fetchone()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            flash(f"Welcome back, {user['name'].split()[0]}!", "success")
            return redirect(safe_next_url(next_url))

        flash("Invalid email or password.", "error")

    return render_template("login.html", email=email, next_url=next_url)


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("name", None)
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


@app.route("/add-to-cart/<int:book_id>", methods=["POST"])
def add_to_cart(book_id):
    if not get_book(book_id):
        flash("Book not found.", "error")
        return redirect(url_for("home"))

    cart = session.get("cart", {})
    key = str(book_id)
    cart[key] = cart.get(key, 0) + 1
    session["cart"] = cart

    flash("Book added to your cart.", "success")
    return redirect(request.referrer or url_for("home"))


@app.route("/cart")
def cart():
    items = cart_items()
    total = round(sum(item["subtotal"] for item in items), 2)
    return render_template("cart.html", items=items, total=total)


@app.route("/remove/<int:book_id>", methods=["POST"])
def remove_from_cart(book_id):
    cart = session.get("cart", {})
    cart.pop(str(book_id), None)
    session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["POST"])
def checkout():
    if "user_id" not in session:
        flash("Please log in before checkout.", "error")
        return redirect(url_for("login", next=url_for("cart")))

    items = cart_items()
    if not items:
        return redirect(url_for("cart"))

    total = round(sum(item["subtotal"] for item in items), 2)
    created_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    with get_db() as db:
        cursor = db.execute(
            "INSERT INTO orders (user_id, total, items, created_at) "
            "VALUES (?, ?, ?, ?)",
            (session["user_id"], total,
             json.dumps(items, ensure_ascii=False), created_at),
        )
        order_id = cursor.lastrowid

    session["cart"] = {}

    order = {"id": order_id, "total": total, "date": created_at}
    return render_template("receipt.html", items=items, order=order)


init_db()

if __name__ == "__main__":
    app.run(debug=True)
