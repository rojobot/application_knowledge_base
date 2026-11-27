This is the REX admin tool hosting guide: it covers running the laptop app (`local/viewer/server.py`) on a server. The read-only static site is in `docs/Hosting_Guide.md`.

# Hosting the REX admin tool

For the administrator who runs the viewer on a server. The viewer stays a Python program. It has no TLS and no sign-in of its own: a reverse proxy in front of it provides both.

## Shape

```
browser --HTTPS--> reverse proxy (signs the user in) --HTTP + user header--> viewer (127.0.0.1:8765)
```

Run **one** viewer process. Scope flags, answers and the logs are files guarded by in-process locks, so two copies would overwrite each other.

## Requirements

- Python 3.11 or later, with `pip install pyyaml openpyxl` (see the repository's requirements for the full list).
- The repository checkout, including `data/collected` and `dist/web/output/by_application`. The viewer reads them from the repository root.
- A reverse proxy that authenticates users (IIS with Windows or Entra ID sign-in, nginx or Apache with oauth2-proxy, or similar).

## Settings (environment variables)

| Variable | Default | Meaning |
|---|---|---|
| `ERP_VIEWER_AUTH` | `local` | Set `proxy` for hosted mode. `local` is the single-user mode with the `--admin` flag. |
| `ERP_VIEWER_ADMINS` | empty | Comma-separated user names that may change scope, flags and read the change log. |
| `ERP_VIEWER_USER_HEADER` | `X-Forwarded-User` | Header the proxy sets to the signed-in user name. |
| `ERP_VIEWER_TRUSTED_PROXIES` | `127.0.0.1,::1` | Addresses allowed to supply that header. A request from anywhere else is treated as anonymous. |
| `ERP_VIEWER_HOST` / `ERP_VIEWER_PORT` | `127.0.0.1` / `8765` | Where the viewer listens. Keep it on loopback unless the proxy is on another machine; then list that machine in the trusted proxies and firewall the port to it. |
| `ERP_VIEWER_READ_ONLY` | `1` in proxy mode | Release 1 is read only: nobody can change scope flags, save answers, upload or regenerate. Set `0` to allow administrators to edit. |
| `ERP_VIEWER_ALLOW_REGENERATE` | off in proxy mode | `1` enables Regenerate and Upload, which run the local generators. Leave off on a hosted copy. |

In hosted mode the signed-in user is recorded as the approver in `local/viewer/scope_changes.jsonl`, instead of the typed name.

## Proxy rules that matter

1. **Remove any `X-Forwarded-User` the client sends**, then set it from the authenticated identity. If the proxy forwards a client-supplied value, anyone can claim to be an administrator.
2. Require sign-in for every path, including `/api/`.
3. Terminate TLS at the proxy. Do not publish port 8765.

nginx with oauth2-proxy (sketch):

```
location / {
    auth_request /oauth2/auth;
    auth_request_set $user $upstream_http_x_auth_request_user;
    proxy_set_header X-Forwarded-User $user;
    proxy_pass http://127.0.0.1:8765;
}
```

## Running it

```
set ERP_VIEWER_AUTH=proxy
set ERP_VIEWER_ADMINS=alice,bob
python local/viewer/server.py
```

Start-up reads every catalog and takes about a minute; the port is open but requests wait until loading finishes. Run it as a service (NSSM or Task Scheduler on Windows, systemd on Linux) with automatic restart. `python local/viewer/server.py --check` loads the catalogs and reports errors without serving.

## What users and administrators can do

Release 1 (read only):

- Everyone signed in: browse and read. The scope checkboxes and answer forms are disabled or hidden, and the server rejects the requests anyway.
- Listed administrators: also see processes marked admin only, read the scope change log, and use Reload after new content is published.
- Nobody: change scope, save answers, upload or regenerate.

With `ERP_VIEWER_READ_ONLY=0`, listed administrators can change scope and flags, and any signed-in user can save answers.

## Publishing new content

Run the discovery pipeline and generators on a work machine, then copy the updated `data/collected` and `dist/web/output` folders to the server and press **Reload** (or restart). If editing is ever turned on, do not overwrite these server-side files, which then hold work done on the server. In read-only mode, publish them from the work machine like everything else (scope flags and answers are published content):

- `local/viewer/process_flags.yaml` (scope flags)
- `local/viewer/scope_changes.jsonl` (change log)
- `data/collected/answers/` (answer workbooks and `answer_history.jsonl`)

## Backups

In read-only mode the server changes nothing, so the published folders are the only thing to keep. With editing on, back up the three items above daily.

## Not yet done

- The viewer does not rate-limit requests; leave that to the proxy.
- When editing is turned on, answers have no per-user ownership; any signed-in user can save one.
- There is no health-check URL; use `/` for a liveness check.
