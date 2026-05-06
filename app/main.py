import os
import time
import random
from datetime import datetime, timezone
from flask import Flask, jsonify, request, Response
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)

MODE = os.environ.get("MODE", "stable")
VERSION = os.environ.get("APP_VERSION", "1.0.0")
PORT = int(os.environ.get("APP_PORT", 3000))

START_TIME = time.time()

chaos_state = {"mode": None, "duration": 0, "rate": 0.0}

# Prometheus metrics
REQUEST_COUNT = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'path', 'status_code']
)
REQUEST_LATENCY = Histogram(
    'http_request_duration_seconds',
    'HTTP request latency',
    ['method', 'path'],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0]
)
UPTIME_GAUGE = Gauge('app_uptime_seconds', 'App uptime in seconds')
MODE_GAUGE = Gauge('app_mode', 'App mode: 0=stable 1=canary')
CHAOS_GAUGE = Gauge('chaos_active', 'Chaos state: 0=none 1=slow 2=error')


def update_gauges():
    UPTIME_GAUGE.set(time.time() - START_TIME)
    MODE_GAUGE.set(1 if MODE == "canary" else 0)
    if chaos_state["mode"] == "slow":
        CHAOS_GAUGE.set(1)
    elif chaos_state["mode"] == "error":
        CHAOS_GAUGE.set(2)
    else:
        CHAOS_GAUGE.set(0)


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


@app.before_request
def start_timer():
    request._start_time = time.time()


@app.after_request
def record_metrics(response):
    latency = time.time() - request._start_time
    path = request.path
    method = request.method
    status = str(response.status_code)
    REQUEST_COUNT.labels(method=method, path=path, status_code=status).inc()
    REQUEST_LATENCY.labels(method=method, path=path).observe(latency)
    update_gauges()
    return response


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


@app.route("/metrics")
def metrics():
    update_gauges()
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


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
