from pathlib import Path


# Find the project root relative to this configuration file.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Keep the service details in one place so the supervisor can manage them.
SERVICES = [
    {
        "key": "auth_service",
        "name": "Auth Service",
        "script": PROJECT_ROOT / "services" / "auth_service" / "app.py",
        "port": 5001,
        "health_url": "http://127.0.0.1:5001/health",
    },
    {
        "key": "api_gateway",
        "name": "API Gateway",
        "script": PROJECT_ROOT / "services" / "api_gateway" / "app.py",
        "port": 5002,
        "health_url": "http://127.0.0.1:5002/health",
    },
    {
        "key": "database_service",
        "name": "Database Service",
        "script": PROJECT_ROOT / "services" / "database_service" / "app.py",
        "port": 5003,
        "health_url": "http://127.0.0.1:5003/health",
    },
    {
        "key": "notification_service",
        "name": "Notification Service",
        "script": PROJECT_ROOT / "services" / "notification_service" / "app.py",
        "port": 5004,
        "health_url": "http://127.0.0.1:5004/health",
    },
]
