"""
JOTTO STORE — Flask Backend
Run:  pip install flask flask-cors
      python app.py
"""

from flask import Flask, request, jsonify, session
from flask_cors import CORS
from datetime import datetime, timedelta
import json
import os
import uuid

app = Flask(__name__)
app.secret_key = "jotto-secret-key-change-in-production"
CORS(app, supports_credentials=True)

# ─────────────────────────────────────────────
# In-memory "database" (replace with SQLite /
# PostgreSQL / MongoDB in production)
# ─────────────────────────────────────────────

PRODUCTS = [
    {
        "id": 1,
        "name": "Luxury Hamper",
        "price": 2999,
        "category": "luxury-hampers",
        "image": "https://images.unsplash.com/photo-1513475382585-d06e58bcb0e0",
        "description": "A premium hamper curated for every occasion.",
        "stock": 20,
        "rating": 4.8,
    },
    {
        "id": 2,
        "name": "Premium Gift Box",
        "price": 1999,
        "category": "birthday",
        "image": "https://images.unsplash.com/photo-1549465220-1a8b9238cd48",
        "description": "Elegant gift box perfect for birthdays and anniversaries.",
        "stock": 35,
        "rating": 4.6,
    },
    {
        "id": 3,
        "name": "Personalized Name Frame",
        "price": 899,
        "category": "personalized",
        "image": "https://images.unsplash.com/photo-1512909006721-3d6018887383",
        "description": "A beautifully crafted frame personalised with a name or message.",
        "stock": 50,
        "rating": 4.9,
    },
    {
        "id": 4,
        "name": "Anniversary Special Box",
        "price": 3499,
        "category": "anniversary",
        "image": "https://images.unsplash.com/photo-1549465220-1a8b9238cd48",
        "description": "Celebrate love with this luxurious anniversary keepsake.",
        "stock": 15,
        "rating": 4.7,
    },
    {
        "id": 5,
        "name": "Corporate Gift Set",
        "price": 4999,
        "category": "corporate",
        "image": "https://images.unsplash.com/photo-1513475382585-d06e58bcb0e0",
        "description": "Strengthen business bonds with this premium corporate set.",
        "stock": 25,
        "rating": 4.5,
    },
]

CATEGORIES = [
    {"id": "birthday",        "name": "Birthday Gifts",       "icon": "🎂", "description": "Make birthdays extra special"},
    {"id": "anniversary",     "name": "Anniversary Gifts",    "icon": "💍", "description": "Celebrate love and memories"},
    {"id": "personalized",    "name": "Personalized Gifts",   "icon": "✨", "description": "Unique gifts made just for them"},
    {"id": "luxury-hampers",  "name": "Luxury Hampers",       "icon": "🎁", "description": "Premium hampers for every occasion"},
    {"id": "corporate",       "name": "Corporate Gifts",      "icon": "🏢", "description": "Strengthen business relationships"},
]

# Simple stores (use a DB in production)
newsletters   = []   # {"email": ..., "subscribed_at": ...}
orders        = []   # order dicts
inquiries     = []   # contact form submissions
carts         = {}   # session_id -> {product_id: quantity}

# Sale end time — 24 hours from server start
SALE_END_TIME = datetime.utcnow() + timedelta(hours=24)


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def get_cart(session_id: str) -> dict:
    return carts.setdefault(session_id, {})


def find_product(product_id: int):
    return next((p for p in PRODUCTS if p["id"] == product_id), None)


def cart_summary(cart: dict) -> dict:
    items, total = [], 0
    for pid_str, qty in cart.items():
        product = find_product(int(pid_str))
        if product:
            subtotal = product["price"] * qty
            total += subtotal
            items.append({**product, "quantity": qty, "subtotal": subtotal})
    return {"items": items, "total": total, "item_count": len(items)}


# ─────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────

# ── Health ──────────────────────────────────

@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "store": "JOTTO STORE"})


# ── Categories ──────────────────────────────

