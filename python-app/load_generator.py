import os
import time
from concurrent.futures import ThreadPoolExecutor

import requests


def send_request(backend_url, compute_duration):
    try:
        response = requests.get(
            f"{backend_url.rstrip('/')}/api/compute",
            params={"seconds": compute_duration},
            timeout=30,
        )
        response.raise_for_status()
        print(f"Response: {response.text}", flush=True)
    except requests.RequestException as error:
        print(f"Request failed: {error}", flush=True)


def run():
    backend_url = os.environ["BACKEND_URL"]
    request_interval = float(os.environ["REQUEST_INTERVAL"])
    compute_duration = int(os.environ["COMPUTE_DURATION"])
    concurrent_requests = int(os.environ["CONCURRENT_REQUESTS"])

    if request_interval < 0 or not 1 <= compute_duration <= 15 or concurrent_requests < 1:
        raise ValueError("Invalid load generator configuration")

    with ThreadPoolExecutor(max_workers=concurrent_requests) as executor:
        while True:
            futures = []
            for _ in range(concurrent_requests):
                futures.append(executor.submit(send_request, backend_url, compute_duration))

            for future in futures:
                future.result()

            time.sleep(request_interval)
