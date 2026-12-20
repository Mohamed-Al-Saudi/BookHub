from flask import (
    Flask, render_template, request,
    redirect, url_for, session, flash
)
from werkzeug.security import (
    generate_password_hash, check_password_hash
)
import sqlite3
import os
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "bookhub-local-demo")

DATABASE = os.path.join(
    os.path.dirname(__file__), "database.db"
)


# Connect to the database
def get_db():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    return db


# Create database tables and sample books
def init_db():
    db = get_db()

    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            price INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            total INTEGER NOT NULL,
            date TEXT NOT NULL,
            items TEXT NOT NULL
        );
    """)

    if db.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO books (title, author, price) VALUES (?, ?, ?)",
            [
                ("Python Crash Course", "Eric Matthes", 350),
                ("Clean Code", "Robert C. Martin", 420),
                ("Introduction to Algorithms", "Thomas H. Cormen", 550),
                ("Artificial Intelligence", "Stuart Russell", 480),
                ("The Alchemist", "Paulo Coelho", 200),
                ("Atomic Habits", "James Clear", 280)
            ]
        )

    db.commit()
    db.close()


# Homepage
@app.route("/")
def home():
    db = get_db()
    books = db.execute("SELECT * FROM books").fetchall()
    db.close()
    return render_template("home.html", books=books)


# User registration
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or len(password) < 6:
            flash("Enter valid details. Password must be 6 characters or more.")
            return render_template("register.html")

        db = get_db()
        user = db.execute(
            "SELECT id FROM users WHERE email = ?", (email,)
        ).fetchone()

        if user:
            db.close()
            flash("Email already registered.")
            return render_template("register.html")

        db.execute(
            "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
            (name, email, generate_password_hash(password))
        )
        db.commit()
        db.close()

        flash("Account created successfully. Please log in.")
        return redirect(url_for("login"))

    return render_template("register.html")


# User login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        db = get_db()
        user = db.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        db.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            flash("Login successful.")
            return redirect(url_for("home"))

        flash("Invalid email or password.")

    return render_template("login.html")


# Logout
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Logged out successfully.")
    return redirect(url_for("home"))


# Add a book to the cart
@app.route("/add/<int:book_id>", methods=["POST"])
def add_to_cart(book_id):
    if "user_id" not in session:
        flash("Please log in first.")
        return redirect(url_for("login"))

    db = get_db()
    book = db.execute(
        "SELECT id FROM books WHERE id = ?", (book_id,)
    ).fetchone()
    db.close()

    if not book:
        flash("Book not found.")
        return redirect(url_for("home"))

    cart = session.get("cart", {})
    key = str(book_id)
    cart[key] = cart.get(key, 0) + 1
    session["cart"] = cart

    flash("Book added to cart.")
    return redirect(url_for("home"))


# Get cart items and calculate total
def get_cart_items():
    cart = session.get("cart", {})
    items = []
    total = 0
    db = get_db()

    for book_id, quantity in cart.items():
        book = db.execute(
            "SELECT * FROM books WHERE id = ?", (book_id,)
        ).fetchone()

        if book:
            subtotal = book["price"] * quantity
            items.append({
                "id": book["id"],
                "title": book["title"],
                "price": book["price"],
                "quantity": quantity,
                "subtotal": subtotal
            })
            total += subtotal

    db.close()
    return items, total


# Shopping cart
@app.route("/cart")
def cart():
    if "user_id" not in session:
        return redirect(url_for("login"))

    items, total = get_cart_items()
    return render_template("cart.html", items=items, total=total)


# Remove a book from the cart
@app.route("/remove/<int:book_id>", methods=["POST"])
def remove_from_cart(book_id):
    cart = session.get("cart", {})
    cart.pop(str(book_id), None)
    session["cart"] = cart
    return redirect(url_for("cart"))


# Generate receipt
@app.route("/checkout", methods=["POST"])
def checkout():
    if "user_id" not in session:
        return redirect(url_for("login"))

    items, total = get_cart_items()

    if not items:
        flash("Your cart is empty.")
        return redirect(url_for("cart"))

    import json

    date = datetime.now().strftime("%Y-%m-%d %H:%M")

    db = get_db()
    cursor = db.execute(
        """INSERT INTO orders (user_id, total, date, items)
           VALUES (?, ?, ?, ?)""",
        (session["user_id"], total, date, json.dumps(items))
    )
    order_id = cursor.lastrowid
    db.commit()
    db.close()

    session.pop("cart", None)
    return redirect(url_for("receipt", order_id=order_id))


# Display receipt
@app.route("/receipt/<int:order_id>")
def receipt(order_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    import json

    db = get_db()
    order = db.execute(
        "SELECT * FROM orders WHERE id = ? AND user_id = ?",
        (order_id, session["user_id"])
    ).fetchone()
    db.close()

    if not order:
        flash("Receipt not found.")
        return redirect(url_for("home"))

    items = json.loads(order["items"])
    return render_template("receipt.html", order=order, items=items)


if __name__ == "__main__":
    init_db()
    app.run()
