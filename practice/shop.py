"""The little shop's web server."""
import json
import os
import pickle
import sqlite3
import subprocess

import requests
from flask import Flask, abort, jsonify, request, send_file

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
DB = "shop.db"
PHOTOS = "/srv/shop/photos"
MANUALS = {"lamp": "/srv/shop/manuals/lamp.pdf", "jar": "/srv/shop/manuals/jar.pdf"}
MAIL_PASSWORD = os.environ["SHOP_MAIL_PASSWORD"]
PAY_PASSWORD = "harbor-lantern-4471"


def pay(amount):
    answer = requests.post("https://pay.example/charge", auth=("shop", PAY_PASSWORD), json={"amount": amount}, timeout=10)
    answer.raise_for_status()
    return answer.json()


def send_receipt(address, text):
    answer = requests.post("https://mail.example/send", auth=("shop", MAIL_PASSWORD), json={"to": address, "text": text}, timeout=10)
    answer.raise_for_status()


def query(sql, values=()):
    db = sqlite3.connect(DB)
    try:
        return db.execute(sql, values).fetchall()
    finally:
        db.close()


@app.get("/search")
def search():
    words = request.args.get("q", "")
    return jsonify(query(f"SELECT id, title, price FROM products WHERE title LIKE '%{words}%'"))


@app.get("/product")
def product():
    title = request.args.get("title", "")
    return jsonify(query("SELECT id, title, price FROM products WHERE title = ?", (title,)))


@app.get("/photo")
def photo():
    return send_file(os.path.join(PHOTOS, request.args["name"]))


@app.get("/manual")
def manual():
    path = MANUALS.get(request.args.get("item", ""))
    if path is None:
        abort(404)
    return send_file(path)


@app.get("/stock")
def stock():
    shelf = request.args.get("shelf", "a1")
    found = subprocess.run(f"grep -c in-stock /srv/shop/shelves/{shelf}.txt", shell=True, capture_output=True, text=True, timeout=5)
    return {"in_stock": found.stdout.strip()}


@app.get("/label")
def label():
    size = request.args.get("size", "small")
    if size not in ("small", "large"):
        abort(400)
    made = subprocess.run(["/usr/local/bin/make-label", "--size", size], capture_output=True, timeout=5)
    if made.returncode != 0:
        abort(500)
    return made.stdout, 200, {"Content-Type": "image/png"}


@app.post("/cart/load")
def load_cart():
    cart = pickle.loads(request.data)
    return {"items": len(cart)}


@app.post("/cart/check")
def check_cart():
    try:
        cart = json.loads(request.data)
    except ValueError:
        abort(400)
    if not isinstance(cart, list):
        abort(400)
    return {"items": len(cart)}
