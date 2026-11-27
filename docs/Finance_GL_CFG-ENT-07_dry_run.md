# Dry run: agent-led collection for CFG-ENT-07

**Process:** CFG-ENT-07 Configure Ledgers (primary role FIN_APP_ADMIN).  
**Date:** 2026-10-15.  
**Result:** Stopped before any fact was confirmed and before any answer was written.

This is the first process for the Finance / General Ledger confirmation pack. The pack is `data/collected/answers/Facts_Confirmation_Finance_GL.md` (11 facts owned by GL or Finance; 10 still Draft; `grants_management_use` was already Confirmed on 2026-10-05). Current-state values describe the interim NetSuite design. They are not Oracle design decisions.

The agent would ask the five questions already linked to this process, show the Draft values those questions confirm, and wait. Nothing below was accepted.

| Question | What it asks | Draft facts it would show |
|---|---|---|
| GLG-LED-Q1 | Primary ledger configuration (currency, calendar, chart of accounts, accounting method) | `legal_entities`, `currencies`, `accounting_calendar`, `coa_structure` |
| SHARED-ORG-Q1 | Enterprise structure (legal entities, business units, ledgers, ledger sets) | `legal_entities`, `business_units` |
| SHARED-FX-Q2 | Whether business units or suppliers use different functional currencies, and any reporting-currency needs | `currencies` |
| SHARED-ORG-Q4 | Whether a second ledger or reporting view is needed (PSAS full accrual alongside budget-basis or FIR) | None. No Draft fact covers this. |
| GLG-INT-Q1 | How AP, AR, payroll, projects, assets, inventory, and grants reach the general ledger today, and how often they post | None. No Draft fact covers this. |

Draft values the agent would read, all status Draft, owner GL:

- **legal_entities:** CLIENT_NAME (Dec 31 year end, CAD). Source: NetSuite Detailed Design v3.0 p.5.
- **business_units:** CLIENT_BU, CLIENT_HOUSING_BU, RMRCH, CTRUS, RTRUS. These are a NetSuite reporting dimension, not an Oracle business unit. RMRCH has a March 31 year end. Source: NetSuite Detailed Design v3.0 p.5-6; COA Link file.
- **coa_structure:** Account (5 digits); DeptID (6 digits) or ProjectID (10 digits), mandatory; Business Unit; Product Code (optional). Source: NetSuite Detailed Design v3.0 p.6-7.
- **accounting_calendar:** 13 periods; period 13 is a one-day December 31 period; the RMRCH March 31 year end is handled by reporting adjustments. Source: NetSuite Detailed Design v3.0 p.5, p.8.
- **currencies:** CAD, USD. Source: NetSuite Detailed Design v3.0 p.8.

SHARED-ORG-Q4 and GLG-INT-Q1 have no fact to confirm. An answer there would be new, not a confirmation of a Draft value.

To record a real outcome later, the owner corrects `value` in `data/collected/facts/shared_facts.yaml` if needed, sets `status: Confirmed`, and fills `confirmed_by` and `confirmed_date`. Then `run_discovery.py` is run. That step was not taken.