@app.route("/api/categories", methods=["GET"])
def get_categories():
    return jsonify({"categories": CATEGORIES})


# ── Products ────────────────────────────────

@app.route("/api/products", methods=["GET"])
def get_products():
    category = request.args.get("category")
    sort     = request.args.get("sort", "default")   # price_asc | price_desc | rating
    q        = request.args.get("q", "").lower()

    result = list(PRODUCTS)

    if category:
        result = [p for p in result if p["category"] == category]

    if q:
        result = [p for p in result if q in p["name"].lower() or q in p["description"].lower()]

    if sort == "price_asc":
        result.sort(key=lambda p: p["price"])
    elif sort == "price_desc":
        result.sort(key=lambda p: p["price"], reverse=True)
    elif sort == "rating":
        result.sort(key=lambda p: p["rating"], reverse=True)

    return jsonify({"products": result, "count": len(result)})


@app.route("/api/products/<int:product_id>", methods=["GET"])
def get_product(product_id):
    product = find_product(product_id)
    if not product:
        return jsonify({"error": "Product not found"}), 404
    return jsonify({"product": product})


# ── Cart ────────────────────────────────────

@app.route("/api/cart", methods=["GET"])
def view_cart():
    sid  = request.args.get("session_id") or str(uuid.uuid4())
    cart = get_cart(sid)
    return jsonify({"session_id": sid, **cart_summary(cart)})


@app.route("/api/cart/add", methods=["POST"])
def add_to_cart():
    data       = request.get_json(silent=True) or {}
    sid        = data.get("session_id") or str(uuid.uuid4())
    product_id = data.get("product_id")
    quantity   = int(data.get("quantity", 1))

    if not product_id:
        return jsonify({"error": "product_id is required"}), 400

    product = find_product(int(product_id))
    if not product:
        return jsonify({"error": "Product not found"}), 404

    cart = get_cart(sid)
    current_qty = cart.get(str(product_id), 0)

    if current_qty + quantity > product["stock"]:
        return jsonify({"error": f"Only {product['stock']} units in stock"}), 400

    cart[str(product_id)] = current_qty + quantity

    return jsonify({"session_id": sid, "message": "Added to cart", **cart_summary(cart)})


@app.route("/api/cart/remove", methods=["POST"])
def remove_from_cart():
    data       = request.get_json(silent=True) or {}
    sid        = data.get("session_id")
    product_id = str(data.get("product_id", ""))

    if not sid or not product_id:
        return jsonify({"error": "session_id and product_id are required"}), 400

    cart = get_cart(sid)
    cart.pop(product_id, None)

    return jsonify({"session_id": sid, "message": "Removed from cart", **cart_summary(cart)})


@app.route("/api/cart/update", methods=["POST"])
def update_cart():
    data       = request.get_json(silent=True) or {}
    sid        = data.get("session_id")
    product_id = str(data.get("product_id", ""))
    quantity   = int(data.get("quantity", 1))

    if not sid or not product_id:
        return jsonify({"error": "session_id and product_id are required"}), 400

    cart = get_cart(sid)

    if quantity <= 0:
        cart.pop(product_id, None)
    else:
        product = find_product(int(product_id))
        if product and quantity > product["stock"]:
            return jsonify({"error": f"Only {product['stock']} in stock"}), 400
        cart[product_id] = quantity

    return jsonify({"session_id": sid, "message": "Cart updated", **cart_summary(cart)})


# ── Orders ──────────────────────────────────

@app.route("/api/orders", methods=["POST"])
def place_order():
    data = request.get_json(silent=True) or {}

    required = ["session_id", "name", "email", "phone", "address"]
    missing  = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    sid  = data["session_id"]
    cart = get_cart(sid)
    if not cart:
        return jsonify({"error": "Cart is empty"}), 400

    summary  = cart_summary(cart)
    order_id = f"JOTTO-{uuid.uuid4().hex[:8].upper()}"

    order = {
        "order_id":   order_id,
        "customer": {
            "name":    data["name"],
            "email":   data["email"],
            "phone":   data["phone"],
            "address": data["address"],
        },
        "items":      summary["items"],
        "total":      summary["total"],
        "status":     "confirmed",
        "placed_at":  datetime.utcnow().isoformat(),
    }

    orders.append(order)
    carts.pop(sid, None)   # clear the cart after order

    return jsonify({
        "message":  "Order placed successfully!",
        "order_id": order_id,
        "total":    summary["total"],
    }), 201


