
import json
import os
from pathlib import Path

from central_server.device_registry import register_device


# Store simulation tokens outside the project folder.
token_folder = (
    Path(os.environ["LOCALAPPDATA"])
    / "SmartHeal"
)

token_folder.mkdir(parents=True, exist_ok=True)

token_file = token_folder / "simulated_device_tokens.json"


simulated_devices = [
    {
        "device_id": "LAB-PC-001",
        "hostname": "LAB-PC-01"
    },
    {
        "device_id": "LAB-PC-002",
        "hostname": "LAB-PC-02"
    },
    {
        "device_id": "LAB-PC-003",
        "hostname": "LAB-PC-03"
    }
]


tokens = {}

for device in simulated_devices:
    device_id = device["device_id"]
    hostname = device["hostname"]

    token = register_device(device_id, hostname)

    tokens[device_id] = token

    print(f"Registered successfully: {hostname}")


with open(token_file, "w", encoding="utf-8") as file:
    json.dump(tokens, file, indent=4)


print("\nAll three simulated devices registered.")
print("Their credentials are stored outside the project folder.")
print("Credential file:", token_file)
