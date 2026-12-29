import hmac
import os

from flask import Flask, request, jsonify

app = Flask(__name__)

AES_KEY = os.environ["AUTH_AES_KEY"]
VALID_TOKENS = [t.strip() for t in os.environ["AUTH_TOKENS"].split(",") if t.strip()]
if not AES_KEY or not VALID_TOKENS:
    raise RuntimeError("AUTH_AES_KEY and AUTH_TOKENS must both be set")


def is_valid_token(supplied):
    """Compare against every token in constant time."""
    supplied = supplied.encode("utf-8")
    matches = [hmac.compare_digest(supplied, t.encode("utf-8")) for t in VALID_TOKENS]
    return any(matches)


@app.route('/auth', methods=['POST'])
def auth():
    data = request.get_json(silent=True)

    token = data.get('token') if isinstance(data, dict) else None
    if not isinstance(token, str):
        return jsonify({"error": "Malformed request. Token missing."}), 400

    if is_valid_token(token):
        print("[+] Authorized access")
        return jsonify({"key": AES_KEY}), 200
    print("[-] Blocked unauthorized attempt")
    return jsonify({"error": "Forbidden"}), 403


@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "online"}), 200


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000)
