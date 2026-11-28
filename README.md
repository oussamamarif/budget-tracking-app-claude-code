# Department Budget Manager

Requires Python 3.8+. No packages to install.

    unzip budget-app.zip && cd budget-app
    python3 server.py          # Windows: py server.py

Open http://localhost:8000. The database file `budget.db` is created automatically.

## Files
- `server.py`  - web server and API
- `schema.sql` - database tables (SQLite)
- `static/index.html` - the web page

All amounts are in Algerian dinars (DZD). They are stored as whole centimes (1250 = DZD 12.50) to avoid rounding errors.

## API
- `GET /api/data`
- `PUT` / `DELETE /api/departments/<id>` (deleting also deletes its expenses)
- `PUT` / `DELETE /api/expenses/<id>`

Writes need the header `X-Budget-App: 1`.

## Backup
    python3 -c "import sqlite3; s=sqlite3.connect('budget.db'); d=sqlite3.connect('backup.db'); s.backup(d); d.close()"
To restore, stop the server and replace `budget.db` with the backup.

## Settings (environment variables)
`PORT` (8000), `HOST` (127.0.0.1), `BUDGET_DB` (database path), `APP_PASSWORD`.

By default only your own computer can connect. With `APP_PASSWORD` set, the browser asks
for a login (any username, that password).

## Security limits
There is one shared password, with no user accounts, roles, audit log or login rate limit.
The server speaks plain HTTP, so a password sent over a network is not encrypted.
For use by others, put it behind an HTTPS reverse proxy (Caddy, Nginx) or a VPN, keeping
HOST=127.0.0.1 behind the proxy and APP_PASSWORD set. Python's built-in server is meant
for small, trusted use, not for exposure to the public internet.
When two people edit the same record, the last save wins. Other users' changes appear within about 10 seconds.
