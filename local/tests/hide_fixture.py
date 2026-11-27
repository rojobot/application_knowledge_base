"""The sample pillars of the hide-an-application tests: application B (BeeCorp Bee) is hidden on the lite site and redacted
as "Other system". Shared by test_hide_application.py (REX) and test_hide_application_hub.py (Hub)."""

PILLARS = {"applications": [
    {"id": "A", "name": "Alpha Suite", "pillars": [{"id": "AP", "name": "Alpha pillar", "modules": ["AAA"]}]},
    {"id": "B", "name": "BeeCorp Bee", "hidden_in": ["lite"],
     "note": "Bee is run by BeeCorp.",
     "redact": {"terms": ["Bee", "BeeCorp"], "as": "Other system", "lanes": ["SYS_B"], "allow": ["Beehive"]},
     "pillars": [{"id": "BP", "name": "Bee pillar", "modules": ["BZZ"]}]},
    {"id": "X", "name": "Cross-application processes", "note": "Flows between Alpha and Bee.",
     "pillars": [{"id": "XP", "name": "Alpha to Bee", "modules": ["XAP-T"]}]},
]}
