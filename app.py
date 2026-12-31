
import os
import time
from datetime import datetime, timezone
from threading import Lock

from flask import Flask, request, jsonify

app = Flask(__name__)

# Authorized EYO training website origins
ALLOWED_ORIGINS = {
    "https://roberagirma.github.io",
    "https://eyolabawereness.github.io"
}

RETRIEVAL_TOKEN = os.environ.get("RETRIEVAL_TOKEN")

records = []
next_id = 1
lock = Lock()
requests_by_ip = {}


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")

    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "POST, OPTIONS"

    return response


@app.route("/submit", methods=["POST", "OPTIONS"])
def submit():
    global next_id

    # Handle browser CORS preflight request
    if request.method == "OPTIONS":
        return "", 204

    # Rate limiting: maximum 10 submissions per IP per minute
    ip = request.remote_addr or "unknown"
    now = time.time()

    recent = [
        t for t in requests_by_ip.get(ip, [])
        if now - t < 60
    ]

    if len(recent) >= 10:
        return jsonify({"error": "Rate limit exceeded"}), 429

    recent.append(now)
    requests_by_ip[ip] = recent

    # Read fictional training data
    data = request.get_json(silent=True) or {}

    job = str(data.get("job", "")).strip()
    weight = str(data.get("weight", "")).strip()

    # Validate job category
    if not job or len(job) > 50:
        return jsonify({
            "error": "Invalid fictional job category"
        }), 400

    # Validate weight field
    if not weight or len(weight) > 40:
        return jsonify({
            "error": "Enter a weight value up to 40 characters"
        }), 400

    # Save training record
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
    # Require configured retrieval token
    if not RETRIEVAL_TOKEN:
        return jsonify({
            "error": "Receiver not configured"
        }), 503

    supplied_token = request.headers.get("Authorization", "")

    if supplied_token != f"Bearer {RETRIEVAL_TOKEN}":
        return jsonify({
            "error": "Unauthorized"
        }), 401

    try:
        after_id = int(request.args.get("after", "0"))
    except ValueError:
        return jsonify({
            "error": "Invalid record ID"
        }), 400

    with lock:
        new_records = [
            record for record in records
            if record["id"] > after_id
        ]

    return jsonify({
        "records": new_records
    })


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "service": "EYO Training Receiver",
        "status": "running"
    })


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 10000))
    )