@app.route("/api/orders/<order_id>", methods=["GET"])
def get_order(order_id):
    order = next((o for o in orders if o["order_id"] == order_id), None)
    if not order:
        return jsonify({"error": "Order not found"}), 404
    return jsonify({"order": order})


# ── Newsletter ──────────────────────────────

@app.route("/api/newsletter/subscribe", methods=["POST"])
def subscribe_newsletter():
    data  = request.get_json(silent=True) or {}
    email = data.get("email", "").strip().lower()

    if not email or "@" not in email:
        return jsonify({"error": "A valid email is required"}), 400

    if any(n["email"] == email for n in newsletters):
        return jsonify({"message": "You're already subscribed — thanks!"}), 200

    newsletters.append({"email": email, "subscribed_at": datetime.utcnow().isoformat()})
    return jsonify({"message": "Subscribed successfully! Welcome to JOTTO STORE."}), 201


# ── Contact / Inquiry ───────────────────────

@app.route("/api/contact", methods=["POST"])
def contact():
    data = request.get_json(silent=True) or {}

    required = ["name", "email", "message"]
    missing  = [f for f in required if not data.get(f)]
    if missing:
        return jsonify({"error": f"Missing fields: {', '.join(missing)}"}), 400

    inquiry = {
        "id":         str(uuid.uuid4()),
        "name":       data["name"],
        "email":      data["email"],
        "phone":      data.get("phone", ""),
        "message":    data["message"],
        "created_at": datetime.utcnow().isoformat(),
    }
    inquiries.append(inquiry)

    return jsonify({"message": "Thanks for reaching out! We'll get back to you within 24 hours."}), 201


# ── Sale Timer ──────────────────────────────

@app.route("/api/sale/timer", methods=["GET"])
def sale_timer():
    remaining = SALE_END_TIME - datetime.utcnow()
    if remaining.total_seconds() <= 0:
        return jsonify({"hours": 0, "minutes": 0, "seconds": 0, "expired": True})

    total_seconds = int(remaining.total_seconds())
    hours, rem    = divmod(total_seconds, 3600)
    minutes, secs = divmod(rem, 60)

    return jsonify({
        "hours":   hours,
        "minutes": minutes,
        "seconds": secs,
        "expired": False,
        "ends_at": SALE_END_TIME.isoformat(),
    })


# ── Testimonials ────────────────────────────

TESTIMONIALS = [
    {"name": "Priya S.",  "rating": 5, "text": "Absolutely stunning packaging. The luxury hamper made my sister cry happy tears!"},
    {"name": "Rahul M.",  "rating": 5, "text": "Ordered a corporate gift set for 20 employees. Delivered on time with perfect branding."},
    {"name": "Anita K.",  "rating": 5, "text": "The personalized frame is a masterpiece. Will definitely order again."},
]

@app.route("/api/testimonials", methods=["GET"])
def get_testimonials():
    return jsonify({"testimonials": TESTIMONIALS})


# ── Admin (simple, no auth — add JWT in prod) ─

@app.route("/api/admin/orders", methods=["GET"])
def admin_orders():
    return jsonify({"orders": orders, "count": len(orders)})


@app.route("/api/admin/newsletters", methods=["GET"])
def admin_newsletters():
    return jsonify({"subscribers": newsletters, "count": len(newsletters)})


@app.route("/api/admin/inquiries", methods=["GET"])
def admin_inquiries():
    return jsonify({"inquiries": inquiries, "count": len(inquiries)})


# ─────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True, port=5000)