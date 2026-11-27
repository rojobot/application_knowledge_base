# Dynamics 365: Scope and level 4 drafts

Prepared 2026-10-17. The catalogs started as title skeletons. Where a Learn article has a numbered procedure of at least two steps, those steps were drafted the same day as level 4 flows (`status: l4-draft`, unreviewed). Rows without a numbered procedure stay references. There is no questionnaire.

**Boundary used for this skeleton.** The application already registered in `local/viewer/pillars.yaml` is Microsoft Dynamics 365 (CRM and Commerce). The skeleton covers the customer apps Microsoft publishes under that boundary. Dynamics 365 Finance, Supply Chain Management, Human Resources, Project Operations and Business Central are not cataloged. They overlap Oracle, and they are not what the application record names.

**What is not known.** Which of these apps the company has licensed, whether any are live, who owns them, and which release is in the tenant. Nothing in the repository records a Dynamics 365 subscription. The outlines are the public Microsoft Learn tables of contents retrieved on 2026-10-17, copied under `data/collected/source/d365_web/`.

## 1. Catalogs

Pillar `CRM` is customer relationship management. Pillar `COM` is Commerce. Counts are level 2 areas, level 3 titles, drafted flows, and level 4 steps. The signed-in user is role `D365_USER` because the articles do not name a job role. Article markdown is cached under `data/collected/source/d365_web/articles/`.

| Catalog | Product | Areas | L3 | Flows | Steps | Still reference | Learn outline |
|---|---|---|---|---|---|---|---|
| D365-SAL | Sales | 42 | 257 | 139 | 1,059 | 118 | [Sales toc](https://learn.microsoft.com/en-us/dynamics365/sales/toc.json) |
| D365-SVC | Customer Service | 67 | 499 | 251 | 2,050 | 248 | Use, Administer and Implement outlines in the customer-engagement docs repo. Learn has no single `customer-service/toc.json`. |
| D365-FLD | Field Service | 36 | 169 | 90 | 689 | 79 | [Field Service toc](https://learn.microsoft.com/en-us/dynamics365/field-service/toc.json) |
| D365-CIJ | Customer Insights - Journeys | 34 | 159 | 79 | 610 | 80 | [Journeys toc](https://learn.microsoft.com/en-us/dynamics365/customer-insights/journeys/toc.json) |
| D365-CID | Customer Insights - Data | 16 | 132 | 107 | 979 | 25 | [Data toc](https://learn.microsoft.com/en-us/dynamics365/customer-insights/data/toc.json) |
| D365-CVO | Customer Voice | 5 | 45 | 33 | 270 | 12 | [Customer Voice toc](https://learn.microsoft.com/en-us/dynamics365/customer-voice/toc.json) |
| D365-COM | Commerce | 20 | 159 | 49 | 528 | 110 | [Commerce toc](https://learn.microsoft.com/en-us/dynamics365/commerce/toc.json) |

748 flows, 6,185 steps. Each drafted step cites the public Learn article. A flow is linear: the opening sentence is the start event, the numbered steps are user tasks, and the end event is that the article states no outcome past the last numbered step. Sub-bullets stay in the step note. No gateway was added.

Sales areas that come from the administration guide are labelled that way, and the seller-guide areas are labelled separately, so configure and use are not mixed. Customer Service areas are labelled use, administer or implement for the same reason.

Left out of the outlines on purpose: developer guides, table references, trials, what's-new, troubleshooting, responsible-AI notes, and FAQ-only titles. Those are not business processes. Dynamics 365 Contact Center's public Learn contents file is a one-page stub, so it has no catalog of its own. Voice, chat and channel topics that the Customer Service outlines already contain stay in `D365-SVC`.

## 2. Oracle boundary

Oracle remains the financial system of record until someone decides otherwise. In `D365-COM`, the financials area and the Finance and Operations platform sections (electronic reporting, Globalization Studio, the Finance and Operations mobile app, organization administration) are `relevance: review` with that note. Sales quotes, orders and invoices are cataloged because Sales publishes them. They are not a second receivables system. How a Dynamics 365 customer, order or payment would reach Oracle is not designed.

No Oracle catalog was reclassified.

## 3. What this does not authorise

It does not authorise installing or configuring Dynamics 365. It does not add a questionnaire, and it does not change any Oracle process. The drafts follow the public Learn articles of 2026-10-17. Which apps are licensed, and which release the tenant runs, are still unconfirmed, so these flows are not a tenant configuration.
