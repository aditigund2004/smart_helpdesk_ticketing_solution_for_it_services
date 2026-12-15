# Environment configuration

The Flask backend reads `.env` followed by `.env.<APP_ENV>` from the repository
root. Process-level environment variables take precedence over both files.
`APP_ENV` supports `development`, `testing`, and `production`; set it in the
process environment when selecting a mode-specific file. Copy the matching
`.env.*.example` file to `.env.<APP_ENV>` and replace every placeholder. Never
commit the resulting dotenv files.

Flask requires a random `SECRET_KEY` of at least 32 characters and MySQL
connection settings at startup. Provide either `DATABASE_URL` or
`MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, and `MYSQL_DB`.
Email is optional, but when enabled, `MAIL_SERVER`, `MAIL_USERNAME`, and
`MAIL_PASSWORD` must all be configured. Groq and Gemini keys are optional
server-side integrations. Production additionally requires a dedicated
non-root MySQL account with a password, Flask debug mode off, and secure
session cookies.

Generate a signing key locally with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The React app uses Vite. Copy `frontend/.env.example` to a mode-specific Vite
dotenv file such as `frontend/.env.development` or
`frontend/.env.production`. Its `VITE_API_BASE_URL` value is public and is
included in the browser build; keep it empty to preserve same-origin Flask
routes. `DEV_API_PROXY_TARGET` configures only Vite's development proxy and is
not included in the browser bundle. Never use a `VITE_*` variable for
credentials, tokens, or private API keys.

`init_db.py` requires `BOOTSTRAP_ADMIN_EMAIL` and
`BOOTSTRAP_ADMIN_PASSWORD` for initial administrator creation.
`app/utils/reset_admin_password.py` (`python -m app.utils.reset_admin_password`) requires `RESET_ADMIN_EMAIL` and
`RESET_ADMIN_PASSWORD`. Supply these only to the one-off command and unset them
afterward.

Credentials previously committed to Git remain in repository history even
after source removal and ignore rules are added. Rotate exposed SMTP app
passwords and administrator credentials, and revoke/replace any exposed API
keys. History rewriting alone is not a substitute for rotation.
