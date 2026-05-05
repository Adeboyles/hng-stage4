import os
import time
import random
from datetime import datetime, timezone
from flask import Flask, jsonify, request

app = Flask(__name__)

MODE = os.environ.get("MODE", "stable")
VERSION = os.environ.get("APP_VERSION", "1.0.0")
PORT = int(os.environ.get("APP_PORT", 3000))

START_TIME = time.time()

chaos_state = {"mode": None, "duration": 0, "rate": 0.0}


def apply_chaos():
    if chaos_state["mode"] == "slow":
        time.sleep(chaos_state["duration"])
    elif chaos_state["mode"] == "error":
        if random.random() < chaos_state["rate"]:
            return jsonify({"error": "chaos error injected"}), 500
    return None


def make_response(data, status=200):
    resp = jsonify(data)
    if MODE == "canary":
        resp.headers["X-Mode"] = "canary"
    return resp, status


@app.route("/")
def index():
    if MODE == "canary":
        chaos_result = apply_chaos()
        if chaos_result:
            return chaos_result
    data = {
        "message": "Welcome to SwiftDeploy",
        "mode": MODE,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }
    return make_response(data)


@app.route("/healthz")
def healthz():
    uptime = int(time.time() - START_TIME)
    data = {
        "status": "ok",
        "mode": MODE,
        "uptime": uptime
    }
    return make_response(data)


@app.route("/chaos", methods=["POST"])
def chaos():
    if MODE != "canary":
        return jsonify({"error": "chaos only available in canary mode"}), 403

    body = request.get_json()
    if not body or "mode" not in body:
        return jsonify({"error": "invalid request body"}), 400

    chaos_mode = body.get("mode")

    if chaos_mode == "slow":
        duration = body.get("duration", 1)
        chaos_state["mode"] = "slow"
        chaos_state["duration"] = duration
        return make_response({"message": f"chaos activated: slow for {duration}s"})

    elif chaos_mode == "error":
        rate = body.get("rate", 0.5)
        chaos_state["mode"] = "error"
        chaos_state["rate"] = rate
        return make_response({"message": f"chaos activated: error rate {rate}"})

    elif chaos_mode == "recover":
        chaos_state["mode"] = None
        chaos_state["duration"] = 0
        chaos_state["rate"] = 0.0
        return make_response({"message": "chaos cancelled, service recovered"})

    return jsonify({"error": "unknown chaos mode"}), 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=PORT)
