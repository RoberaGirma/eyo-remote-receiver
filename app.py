
import os
import time
from datetime import datetime, timezone
from threading import Lock

from flask import Flask, request, jsonify

app = Flask(__name__)

# Only the EYO training website may submit through a browser.
ALLOWED_ORIGIN = "https://roberagirma.github.io"

# Configure this secret in Render, not in GitHub.
RETRIEVAL_TOKEN = os.environ.get("RETRIEVAL_TOKEN")

records = []
next_id = 1
lock = Lock()

# Simple in-memory submission rate limit.
requests_by_ip = {}


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")

    if origin == ALLOWED_ORIGIN:
        response.headers["Access-Control-Allow-Origin"] = ALLOWED_ORIGIN
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"

    return response


@app.route("/submit", methods=["POST", "OPTIONS"])
def submit():
    global next_id

    if request.method == "OPTIONS":
        return "", 204

    ip = request.remote_addr or "unknown"
    now = time.time()

    # Allow at most 10 submissions per IP per minute.
    recent = [
        t for t in requests_by_ip.get(ip, [])
        if now - t < 60
    ]

    if len(recent) >= 10:
        return jsonify({"error": "Rate limit exceeded"}), 429

    recent.append(now)
    requests_by_ip[ip] = recent

    data = request.get_json(silent=True) or {}

    job = str(data.get("job", "")).strip()
    weight_value = data.get("weight")

    if not job or len(job) > 50:
        return jsonify({"error": "Invalid fictional job category"}), 400

    try:
        weight = float(weight_value)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid test weight"}), 400

    if not 1 <= weight <= 300:
        return jsonify({"error": "Test weight out of range"}), 400

    with lock:
        record = {
            "id": next_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "job": job,
            "weight": weight
        }

        records.append(record)
        next_id += 1

    return jsonify({
        "status": "success",
        "message": "Training submission received"
    }), 201


@app.route("/records", methods=["GET"])
def get_records():
    if not RETRIEVAL_TOKEN:
        return jsonify({"error": "Receiver not configured"}), 503

    supplied_token = request.headers.get("Authorization", "")

    if supplied_token != f"Bearer {RETRIEVAL_TOKEN}":
        return jsonify({"error": "Unauthorized"}), 401

    try:
        after_id = int(request.args.get("after", "0"))
    except ValueError:
        return jsonify({"error": "Invalid record ID"}), 400

    with lock:
        new_records = [
            record for record in records
            if record["id"] > after_id
        ]

    return jsonify({"records": new_records})


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "service": "EYO Training Receiver",
        "status": "running"
    })


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
