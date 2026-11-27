"""Sign-in and account provisioning per application through Microsoft Entra ID (ISC-01, docs/ITIL_Decisions.md; spec
docs/superpowers/specs/2026-11-08-entra-identity-design.md).

The register is the `identity:` section of app_connections.yaml, one entry per application: {app, protocol, provisioning,
note}. load_identity() reads it, validate_identity() checks it against applications.yaml, and identity_payload() is what a site
publishes as data/identity.json: each application's sign-in and provisioning, and the fact pill text ("Sign-in:
Microsoft Entra ID (SAML)") that the Capabilities panel and the process page show. A site that hides an application
(site_visibility.yaml hidden_in) drops its entry, and the leak guard checks what is left. The Map draws the same register as one
band across the top of the overview graphic (app_overview.py).
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from visibility import pillars_doc

HERE = Path(__file__).resolve().parent
CONNECTIONS = HERE / "app_connections.yaml"

PROVIDER = "ENTRA"                       # the application (applications.yaml) that is the identity provider
PROVIDER_LABEL = "Microsoft Entra ID"    # the short name used on the band and in the fact pill
BAND_TEXT = "Identity and sign-in: Microsoft Entra ID"
PURVIEW = "PURVIEW"                      # the PUR-GOV module inside FABRIC, an entry of its own as on the Map
NOT_LISTED = frozenset({"XAP", "REX", PROVIDER})   # cross-application processes, the product itself, the provider itself
FIELDS = ("app", "protocol", "provisioning", "note")
PROTOCOLS = {"native": "native", "saml": "SAML", "oidc": "OIDC", "open": "to confirm"}
PROVISIONING = {"scim": "SCIM", "native": "native", "none": "no", "open": "to confirm"}


class IdentityError(ValueError):
    pass


def load_yaml(path: Path) -> dict:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}


def load_identity(path: Path = CONNECTIONS) -> list:
    """The `identity:` entries of app_connections.yaml, in file order."""
    return list(load_yaml(path).get("identity") or [])


def validate_identity(entries: list, pillar_apps: list) -> list:
    """Problems with the register, as text lines ([] when it is sound)."""
    problems = []
    app_ids = [a["id"] for a in pillar_apps]
    if PROVIDER not in app_ids:
        problems.append(f"the identity provider {PROVIDER} is not an application in applications.yaml")
    seen = []
    for entry in entries:
        app = entry.get("app")
        if set(entry) != set(FIELDS):
            problems.append(f"identity entry {app}: fields must be {', '.join(FIELDS)}")
        if app in NOT_LISTED:
            problems.append(f"identity entry {app}: {app} has no entry of its own")
        elif app not in app_ids and app != PURVIEW:
            problems.append(f"identity entry {app}: not an application in applications.yaml")
        if app in seen:
            problems.append(f"identity entry {app}: listed twice")
        seen.append(app)
        if entry.get("protocol") not in PROTOCOLS:
            problems.append(f"identity entry {app}: protocol must be one of {', '.join(PROTOCOLS)}")
        if entry.get("provisioning") not in PROVISIONING:
            problems.append(f"identity entry {app}: provisioning must be one of {', '.join(PROVISIONING)}")
        if not str(entry.get("note") or "").strip():
            problems.append(f"identity entry {app}: no note")
    for app_id in app_ids:
        if app_id not in NOT_LISTED and app_id not in seen:
            problems.append(f"application {app_id} has no identity entry")
    return problems


def protocol_label(protocol: str) -> str:
    return PROTOCOLS.get(protocol, "to confirm")


def provisioning_label(provisioning: str) -> str:
    return PROVISIONING.get(provisioning, "to confirm")


def pill_text(entry: dict) -> str:
    """The fact pill: "Sign-in: Microsoft Entra ID (SAML)", or "Sign-in: to confirm" while the protocol is open."""
    if entry.get("protocol") not in PROTOCOLS or entry["protocol"] == "open":
        return "Sign-in: to confirm"
    return f"Sign-in: {PROVIDER_LABEL} ({protocol_label(entry['protocol'])})"


def identity_payload(pillar_apps: list, entries: list, visibility=None) -> dict:
    """data/identity.json for one site. Entries of applications the site hides are dropped, the rest is redacted, and any
    hidden term left is an error. Holds no build id, so a UI-only refresh writes the same bytes."""
    problems = validate_identity(entries, pillar_apps)
    if problems:
        raise IdentityError("; ".join(problems))
    names = {a["id"]: a.get("name") or a["id"] for a in pillar_apps}
    names[PURVIEW] = "Microsoft Purview"
    hidden = set(visibility.hidden_apps) if visibility is not None else set()
    apps = {}
    for entry in entries:
        if entry["app"] in hidden:
            continue
        apps[entry["app"]] = {"name": names.get(entry["app"], entry["app"]), "protocol": entry["protocol"],
                              "provisioning": entry["provisioning"], "sign_in": protocol_label(entry["protocol"]),
                              "provisioning_label": provisioning_label(entry["provisioning"]), "note": entry["note"],
                              "pill": pill_text(entry)}
    doc = {"provider": {"id": PROVIDER, "name": names[PROVIDER], "label": PROVIDER_LABEL}, "band": BAND_TEXT,
           "order": list(apps), "applications": apps}
    if visibility is not None and visibility.active:
        doc = visibility.redact_value(doc)
        hits = visibility.guard_hits(json.dumps(doc, ensure_ascii=False))
        if hits:
            raise IdentityError(f"data/identity.json still names a hidden application: {hits}")
    return doc


def site_identity(visibility=None, pillars_path: Path | None = None, connections_path: Path | None = None) -> dict:
    """identity_payload for one site, read from the pillars document (visibility.pillars_doc) and app_connections.yaml."""
    apps = pillars_doc(pillars_path).get("applications") or []
    return identity_payload(apps, load_identity(connections_path or CONNECTIONS), visibility)


def main() -> int:
    apps = pillars_doc().get("applications") or []
    problems = validate_identity(load_identity(), apps)
    for line in problems:
        print(line)
    print(f"identity register: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
