
import socket
from pathlib import Path

from central_server.device_registry import register_device


# Read the existing persistent device ID.
DEVICE_ID_FILE = (
    Path(__file__).resolve().parent.parent
    / "client_agent"
    / "device_id.txt"
)

if not DEVICE_ID_FILE.exists():
    raise FileNotFoundError("Client device ID file not found.")

device_id = DEVICE_ID_FILE.read_text(
    encoding="utf-8"
).strip()

hostname = socket.gethostname()

# Register the laptop and generate its API token.
token = register_device(device_id, hostname)

print("Device registered successfully!")
print("Hostname:", hostname)
print("Device ID:", device_id)
print("\nYour private API token:")
print(token)

print("\nIMPORTANT: Save this token securely.")
