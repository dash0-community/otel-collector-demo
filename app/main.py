import random
import sqlite3
import time
from contextlib import closing

from flask import Flask, abort, jsonify
from opentelemetry import trace

app = Flask(__name__)
tracer = trace.get_tracer("shop")

DB_PATH = "/tmp/shop.db"

ITEMS = [
    (1, "Coffee beans", 14.5),
    (2, "Grinder", 89.0),
    (3, "Pour-over kettle", 42.0),
]


def query(sql, params=()):
    # The instrumentation traces cursors from an instrumented connection.
    # conn.execute() and "with conn" bypass it, so this uses neither.
    with closing(sqlite3.connect(DB_PATH, timeout=5, autocommit=True)) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        cursor.execute(sql, params)
        return cursor.fetchall(), cursor.lastrowid


def init_db():
    query(
        "CREATE TABLE IF NOT EXISTS items "
        "(id INTEGER PRIMARY KEY, name TEXT, price REAL, stock INTEGER)"
    )
    query(
        "CREATE TABLE IF NOT EXISTS orders "
        "(id INTEGER PRIMARY KEY, item_id INTEGER, amount REAL, created_at REAL)"
    )
    for item in ITEMS:
        query(
            "INSERT OR REPLACE INTO items (id, name, price, stock) VALUES (?, ?, ?, 1000)",
            item,
        )


@app.get("/")
def index():
    time.sleep(random.uniform(0.005, 0.02))
    return jsonify(service="shop", status="ok")


@app.get("/healthz")
def healthz():
    return jsonify(status="ok")


@app.get("/items")
def list_items():
    rows, _ = query("SELECT id, name, price FROM items")
    return jsonify([dict(row) for row in rows])


@app.post("/items/<int:item_id>/checkout")
def checkout(item_id):
    rows, _ = query("SELECT id, price, stock FROM items WHERE id = ?", (item_id,))
    if not rows:
        abort(404)
    item = rows[0]

    with tracer.start_as_current_span("reserve_inventory") as span:
        span.set_attribute("shop.item.id", item_id)
        query(
            "UPDATE items SET stock = stock - 1 WHERE id = ? AND stock > 0",
            (item_id,),
        )

    with tracer.start_as_current_span("charge_payment") as span:
        span.set_attribute("shop.item.id", item_id)
        span.set_attribute("shop.payment.amount", item["price"])
        time.sleep(random.uniform(0.05, 0.2))
        declined = random.random() < 0.1

        if declined:
            # A home-grown attribute name. The semantic conventions call
            # this error.type.
            span.set_attribute("error_type", "payment_declined")
            span.set_status(trace.StatusCode.ERROR, "payment declined")

    if declined:
        with tracer.start_as_current_span("release_inventory"):
            query("UPDATE items SET stock = stock + 1 WHERE id = ?", (item_id,))
        return jsonify(error="payment declined"), 502

    with tracer.start_as_current_span("create_order"):
        _, order_id = query(
            "INSERT INTO orders (item_id, amount, created_at) VALUES (?, ?, ?)",
            (item_id, item["price"], time.time()),
        )

    return jsonify(order_id=order_id, item_id=item_id, status="confirmed")


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
