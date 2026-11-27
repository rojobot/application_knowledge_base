# Implementation guide inventory

Searched 2026-10-15. This records what was published, what was downloaded, and what is still behind a sign-in. The new PDFs are on disk under `data/collected/source/oracle_pdf/` and are companion-guide materials on the matching modules in `data/collected/discovery_sources.yaml`. Shared setup books (Functional Setup Manager, enterprise structures, financials getting started) are on CFG only.

## Pages searched

- [Applications Common 26D](https://docs.oracle.com/en/cloud/saas/applications-common/26d/index.html)
- Financials, Supply Chain, Procurement, Project Management and Public Sector: `https://docs.oracle.com/en/cloud/saas/<family>/26d/books.html`
- Human Resources 26D `books.html` redirects to the unversioned home. The book list is [Human Resources books](https://docs.oracle.com/en/cloud/saas/human-resources/books.html).
- Hexagon Attune EAM stays on the Help and integration topics already downloaded. There is no Implementing PDF. Reference Data publications were not available for download.

Configuring and Extending Applications is the shared extension book. It is not a product's Implementing guide.

## Downloaded 2026-10-15

Each file starts with a PDF header.

| File | Product |
|---|---|
| `faesc_26d_understanding-enterprise-structures.pdf` | Enterprise structures (shared; used by CFG) |
| `oafsm_26d_using-functional-setup-manager.pdf` | Functional Setup Manager (shared; used by CFG) |
| `facsf_26d_getting-started-with-your-financials-implementation.pdf` | Financials implementation start (shared; used by CFG) |
| `faiex_26d_implementing-expenses.pdf` | Expenses |
| `faiap_26d_implementing-financials-for-asia-pacific.pdf` | Financials for Asia/Pacific |
| `faigf_26d_implementing-financials-for-emea.pdf` | Financials for EMEA |
| `fajvi_26d_implementing-joint-venture-management.pdf` | Joint Venture Management |
| `faila_26d_implementing-lease-accounting.pdf` | Lease Accounting |
| `fairp_26d_implementing-receivables-credit-to-cash.pdf` | Receivables Credit to Cash |
| `faiah_26d_implementing-accounting-hub-reporting.pdf` | Accounting Hub Reporting |
| `faigl_26d_implementing-enterprise-structures-and-general-ledger.pdf` | Enterprise Structures and General Ledger |
| `faitx_26d_implementing-tax.pdf` | Tax |
| `faipp_26d_implementing-payables-invoice-to-pay.pdf` | Payables Invoice to Pay |
| `oapro_26d_implementing-procurement.pdf` | Procurement |
| `fasgs_26d_getting-started-with-service-logistics-implementation.pdf` | Service Logistics |
| `fammi_26d_getting-started-with-your-manufacturing-and-supply-chain-materials-management-implementation.pdf` | Manufacturing and Supply Chain Materials Management |
| `oaimi_26d_implementing-innovation-management.pdf` | Innovation Management |
| `faiom_26d_implementing-order-management.pdf` | Order Management (about 214 MB) |
| `faivc_26d_implementing-supply-chain-planning.pdf` | Supply Chain Planning |
| `faapp_unversioned_how-do-i-configure-approvals.pdf` | Procurement approvals |
| `fapfm_26d_getting-started-with-your-project-management-implementation.pdf` | Project Management |
| `fapcd_unversioned_implementing-payroll-for-canada.pdf` | Payroll for Canada |
| `faceb_unversioned_configuring-and-extending-benefits.pdf` | Benefits extension (the Implementing Benefits book was already on disk) |
| `faiau_unversioned_configuring-and-extending-hcm-using-autocomplete-rules.pdf` | HCM autocomplete rules (shared) |

Country payroll Implementing guides other than Canada were left on the Human Resources books page. OTBI, Groovy, licensing and analytics books on the Common page were not downloaded.

## Not published as a PDF

These direct URLs returned the family home page, not a PDF:

- Implementing Financials for the Americas
- Implementing Revenue Management
- Implementing Enhanced Talent Profiles

## Oracle AI Success Navigator

United States implementation guidance was located here on 2026-10-15. The page requires an Oracle sign-in, so the guide titles and steps were not copied:

https://navigator.oracle.com/navigator-ui/?ojr=process-flow%3Bid%3De163ad13-598f-4933-910d-3d051e594e55%3Btags%3DGlobal%252FUnited%2520States

The open item is process flow `e163ad13-598f-4933-910d-3d051e594e55`, filtered to Global / United States. The FAM configuration workbook cites this URL. `navigator.oracle.com` is not on the source allowlist.
