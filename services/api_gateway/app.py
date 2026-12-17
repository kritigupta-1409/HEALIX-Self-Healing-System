from flask import Flask, jsonify

# Create the Flask application for the API Gateway.
app = Flask(__name__)


@app.get("/health")
def health():
    # Report the service identity and configured listening port.
    return jsonify(
        {
            "service": "API Gateway",
            "status": "healthy",
            "port": 5002,
        }
    ), 200


if __name__ == "__main__":
    # Allow this service to be started directly with Python.
    app.run(host="0.0.0.0", port=5002)
