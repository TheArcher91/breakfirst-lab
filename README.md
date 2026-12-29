# Token-Gated App Distribution API

A lightweight, hardened Flask/Gunicorn authentication service and CI/CD pipeline built to gate access to an encrypted desktop app over HTTPS. Clients authenticate with a server-validated bearer token to retrieve a symmetric decryption key on demand, decrypt the local app package to a temporary file, and enforce a session time limit.

## Architecture Overview

1. **Encrypted Packaging (Offline):** The app package is encrypted with Fernet authenticated symmetric encryption (`cryptography.fernet`) into an `.enc` artifact. The decryption key is never bundled with the distributed client.
2. **TLS Termination & Reverse Proxy (Nginx + Certbot):** Public traffic hits Nginx over HTTPS (port 443). Nginx proxies `/auth` and `/auth-health` to Gunicorn bound strictly to `127.0.0.1:5000`, keeping the application server off the public interface and allowing clients on restrictive networks to communicate over standard port 443.
3. **Authentication API (Flask + Gunicorn):**
   - `POST /auth` validates the JSON request body and checks the supplied token against server-side tokens using constant-time comparison (`hmac.compare_digest`) across all active tokens to prevent timing side-channel leaks.
   - `GET /health` exposes a lightweight status check for deployment verification.
   - Returns `200 OK` with the Fernet key on valid tokens, `400` on malformed requests, and `403 Forbidden` otherwise.
4. **Client Launcher (Distributed Separately):** A PyInstaller-packaged Windows executable (`--onefile --uac-admin`) authenticates over HTTPS, decrypts the `.enc` package to a temporary file, launches the target application, wipes the decrypted file from disk immediately after handoff, and monitors the target process until user exit or a 4-hour hard session timeout.

## Security & Hardening Highlights

- **Zero Secrets in Source Control:** Both `AUTH_AES_KEY` and `AUTH_TOKENS` live exclusively in a `0600`-permissioned environment file on the host outside the deployment directory. The API fails fast at startup if either variable is missing or empty.
- **Log Hygiene & Auditability:** Application logs record only authorization outcomes—never raw tokens or keys. Nginx passes each client's address in `X-Forwarded-For`; Gunicorn writes it to the access log (`--access-logformat`) and appends to `server.log`, so client IPs and status codes persist across deployments.
- **Network Isolation:** Public access to port `5000` is closed at the cloud firewall level; all authentication traffic is encrypted in transit via Certbot-managed TLS.

## Automated CI/CD Pipeline

Every push to `main` triggers a GitHub Actions workflow (`.github/workflows/deploy.yml`) targeting a GCP `e2-micro` Ubuntu VM:

1. Transfers repository files over SSH via `appleboy/scp-action`.
2. Verifies the server-side `.env` file exists and is non-empty before stopping the running service, so a missing secrets file cannot take the API down.
3. Installs Python dependencies and terminates only the process holding port `5000` (`fuser -k 5000/tcp`) so co-hosted services on other ports remain unaffected.
4. Starts Gunicorn detached (`nohup ... < /dev/null >> server.log 2>&1 &`) via `python3 -m gunicorn` to avoid non-interactive SSH `PATH` issues.
5. Validates Nginx configuration (`nginx -t`) before reloading.

## Tech Stack

- **Backend:** Python, Flask, Gunicorn, `hmac`
- **Cryptography:** Python `cryptography` (Fernet)
- **Infrastructure:** Google Cloud Platform (`e2-micro`, Ubuntu), Nginx, Certbot (Let's Encrypt)
- **CI/CD & Packaging:** GitHub Actions (SSH/SCP), PyInstaller
