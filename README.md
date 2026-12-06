# Spendly: Flask Expense Tracker

Track expenses, set a monthly budget, and see where the money goes (charts, trends, CSV export).
Built to run on a 1 GB EC2 instance.

**Stack:** Flask (blueprints, app factory), SQLite, Flask-Login, Flask-WTF (CSRF), Flask-Limiter,
Gunicorn, Docker, GitHub Actions, pytest.

**Security:** CSRF protection, hashed passwords, login/register rate limiting, strict Content-Security-Policy
(no inline JS), secure cookie flags, per-user data isolation, input validation, CSV formula guard,
required SECRET_KEY, non-root container.

## Run locally
    python -m venv venv && source venv/bin/activate
    pip install -r requirements-dev.txt
    export SECRET_KEY=dev-only-key
    flask --app wsgi run --debug        # http://127.0.0.1:5000
    pytest -q                            # run the tests

## Deploy on EC2 (first time)
    # swap (1 GB RAM), Docker, git: see earlier setup commands
    git clone <your-repo-url> expense-tracker && cd expense-tracker
    echo "SECRET_KEY=$(python3 -c 'import secrets;print(secrets.token_hex(32))')" > .env
    docker compose up -d --build

## CI/CD
Every push runs the tests. A push to `main` that passes then SSHes into EC2, pulls, and rebuilds.
Add these repository secrets: `EC2_HOST` (public IP or domain), `EC2_USER` (`ec2-user` or `ubuntu`),
`EC2_SSH_KEY` (full contents of the .pem file). The server must be able to `git pull`
(public repo, or add a read-only deploy key).

## Notes
- After you add HTTPS (Nginx + Let's Encrypt), set `COOKIE_SECURE=1` and `TRUST_PROXY=1` in `.env`.
- Rate limits are kept in memory per Gunicorn worker. That is fine at this size.
- Back up the database: `docker compose cp web:/app/data/app.db ./backup.db`
- Not included yet: database migrations, password reset, 2FA, PostgreSQL.
