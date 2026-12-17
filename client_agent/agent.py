
import time
import socket
import uuid
import os
from pathlib import Path

import requests
import psutil

from metrics_collector.collector import collect_service_health


SERVER_URL = "http://127.0.0.1:5000/api/metrics"

DEVICE_ID_FILE = Path(__file__).with_name("device_id.txt")

DEVICE_TOKEN = os.getenv("SMARTHEAL_DEVICE_TOKEN")


def get_device_id():
    """Generate a device ID once and reuse it."""

    if DEVICE_ID_FILE.exists():
        device_id = DEVICE_ID_FILE.read_text(
            encoding="utf-8"
        ).strip()

        if device_id:
            return device_id

    device_id = str(uuid.uuid4())

    DEVICE_ID_FILE.write_text(
        device_id,
        encoding="utf-8"
    )

    return device_id


DEVICE_ID = get_device_id()

COLLECTION_INTERVAL = 5


def collect_metrics():
    """Collect device metrics and health observations for configured services."""

    return {
        "device_id": DEVICE_ID,
        "hostname": socket.gethostname(),
        "cpu_usage_percent": psutil.cpu_percent(interval=1),
        "memory_percent": psutil.virtual_memory().percent,
        "service_metrics": collect_service_health(),
    }


def send_metrics(metrics):
    """Send metrics with device authentication."""

    headers = {
        "Authorization": f"Bearer {DEVICE_TOKEN}"
    }

    try:
        response = requests.post(
            SERVER_URL,
            json=metrics,
            headers=headers,
            timeout=5
        )

        response.raise_for_status()

        print("Metrics sent successfully:", response.json())

    except requests.RequestException as error:
        print("Unable to send metrics:", error)


def run_agent():

    if not DEVICE_TOKEN:
        print("ERROR: Device authentication token is missing.")
        print("Set SMARTHEAL_DEVICE_TOKEN before starting the agent.")
        return

    print("SmartHeal Client Agent started")
    print("Device ID:", DEVICE_ID)
    print("Hostname:", socket.gethostname())

    while True:
        metrics = collect_metrics()

        print("\nCollected metrics:")
        print(metrics)

        send_metrics(metrics)

        time.sleep(COLLECTION_INTERVAL)


if __name__ == "__main__":
    try:
        run_agent()
    except KeyboardInterrupt:
        print("\nSmartHeal Client Agent stopped.")
