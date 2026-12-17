
import json
import os
from pathlib import Path

import requests


SERVER_URL = "http://127.0.0.1:5000/api/metrics"

TOKEN_FILE = (
    Path(os.environ["LOCALAPPDATA"])
    / "SmartHeal"
    / "simulated_device_tokens.json"
)


simulated_systems = [
    {
        "device_id": "LAB-PC-001",
        "hostname": "LAB-PC-01",
        "cpu_usage_percent": 25.0,
        "memory_percent": 45.0
    },
    {
        "device_id": "LAB-PC-002",
        "hostname": "LAB-PC-02",
        "cpu_usage_percent": 35.0,
        "memory_percent": 94.0
    },
    {
        "device_id": "LAB-PC-003",
        "hostname": "LAB-PC-03",
        "cpu_usage_percent": 96.0,
        "memory_percent": 55.0
    }
]


def simulate_multiple_systems():

    if not TOKEN_FILE.exists():
        print("Simulation credentials not found.")
        return

    with open(TOKEN_FILE, "r", encoding="utf-8") as file:
        tokens = json.load(file)

    print("Starting authenticated multi-system simulation...\n")

    for system in simulated_systems:

        device_id = system["device_id"]
        token = tokens.get(device_id)

        if not token:
            print(f"{system['hostname']} - Token not found")
            continue

        headers = {
            "Authorization": f"Bearer {token}"
        }

        try:
            response = requests.post(
                SERVER_URL,
                json=system,
                headers=headers,
                timeout=5
            )

            response.raise_for_status()

            print(
                f"{system['hostname']} - "
                f"{response.json()['message']}"
            )

        except requests.RequestException as error:
            print(
                f"{system['hostname']} - "
                f"Transmission failed: {error}"
            )

    print("\nAuthenticated multi-system simulation completed.")


if __name__ == "__main__":
    simulate_multiple_systems()
