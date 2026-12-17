from flask import Flask, jsonify

# Create the Flask application for the Database Service.
app = Flask(__name__)


@app.get("/health")
def health():
    # Report the service identity and configured listening port.
    return jsonify(
        {
            "service": "Database Service",
            "status": "healthy",
            "port": 5003,
        }
    ), 200


if __name__ == "__main__":
    # Allow this service to be started directly with Python.
    app.run(host="0.0.0.0", port=5003)
