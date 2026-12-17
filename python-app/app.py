import math
import os
import socket
import time

from flask import Flask, jsonify, request

app = Flask(__name__)


@app.get("/api/message")
def message():
    return jsonify(message="Who's there?", application="Container-Kubernetes HW")


@app.get("/api/info")
def info():
    return jsonify(hostname=socket.gethostname(), version="2.0")


@app.get("/api/compute")
def compute():
    try:
        seconds = int(request.args.get("seconds", "5"))
    except ValueError:
        return jsonify(error="seconds must be a positive integer"), 400

    if seconds < 1:
        return jsonify(error="seconds must be a positive integer"), 400
    seconds = min(seconds, 15)

    start = time.monotonic()
    number = 2
    prime_count = 0
    while time.monotonic() - start < seconds:
        is_prime = True
        for divisor in range(2, math.isqrt(number) + 1):
            if number % divisor == 0:
                is_prime = False
                break

        if is_prime:
            prime_count += 1
        number += 1

    return jsonify(
        hostname=socket.gethostname(),
        execution_time=round(time.monotonic() - start, 2),
        calculation="prime numbers calc",
        result=prime_count,
    )


@app.get("/health")
def health():
    return jsonify(status="ok")


if __name__ == "__main__":
    mode = os.environ.get("APP_MODE", "server")
    if mode == "server":
        app.run(host="0.0.0.0", port=5000)
    elif mode == "load-generator":
        from load_generator import run

        run()
    else:
        raise ValueError(f"Unknown APP_MODE: {mode}")
