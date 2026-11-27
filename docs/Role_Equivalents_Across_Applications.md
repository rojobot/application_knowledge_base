# Roles across applications: possible equivalents

Generated 2026-10-29 from the user-task step names of each role's L4 flows (roles with at least 15 steps). Score is TF-IDF cosine similarity, 0 to 1. A score shows shared wording, not proof the jobs are the same; each row needs a business decision.

## Attune EAM roles against Oracle roles

| EAM role | Closest Oracle role | Score | Shared wording | Suggested reading | Business decision (Same / Related / Separate) |
|---|---|---|---|---|---|
| Attune EAM User (EAM_USER) | SCM Operations User (SCM_OPS) | 0.16 | warranty, parts, purchasing, labor | Weak match; probably an EAM-only role |  |
| Buyer (EAM_BUYER) | Buyer (BUYER) | 0.20 | rfq, purchasing, blanket, buyer | Same job as Oracle Buyer |  |
| Purchasing Approver (EAM_APPROVER) | SCM Operations User (SCM_OPS) | 0.13 | inspection, reservation, labor, requisitions | No clear Oracle match; confirm who approves requisitions |  |
| Storeroom User (EAM_STOREKEEPER) | SCM Operations User (SCM_OPS) | 0.19 | parts, counting, materials, repaired | Likely Inventory Management User |  |
| Asset / Equipment Manager (EAM_ASSET_MGR) | Financial Application Administrator (FIN_APP_ADMIN) | 0.13 | budget, investment, asset, inspection | Weak match; probably an EAM-only role |  |
| Maintenance Planner / Supervisor (EAM_PLANNER) | SCM Operations User (SCM_OPS) | 0.14 | meter, warranty, labor, parts | Weak match; probably an EAM-only role |  |
| Technician / Mechanic (EAM_TECHNICIAN) | SCM Operations User (SCM_OPS) | 0.14 | reading, meter, readings, parts | Weak match; probably an EAM-only role |  |
| System Administrator (EAM_SYS_ADMIN) | Application Implementation Consultant (APP_IMPL) | 0.06 | permit, depot, authorized, department | No Oracle match; EAM-only administration |  |
| Project Manager (EAM_PROJECT_MGR) | Financial Application Administrator (FIN_APP_ADMIN) | 0.09 | budget, budgets, estimate, projects | Weak match; probably an EAM-only role |  |

Fill in the last column with the EAM owners. "Same" means the Oracle role definition can be reused; "Related" means keep both and share a parent; "Separate" means an EAM-only role.

## Dynamics 365 task areas against Oracle roles

D365_USER is one lane for every D365 step, so each D365 module's tasks are compared as if they were a role.

| D365 module | Closest Oracle roles | Shared wording |
|---|---|---|
| D365-CID (765 steps) | Human Resource Specialist 0.17; IT Application Administrator 0.17 | enrichment, campaign, privacy, connections |
| D365-CIJ (452 steps) | IT Application Administrator 0.23; Procurement Application Administrator 0.23 | theme, license, domain, connector |
| D365-COM (430 steps) | Application Implementation Consultant 0.20; Human Resources Application Administrator 0.20 | container, experience, seller, deployment |
| D365-CVO (204 steps) | Human Resource Specialist 0.15; IT Application Administrator 0.14 | survey, languages, embed, question |
| D365-FLD (509 steps) | Employee 0.21; Application Implementation Consultant 0.20 | technician, board, opportunity, chat |
| D365-SAL (781 steps) | Employee 0.22; Human Resource Specialist 0.22 | tap, opportunity, quote, app |
| D365-SVC (1548 steps) | Employee 0.25; Human Resource Specialist 0.25 | idea, chat, relevance, incoming |
