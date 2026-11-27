# REX discovery server on IIS

This folder is a complete copy of the server, including Python and the packages it needs. Copy it to the web server (for example `D:\sites\rex`) and point an IIS site at it. Nothing is installed on the server.

## What this runs

The REX API (FastAPI) runs as a Python process that IIS starts and proxies to, using the **HttpPlatformHandler** module. IIS handles TLS, the site binding and the process lifetime. The API has sign-in with sessions; it does not serve the catalog viewer pages.

## Requirements on the server

- Windows Server with IIS, plus the **HttpPlatformHandler** module (installed separately from iis.net).
- A TLS certificate bound to the site. Session cookies are marked Secure, so sign-in does not work over plain HTTP.
- The application pool identity must be able to create files in this folder (the log, `.env`, and the SQLite database). A pool running as the account that owns the folder already can. Otherwise run `.\scripts\setup.ps1` once, in an elevated PowerShell.
- Optional: a PostgreSQL database. The default is a SQLite file in this folder.

Python is not installed on the server. `python\python.exe` in this folder is the runtime.

## Deploy

Use a short path such as `D:\sites\rex`: some catalog and questionnaire file names are long, and Windows rejects paths over 260 characters when copying.

1. Copy this folder to the server. On a later update, copy over the top and keep the existing `.env`, `logs` and `erp.db` (if you use SQLite).
2. In IIS Manager, add a website whose physical path is this folder, bound to your host name with the TLS certificate. Use an application pool with **No Managed Code**.
3. Browse to `https://<host>/healthz`. It returns `{"status":"ok"}` when the API is running. The first start writes `.env` (with a generated secret key) and applies database migrations. That can take a minute.
4. Create the first administrator: `.\scripts\create-user.ps1 <username> admin`.
5. Load the catalog: `.\scripts\sync-catalog.ps1`.

To use PostgreSQL, edit `.env` after the first start (or create it from `.env.example` before the first start) and set `ERP_DATABASE_URL`. The next start migrates that database.

## If something goes wrong

- **502 or 500.17/500.19 errors:** the HttpPlatformHandler module is missing, or the app pool identity cannot write `logs`. Run `.\scripts\setup.ps1` in an elevated PowerShell, then recycle the pool.
- **Process does not start:** read `logs\stdout*.log`. A missing or short `ERP_SECRET_KEY` stops the app in production.
- **Sign-in works but changes are rejected with "cross-site request rejected":** something in front of IIS changes the Host header. Pass the original Host through, or list the public address in `ERP_ALLOWED_ORIGINS` in `.env`.
- **"database is locked" or permission errors with SQLite:** the application pool identity needs write access to this folder. Run `.\scripts\setup.ps1`, or use PostgreSQL for more than a handful of users.

## What is in the folder

| Item | Purpose |
|---|---|
| `web.config` | IIS handler and process settings, hidden folders |
| `python\` | Python runtime and installed packages. Not a system install. |
| `.env` | Secret key and database address (created on first start, never copied back) |
| `server\`, `migrations\`, `alembic.ini` | The API and its database migrations |
| `local\generator\`, `local\viewer\` | Modules the API loads when syncing the catalog |
| `data\collected\` | Catalogs, questionnaires and roles that sync-catalog loads |
| `scripts\` | `setup.ps1` (folder permissions), `create-user.ps1`, `sync-catalog.ps1` |
| `logs\` | Process output |

## Security notes

- Keep `.env` out of backups that are shared, and restrict it to administrators and the application pool identity.
- `web.config` hides `.env`, `data`, `local`, `logs`, `migrations`, `scripts`, `server` and `python` from direct requests.
- The API turns off its interactive documentation pages when `ERP_ENV=prod`, which `web.config` sets.
- Use `https` only. Do not publish the site without TLS.
