# Fabric MDM: sample canonical tables

Date: 2026-11-08. Proposal, not built. Placement decided by the owner: the MDM lives in Microsoft Fabric. It extends the Fabric MDM hub in [Fabric_Scope_Proposal.md](./Fabric_Scope_Proposal.md) and catalog `XAP-RPT` (Silver shared dimensions SLV-02, cross-references SLV-03, Location SLV-06, publication MDS-01 to MDS-06).

The six shared domains each get one canonical golden table and one cross-reference table in the Silver lakehouse, plus five shared control tables. Six procurement domains (supplier, supplier site, item, purchasing category, payment terms, contract; owner, 2026-11-08) follow the same pattern. The column lists are samples drawn from what the catalogs record about each application. Every source attribute name marked *to confirm* must be checked against the source system before build.

## Placement in Fabric

| Item | Value |
|---|---|
| Workspace | The Fabric analytics workspace (FAB-ANA); capacity and tenant TBD (Fabric proposal, open question 1) |
| Lakehouse | `lh_silver` (the Silver layer of the medallion design) |
| Schema | `mdm` (lakehouse schemas enabled) |
| Format | Delta tables, written only by the Silver MDM notebooks or pipelines (owner `DATA_ENG`) |
| History | Type 2: a changed golden record closes its row (`valid_to`, `is_current = false`) and inserts a new one |
| Readers | Gold models read the current rows through views `mdm.v_<domain>_current`; the MDS publication flows read certified rows only |
| Governance | Registered and scanned in Microsoft Purview (GOV-01); personal data columns labelled (GOV-02); quality scorecards per domain (GOV-05) |
| Outbound | OIC to Oracle subscribers, AIS to every other subscriber (owner, 2026-11-07) |
| Application warehouses | Each application will have its own data warehouse in Fabric (for example the EAM Data Warehouse), with the appropriate MDM values shared (owner, 2026-11-12). The interim Octave EAM and NetSuite journals (`XAP-NSI-GLJ-01`) need GL control values (business unit, GL account, department and the other segments) integrated or mapped there. How the warehouses take the shared values from `mdm` is open (MDM model open question 14) |
| Stewards and subscribers | Maintained in Microsoft Purview (owner assumption, 2026-11-08): the data steward of each domain and the applications subscribed to it are recorded in the Purview Unified Catalog. Fabric keeps a read-only copy in `mdm.subscription` and the `data_steward` column, refreshed from Purview, and never edits them |

## Shared pattern

Every golden table carries these columns in addition to its domain attributes:

| Column | Type | Meaning |
|---|---|---|
| `<domain>_key` | BIGINT | Surrogate key, never reused |
| `<domain>_id` | STRING | Canonical business key (rules per domain below) |
| `authoring_system` | STRING | The system that authors this domain (OFC, EAM, D365, FABRIC) |
| `status` | STRING | Canonical status: ACTIVE, INACTIVE, PENDING_REVIEW |
| `is_certified` | BOOLEAN | Steward-approved and eligible for publication |
| `data_steward` | STRING | Data steward of the domain, copied from Purview (who it is per domain is still to name) |
| `valid_from`, `valid_to` | TIMESTAMP | Type 2 validity; `valid_to` null on the current row |
| `is_current` | BOOLEAN | True on the current row |
| `record_hash` | STRING | Hash of the domain attributes, used to detect change |
| `created_at`, `updated_at` | TIMESTAMP | Load audit (UTC) |
| `source_batch_id` | STRING | Pipeline run that wrote the row (lineage) |

Every cross-reference table `mdm.<domain>_xref` has: `<domain>_key`, `source_system`, `source_key`, `source_key_type`, `match_method` (EXACT, RULE, STEWARD), `match_confidence` (DECIMAL 5,2), `is_active`, `valid_from`, `valid_to`.

## Domain tables

### 1. GL account: `mdm.gl_account`

Authoring system: Oracle (MDS-01). Business key: natural account segment value. Evidence: chart of accounts structures and value sets (CFG-ENT-02), account hierarchies and combinations (CFG-ENT-05), cross-validation rules (CFG-ENT-04).

| Column | Type | Source (Oracle, *to confirm*) |
|---|---|---|
| `gl_account_id` | STRING | Natural account segment value |
| `account_name` | STRING | Value set description |
| `account_type` | STRING | Asset, Liability, Equity, Revenue, Expense |
| `parent_account_id` | STRING | Account hierarchy parent (CFG-ENT-05) |
| `hierarchy_name` | STRING | Tree used for reporting |
| `chart_of_accounts` | STRING | Chart of accounts structure name |
| `is_posting_allowed` | BOOLEAN | Allow posting flag |
| `is_budgeting_allowed` | BOOLEAN | Allow budgeting flag |
| `effective_start`, `effective_end` | DATE | Value set dates |

Cross-references: the account each subledger maps its transactions to: Dynamics 365 Commerce, Octave EAM and POSSE (the open chart-of-accounts mapping question in [D365_EAM_Subledger_Close.md](./D365_EAM_Subledger_Close.md), item 3).

### 2. Cost centre: `mdm.cost_centre`

Authoring system: Oracle (MDS-02). Business key: cost centre segment value. Evidence: departments associated with cost centres and the chart of accounts (GHR-ORG-04), departments (GHR-ORG-03).

| Column | Type | Source (Oracle, *to confirm*) |
|---|---|---|
| `cost_centre_id` | STRING | Cost centre segment value |
| `cost_centre_name` | STRING | Value set description |
| `parent_cost_centre_id` | STRING | Cost centre hierarchy parent |
| `department_code` | STRING | HCM department linked to the cost centre (GHR-ORG-04) |
| `department_name` | STRING | HCM department name |
| `business_unit` | STRING | Business unit |
| `manager_employee_key` | BIGINT | FK to `mdm.employee` (department manager) |
| `location_key` | BIGINT | FK to `mdm.location` |
| `effective_start`, `effective_end` | DATE | Value set dates |

Cross-references: cost centre codes used in UKG labour levels, Octave EAM departments and Dynamics 365 business units (*to confirm*).

Consumers: Octave EAM, for the departments and cost centres on work orders, through a direct OIC feed from Oracle HCM (XAP-EAM-WRK-01), like UKG's, until the MDS-02 publication is decided (MDM model open question 13).

### 3. Employee: `mdm.employee`

Authoring system: Oracle HCM (MDS-03). Business key: person number. Evidence: hire, rehire and person matching (GHR-LCY-03, 05, 07), assignments (GHR-EMP-04, 06). UKG keeps its direct Oracle feed (XAP-UKG-WRK-01) and is not an MDS-03 subscriber. Personal data: labelled in Purview (GOV-02).

| Column | Type | Source (Oracle, *to confirm*) |
|---|---|---|
| `employee_id` | STRING | Person number |
| `assignment_number` | STRING | Primary assignment number |
| `first_name`, `last_name`, `preferred_name` | STRING | Person name (personal data) |
| `work_email` | STRING | Work email |
| `worker_type` | STRING | Employee, Contingent worker |
| `assignment_status` | STRING | Active, Suspended, Inactive |
| `hire_date`, `termination_date` | DATE | Work relationship dates |
| `job_code`, `position_code` | STRING | Assignment job and position |
| `cost_centre_key` | BIGINT | FK to `mdm.cost_centre` |
| `work_location_key` | BIGINT | FK to `mdm.location` |
| `manager_employee_key` | BIGINT | FK to `mdm.employee` (line manager) |
| `fte` | DECIMAL(5,2) | Full-time equivalent |

Cross-references: UKG person number (UKG-WFM-TKP-01 employee summary), Octave EAM employee or labour record, Dynamics 365 system user, POSSE staff user (*to confirm*), and the Microsoft Entra ID object ID (`source_system` ENTRA, `source_key_type` object_id) of the Entra user created from the worker (XAP-IAM-JML-01, ISC-01).

Consumers: Octave EAM, for labour, assigned-to and requested-by on work orders, through a direct OIC feed from Oracle HCM (XAP-EAM-WRK-01), like UKG's, until the MDS-03 publication is decided (MDM model open question 13).

### 4. Asset: `mdm.asset`

Authoring system: Octave EAM (MDS-04). Business key: equipment code. Evidence: defining equipment (ATN-EAM-AST-03, 04), equipment hierarchies (ATN-EAM-AST-08), asset depreciation tracking (ATN-EAM-AST-41).

| Column | Type | Source (Octave EAM, *to confirm*) |
|---|---|---|
| `asset_id` | STRING | Equipment code |
| `asset_description` | STRING | Equipment description |
| `equipment_type` | STRING | Asset, Position, System, Location |
| `asset_class`, `asset_category` | STRING | Equipment class and category |
| `parent_asset_key` | BIGINT | FK to `mdm.asset` (equipment hierarchy, AST-08) |
| `location_key` | BIGINT | FK to `mdm.location` |
| `cost_centre_key` | BIGINT | FK to `mdm.cost_centre` (owning department) |
| `asset_status` | STRING | Installed, In service, Retired |
| `criticality` | STRING | Criticality rating |
| `manufacturer`, `model`, `serial_number` | STRING | Make, model, serial |
| `commission_date` | DATE | In-service date |
| `fixed_asset_number` | STRING | Oracle Assets tag or asset number, when capitalised |

Cross-references: Oracle Fixed Assets asset number (AST), Dynamics 365 customer asset (Field Service), POSSE property-related assets (*to confirm*).

### 5. Customer: `mdm.customer`

Authoring system: Dynamics 365 (MDS-05). Business key: Dynamics 365 account number. Evidence: accounts and contacts (D365-SAL-AC2-01, D365-SAL-D32-08), Oracle customers created for billing (C2C-BIL-09). Personal data for person customers: labelled in Purview (GOV-02).

| Column | Type | Source (Dynamics 365, *to confirm*) |
|---|---|---|
| `customer_id` | STRING | Account number |
| `customer_name` | STRING | Account name |
| `party_type` | STRING | Organization, Person |
| `primary_contact_name` | STRING | Primary contact (personal data) |
| `email`, `phone` | STRING | Primary email and phone (personal data) |
| `billing_location_key` | BIGINT | FK to `mdm.location` (bill-to address) |
| `service_location_key` | BIGINT | FK to `mdm.location` |
| `tax_registration` | STRING | Tax registration number |
| `customer_since` | DATE | Account created on |
| `customer_status` | STRING | Active, Inactive |

Cross-references: Oracle party number and customer account number (C2C), Octave EAM customer on service requests (XAP-SVC). A POSSE applicant is a Dynamics 365 customer (owner, 2026-11-08), so every POSSE applicant id is a cross-reference to one `mdm.customer` row, not a separate party.

### 6. Location: `mdm.location`

Authoring system: Fabric, the one domain whose golden record is created in Fabric (SLV-06, MDS-06). Business key: generated canonical location id. Addresses are owned by Esri ArcGIS Address Manager, the final input for addresses and coordinates (owner, 2026-11-10); the address columns name ArcGIS as their owner and the Address Manager address id is a cross-reference. Other inputs (owner, 2026-11-07): Octave EAM sites, buildings and functional locations; POSSE addresses and parcels; Oracle HCM work locations, ship-to and bill-to, and asset locations; Dynamics 365 store and service locations. Evidence: person address validation (GHR-PER-04), department and location search (GHR-ORG-10), enhanced addresses (D365-CID-ENR-05), nearest address (ATN-EAM-GMS-05).

| Column | Type | Meaning |
|---|---|---|
| `location_id` | STRING | Canonical id, generated in Fabric (`LOC-` + sequence) |
| `location_name` | STRING | Display name |
| `location_type` | STRING | Site, Building, Functional location, Work location, Ship-to, Bill-to, Store, Service location, Parcel |
| `parent_location_key` | BIGINT | FK to `mdm.location` (site > building > room) |
| `address_line_1`, `address_line_2` | STRING | Street address |
| `city`, `province_state`, `postal_code`, `country_code` | STRING | Address parts; `country_code` ISO 3166-1 alpha-2 |
| `latitude`, `longitude` | DECIMAL(9,6) | Coordinates where a source supplies them |
| `parcel_id` | STRING | Land parcel identifier (POSSE, *to confirm*) |
| `time_zone` | STRING | IANA time zone |
| `match_status` | STRING | NEW, MATCHED, CONFLICT (steward review, SLV-06) |

Cross-references: one row per source code mapped to the golden location (SLV-03): Octave EAM location codes, Oracle location codes, Dynamics 365 store and site ids, POSSE address and parcel ids.

## Procurement domain tables

Added 2026-11-08 (owner): the procurement structures, in the same canonical form as the six domains above: shared pattern columns, Type 2 history, one `mdm.<domain>_xref` table each and a current view `mdm.v_<domain>_current`. Oracle authors all six. They have no MDS publication flow in `XAP-RPT` yet (MDM model open question 12); data stewards and subscribers are recorded in Purview, as for the other domains.

### 7. Supplier: `mdm.supplier`

The golden supplier, authored in Oracle Procurement. Octave EAM vendors for parts and services map to it through the cross-reference (MDM model open question 8). Authoring system: Oracle Procurement. Business key: supplier number. Catalog references: Supplier information and profiles (PRO-SUI, PRO-SUP), Octave EAM purchasing (ATN-EAM-PUR), the Octave EAM and Oracle procurement flows (XAP-EAM).

| Column | Type | Source (Oracle Procurement, *to confirm*) |
|---|---|---|
| `supplier_id` | STRING | Supplier number |
| `supplier_name` | STRING | Supplier name |
| `supplier_type` | STRING | Supplier type |
| `tax_registration` | STRING | Tax registration number |
| `duns_number` | STRING | D-U-N-S number |
| `supplier_status` | STRING | Active, Inactive, On hold |
| `payment_terms_key` | BIGINT | FK to mdm.payment_terms (default terms) |
| `default_currency` | STRING | Invoice currency |
| `is_eam_vendor` | BOOLEAN | Also used as an Octave EAM vendor (MDM model open question 8) |
| `effective_start` | DATE | Supplier start date |
| `effective_end` | DATE | Supplier end date |

Cross-references: Octave EAM vendor code (parts and services vendors; whether every EAM vendor is an Oracle supplier is MDM model open question 8); Dynamics 365 account number (only where the supplier is also a customer: the link goes through mdm.customer_xref (MDM model open question 11)).

### 8. Supplier site: `mdm.supplier_site`

The ordering and remit-to sites of each golden supplier, each linked to its golden location. Authoring system: Oracle Procurement. Business key: supplier number and site code. Catalog references: Supplier profiles (PRO-SUP), Octave EAM purchasing (ATN-EAM-PUR).

| Column | Type | Source (Oracle Procurement, *to confirm*) |
|---|---|---|
| `supplier_site_id` | STRING | Supplier number and site code |
| `supplier_key` | BIGINT | FK to mdm.supplier |
| `site_name` | STRING | Site name |
| `procurement_business_unit` | STRING | Procurement business unit |
| `is_purchasing_site` | BOOLEAN | Ordering site |
| `is_pay_site` | BOOLEAN | Remit-to (pay) site |
| `location_key` | BIGINT | FK to mdm.location (site address) |
| `payment_terms_key` | BIGINT | FK to mdm.payment_terms |
| `site_status` | STRING | Active, Inactive |
| `effective_start` | DATE | Site start date |
| `effective_end` | DATE | Site end date |

Cross-references: Octave EAM vendor address or remit code (to confirm with MDM model open question 8).

### 9. Item: `mdm.item`

The golden item from the Oracle item master. Octave EAM stock and spare parts map to it through the cross-reference (MDM model open question 9). Authoring system: Oracle Product Master Data. Business key: item number. Catalog references: Items (PMD-ITM), Octave EAM materials management (ATN-EAM-MAT).

| Column | Type | Source (Oracle item master, *to confirm*) |
|---|---|---|
| `item_id` | STRING | Item number |
| `item_description` | STRING | Item description |
| `item_type` | STRING | Purchased item, Inventory item, Expense item, Service |
| `primary_uom` | STRING | Primary unit of measure |
| `purchasing_category_key` | BIGINT | FK to mdm.purchasing_category |
| `is_purchasable` | BOOLEAN | Purchasable flag |
| `is_stockable` | BOOLEAN | Stockable flag |
| `manufacturer` | STRING | Manufacturer |
| `manufacturer_part_number` | STRING | Manufacturer part number |
| `item_status` | STRING | Active, Inactive, Obsolete |

Cross-references: Octave EAM part code (stock and spare parts; whether every EAM part is in the Oracle item master is MDM model open question 9).

### 10. Purchasing category: `mdm.purchasing_category`

The commodity hierarchy (UNSPSC style) used to classify items and spend, each category mapped to its default expense account. Authoring system: Oracle Procurement. Business key: category code. Catalog references: Spend classification (PRO-SPC), items (PMD-ITM).

| Column | Type | Source (Oracle Procurement, *to confirm*) |
|---|---|---|
| `purchasing_category_id` | STRING | Category code |
| `category_name` | STRING | Category name |
| `parent_category_key` | BIGINT | FK to mdm.purchasing_category (hierarchy parent) |
| `category_level` | INT | Segment, family, class, commodity |
| `unspsc_code` | STRING | UNSPSC code, where mapped (MDM model open question 10) |
| `expense_gl_account_key` | BIGINT | FK to mdm.gl_account (expense default) |
| `category_status` | STRING | Active, Inactive |

Cross-references: Octave EAM commodity or part class (to confirm with MDM model open question 9).

### 11. Payment terms: `mdm.payment_terms`

Reference data for supplier payment terms, shared by suppliers, sites and agreements. Authoring system: Oracle Payables. Business key: terms name. Catalog references: Invoice to pay (I2P), supplier profiles (PRO-SUP).

| Column | Type | Source (Oracle Payables, *to confirm*) |
|---|---|---|
| `payment_terms_id` | STRING | Terms name |
| `terms_description` | STRING | Description |
| `due_days` | INT | Days until due |
| `discount_percent` | DECIMAL(5,2) | Early payment discount |
| `discount_days` | INT | Days for the discount |
| `effective_start` | DATE | Terms start date |
| `effective_end` | DATE | Terms end date |

Cross-references: Octave EAM payment terms code (to confirm with MDM model open question 8).

### 12. Contract: `mdm.contract`

Blanket and contract purchase agreements as a header-level master; lines and releases stay in Oracle Procurement. Authoring system: Oracle Procurement. Business key: agreement number. Catalog references: Supplier agreements (PRO-AGR), procurement contracts (PRO-CCR), the Octave EAM and Oracle procurement flows (XAP-EAM).

| Column | Type | Source (Oracle Procurement, *to confirm*) |
|---|---|---|
| `contract_id` | STRING | Agreement number |
| `contract_type` | STRING | Blanket purchase agreement, Contract purchase agreement |
| `supplier_key` | BIGINT | FK to mdm.supplier |
| `supplier_site_key` | BIGINT | FK to mdm.supplier_site |
| `procurement_business_unit` | STRING | Procurement business unit |
| `buyer_employee_key` | BIGINT | FK to mdm.employee (buyer) |
| `currency_code` | STRING | Agreement currency |
| `amount_limit` | DECIMAL(18,2) | Agreement amount limit |
| `payment_terms_key` | BIGINT | FK to mdm.payment_terms |
| `start_date` | DATE | Agreement start date |
| `end_date` | DATE | Agreement end date |
| `contract_status` | STRING | Open, On hold, Closed, Expired |

Cross-references: Octave EAM contract or agreement reference on requisitions (XAP-EAM; to confirm with MDM model open question 8).

## Composite canonical records (cross-application, not integrated)

Some entities are held in several applications that do not exchange data with each other, each holding part of the picture. Fabric assembles one canonical record per entity from the Bronze feeds it already receives. It uses the cross-reference tables to find the same entity in each source, and an attribute-ownership rule to say which application supplies each column. Nothing flows back to the applications. Only the six MDS domains are published, and only their certified golden attributes.

### How a composite is built

1. Each application's feed lands in Bronze as today (BRZ).
2. The golden key comes from the domain's `_xref` table (for example `mdm.asset_xref` maps the Octave equipment code and the Oracle asset number to one `asset_key`).
3. `mdm.attribute_ownership` names, for every composite column, the owning application and the survivorship rule when more than one source supplies it.
4. A Silver job writes `mdm.<entity>_360`: one current row per golden key, each column taken from its owner, with `<group>_source_key` and `<group>_as_of` per attribute group so the lineage is visible.
5. Each 360 table has a current view, `mdm.v_<entity>_360_current` (`SELECT * ... WHERE is_current`). Gold reads the 360 tables through those views for cross-application reports; Purview tracks the lineage of every column back to its source (GOV-01).

### `mdm.attribute_ownership`

| Column | Meaning |
|---|---|
| `entity` | asset, customer, employee, location, supplier, item |
| `attribute` | Column name in the 360 table |
| `attribute_group` | For example `eam_attributes`, `oracle_financials` |
| `owning_system` | The application that supplies it |
| `survivorship` | OWNER_ONLY, MOST_RECENT, NON_NULL_FIRST, STEWARD |
| `fallback_system` | Used when the owner has no value (optional) |

### Sample composites

| Composite | Golden key from | Attribute groups and owners |
|---|---|---|
| `mdm.asset_360` | `mdm.asset` (Octave EAM authors) | **EAM attributes** (Octave EAM): class, type, hierarchy, location, criticality, status, manufacturer, model, serial (ATN-EAM-AST). **Oracle financials** (Oracle Fixed Assets): asset number, book, cost, accumulated depreciation, net book value, depreciation method and life, date placed in service (AST). **Maintenance cost** (Octave EAM work orders; Oracle invoiced cost returned by option A, XAP-EAM X-06): work order cost to date, last maintenance date |
| `mdm.customer_360` | `mdm.customer` (Dynamics 365 authors) | **CRM profile** (Dynamics 365 Sales and Customer Service): account, contacts, segment, open cases. **Point of sale** (Dynamics 365 Commerce): loyalty id, last purchase date, lifetime sales, preferred store. **Permits and licences** (POSSE): applicant id, active permits and licences, property links. **Receivables** (Oracle C2C): customer account number, open balance, last payment date. **Service requests** (Octave EAM via XAP-SVC): open service requests |
| `mdm.employee_360` | `mdm.employee` (Oracle HCM authors) | **HR** (Oracle HCM): assignment, job, department, cost centre, manager. **Time and absence** (UKG): pay rule, schedule group, accrual balances, last approved timecard (UKG-WFM). **Maintenance labour** (Octave EAM): trade, labour rate, crew. **Service** (Dynamics 365): user, queue membership. **Identity** (Microsoft Entra ID, ISC-01): user principal name, object ID |
| `mdm.supplier_360` | `mdm.supplier` (Oracle Procurement authors) | **Supplier identity** (Oracle Procurement): name, type, status, tax registration. **Vendor performance** (Octave EAM): vendor code, on-time delivery, parts supplied, last receipt (MDM model open question 8). **Spend and contracts** (Oracle): spend in the last 12 months, open purchase orders, active agreements (`mdm.contract`), last invoice. **Customer link** (Dynamics 365): where the supplier is also a customer, the `mdm.customer` key and account number through `mdm.customer_xref` (MDM model open question 11) |
| `mdm.item_360` | `mdm.item` (Oracle authors) | **Cost and category** (Oracle): description, purchasing category, unit of measure, item cost, last purchase price. **Stock and bins** (Octave EAM): part code, store, bin, quantity on hand, reorder point (MDM model open question 9). **Asset usage** (Octave EAM work orders): assets whose parts list holds the part, issues in the last 12 months, last issue |
| `mdm.location_360` | `mdm.location` (Fabric authors) | **Physical** (Octave EAM): site, building, functional location, assets at the location. **Land** (POSSE): parcel, zoning, permits on the parcel. **Organization** (Oracle): HCM work location, ship-to and bill-to use. **Commercial** (Dynamics 365): store or service location, customers served |

Every attribute group and source name above is a sample to confirm with each application's owner. Personal data in the customer and employee composites is labelled in Purview (GOV-02), and access to the 360 tables follows the strictest label among their columns.

### Spark SQL: two of the composites

```sql
CREATE TABLE IF NOT EXISTS mdm.attribute_ownership (
  entity STRING, attribute STRING, attribute_group STRING, owning_system STRING,
  survivorship STRING, fallback_system STRING, effective_from DATE, effective_to DATE
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.asset_360 (
  asset_key BIGINT, asset_id STRING,
  -- EAM attributes (Octave EAM)
  asset_description STRING, equipment_type STRING, asset_class STRING, parent_asset_id STRING,
  location_key BIGINT, criticality STRING, asset_status STRING, manufacturer STRING, model STRING, serial_number STRING,
  eam_source_key STRING, eam_as_of TIMESTAMP,
  -- Oracle financials (Oracle Fixed Assets)
  fixed_asset_number STRING, asset_book STRING, original_cost DECIMAL(18,2), accumulated_depreciation DECIMAL(18,2),
  net_book_value DECIMAL(18,2), depreciation_method STRING, life_in_months INT, date_placed_in_service DATE,
  oracle_source_key STRING, oracle_as_of TIMESTAMP,
  -- Maintenance cost (Octave EAM work orders, Oracle invoiced cost)
  work_order_cost_to_date DECIMAL(18,2), last_maintenance_date DATE, maintenance_as_of TIMESTAMP,
  is_current BOOLEAN, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.customer_360 (
  customer_key BIGINT, customer_id STRING,
  -- CRM profile (Dynamics 365 Sales and Customer Service)
  customer_name STRING, party_type STRING, segment STRING, open_cases INT, crm_source_key STRING, crm_as_of TIMESTAMP,
  -- Point of sale (Dynamics 365 Commerce)
  loyalty_id STRING, last_purchase_date DATE, lifetime_sales DECIMAL(18,2), preferred_store_location_key BIGINT,
  pos_source_key STRING, pos_as_of TIMESTAMP,
  -- Permits and licences (POSSE)
  applicant_id STRING, active_permits INT, active_licences INT, posse_source_key STRING, posse_as_of TIMESTAMP,
  -- Receivables (Oracle)
  customer_account_number STRING, open_balance DECIMAL(18,2), last_payment_date DATE, oracle_source_key STRING, oracle_as_of TIMESTAMP,
  -- Service requests (Octave EAM)
  open_service_requests INT, eam_as_of TIMESTAMP,
  is_current BOOLEAN, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;
```

### Spark SQL: the procurement composites

```sql
CREATE TABLE IF NOT EXISTS mdm.supplier_360 (
  supplier_key BIGINT, supplier_id STRING,
  -- Supplier identity (Oracle Procurement)
  supplier_name STRING, supplier_type STRING, supplier_status STRING, tax_registration STRING,
  identity_source_key STRING, identity_as_of TIMESTAMP,
  -- Vendor performance (Octave EAM)
  eam_vendor_code STRING, on_time_delivery_pct DECIMAL(5,2), parts_supplied INT, last_receipt_date DATE,
  eam_source_key STRING, eam_as_of TIMESTAMP,
  -- Spend and contracts (Oracle)
  spend_last_12_months DECIMAL(18,2), open_po_amount DECIMAL(18,2), active_contracts INT, last_invoice_date DATE,
  spend_as_of TIMESTAMP,
  -- Customer link (Dynamics 365, where the supplier is also a customer)
  customer_key BIGINT, d365_account_number STRING, d365_as_of TIMESTAMP,
  is_current BOOLEAN, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE OR REPLACE VIEW mdm.v_supplier_360_current AS
  SELECT * FROM mdm.supplier_360 WHERE is_current;
CREATE TABLE IF NOT EXISTS mdm.item_360 (
  item_key BIGINT, item_id STRING,
  -- Cost and category (Oracle)
  item_description STRING, purchasing_category_id STRING, primary_uom STRING, standard_cost DECIMAL(18,4),
  last_po_price DECIMAL(18,4), oracle_source_key STRING, oracle_as_of TIMESTAMP,
  -- Stock and bins (Octave EAM)
  eam_part_code STRING, store_code STRING, bin_location STRING, qty_on_hand DECIMAL(18,2), reorder_point DECIMAL(18,2),
  eam_source_key STRING, eam_as_of TIMESTAMP,
  -- Asset usage (Octave EAM work orders)
  assets_using_part INT, issues_last_12_months INT, last_issued_date DATE, usage_as_of TIMESTAMP,
  is_current BOOLEAN, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE OR REPLACE VIEW mdm.v_item_360_current AS
  SELECT * FROM mdm.item_360 WHERE is_current;
```

## Shared control tables

| Table | Purpose | Key columns |
|---|---|---|
| `mdm.source_system` | Registered sources and authoring systems | `source_system`, `name`, `integration_platform` (OIC, AIS, Dataverse link), `is_authoring_for` |
| `mdm.subscription` | Which application subscribes to which domain: a read-only copy of the subscriptions maintained in Purview | `domain`, `subscriber_system`, `channel` (OIC or AIS), `mechanism` (API, file, shortcut; TBD), `is_active` |
| `mdm.publication_log` | Each certified change sent to a subscriber, and its acknowledgement (MDS flows) | `domain`, `<domain>_key`, `subscriber_system`, `sent_at`, `ack_status`, `ack_at`, `rejection_reason` |
| `mdm.stewardship_task` | Conflicts, new records and rejected publications routed to the data steward | `domain`, `<domain>_key`, `task_type`, `opened_at`, `assigned_to`, `resolution`, `closed_at` |
| `mdm.ref_code` | Canonical code sets used by the domain tables (status, types, country) and their source mappings | `code_set`, `canonical_code`, `source_system`, `source_code`, `description` |

## Relationships between domains

- Employee → cost centre, work location, manager (employee).
- Cost centre → manager (employee), location; parent cost centre.
- Asset → location, cost centre; parent asset.
- Customer → billing and service locations.
- Location → parent location.
- Supplier → default payment terms. Supplier site → supplier, location, payment terms.
- Item → purchasing category. Purchasing category → parent category, expense GL account.
- Contract → supplier, supplier site, buyer (employee), payment terms.
- GL account → parent account. Account combinations (company, cost centre, account and other segments) stay in Oracle and in Gold facts; they are not an MDM domain here.

Gold builds conformed dimensions from the current, certified rows: `dim_gl_account`, `dim_cost_centre`, `dim_employee`, `dim_asset`, `dim_customer`, `dim_location`, and for procurement `dim_supplier`, `dim_supplier_site`, `dim_item`, `dim_purchasing_category`, `dim_payment_terms`, `dim_contract`.

## Appendix: Spark SQL (Fabric notebook, `lh_silver`)

```sql
CREATE SCHEMA IF NOT EXISTS mdm;

CREATE TABLE IF NOT EXISTS mdm.gl_account (
  gl_account_key BIGINT, gl_account_id STRING, account_name STRING, account_type STRING,
  parent_account_id STRING, hierarchy_name STRING, chart_of_accounts STRING,
  is_posting_allowed BOOLEAN, is_budgeting_allowed BOOLEAN, effective_start DATE, effective_end DATE,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.cost_centre (
  cost_centre_key BIGINT, cost_centre_id STRING, cost_centre_name STRING, parent_cost_centre_id STRING,
  department_code STRING, department_name STRING, business_unit STRING,
  manager_employee_key BIGINT, location_key BIGINT, effective_start DATE, effective_end DATE,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.employee (
  employee_key BIGINT, employee_id STRING, assignment_number STRING,
  first_name STRING, last_name STRING, preferred_name STRING, work_email STRING,
  worker_type STRING, assignment_status STRING, hire_date DATE, termination_date DATE,
  job_code STRING, position_code STRING, cost_centre_key BIGINT, work_location_key BIGINT,
  manager_employee_key BIGINT, fte DECIMAL(5,2),
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.asset (
  asset_key BIGINT, asset_id STRING, asset_description STRING, equipment_type STRING,
  asset_class STRING, asset_category STRING, parent_asset_key BIGINT, location_key BIGINT,
  cost_centre_key BIGINT, asset_status STRING, criticality STRING, manufacturer STRING,
  model STRING, serial_number STRING, commission_date DATE, fixed_asset_number STRING,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.customer (
  customer_key BIGINT, customer_id STRING, customer_name STRING, party_type STRING,
  primary_contact_name STRING, email STRING, phone STRING, billing_location_key BIGINT,
  service_location_key BIGINT, tax_registration STRING, customer_since DATE, customer_status STRING,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.location (
  location_key BIGINT, location_id STRING, location_name STRING, location_type STRING,
  parent_location_key BIGINT, address_line_1 STRING, address_line_2 STRING, city STRING,
  province_state STRING, postal_code STRING, country_code STRING,
  latitude DECIMAL(9,6), longitude DECIMAL(9,6), parcel_id STRING, time_zone STRING, match_status STRING,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

-- Procurement domains (owner, 2026-11-08)
CREATE TABLE IF NOT EXISTS mdm.supplier (
  supplier_key BIGINT, supplier_id STRING, supplier_name STRING, supplier_type STRING,
  tax_registration STRING, duns_number STRING, supplier_status STRING, payment_terms_key BIGINT,
  default_currency STRING, is_eam_vendor BOOLEAN, effective_start DATE, effective_end DATE,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.supplier_site (
  supplier_site_key BIGINT, supplier_site_id STRING, supplier_key BIGINT, site_name STRING,
  procurement_business_unit STRING, is_purchasing_site BOOLEAN, is_pay_site BOOLEAN, location_key BIGINT,
  payment_terms_key BIGINT, site_status STRING, effective_start DATE, effective_end DATE,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.item (
  item_key BIGINT, item_id STRING, item_description STRING, item_type STRING, primary_uom STRING,
  purchasing_category_key BIGINT, is_purchasable BOOLEAN, is_stockable BOOLEAN,
  manufacturer STRING, manufacturer_part_number STRING, item_status STRING,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.purchasing_category (
  purchasing_category_key BIGINT, purchasing_category_id STRING, category_name STRING,
  parent_category_key BIGINT, category_level INT, unspsc_code STRING, expense_gl_account_key BIGINT,
  category_status STRING,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.payment_terms (
  payment_terms_key BIGINT, payment_terms_id STRING, terms_description STRING, due_days INT,
  discount_percent DECIMAL(5,2), discount_days INT, effective_start DATE, effective_end DATE,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

CREATE TABLE IF NOT EXISTS mdm.contract (
  contract_key BIGINT, contract_id STRING, contract_type STRING, supplier_key BIGINT, supplier_site_key BIGINT,
  procurement_business_unit STRING, buyer_employee_key BIGINT, currency_code STRING, amount_limit DECIMAL(18,2),
  payment_terms_key BIGINT, start_date DATE, end_date DATE, contract_status STRING,
  authoring_system STRING, status STRING, is_certified BOOLEAN, data_steward STRING,
  valid_from TIMESTAMP, valid_to TIMESTAMP, is_current BOOLEAN, record_hash STRING,
  created_at TIMESTAMP, updated_at TIMESTAMP, source_batch_id STRING
) USING DELTA;

-- One cross-reference table per domain; the asset one shown, the others differ only in the key name.
CREATE TABLE IF NOT EXISTS mdm.asset_xref (
  asset_key BIGINT, source_system STRING, source_key STRING, source_key_type STRING,
  match_method STRING, match_confidence DECIMAL(5,2), is_active BOOLEAN,
  valid_from TIMESTAMP, valid_to TIMESTAMP
) USING DELTA;

CREATE OR REPLACE VIEW mdm.v_asset_current AS
  SELECT * FROM mdm.asset WHERE is_current AND is_certified;
```

## Open questions

Numbered as "MDM model open question N" where the tables above refer to them; references to the Fabric proposal's questions say so.

1. Confirm every *to confirm* source attribute against the source system (field names, keys, code values).
2. The chart of accounts structure: which segments exist and which one is the cost centre (CFG-ENT-02).
3. Which applications subscribe and who stewards each domain: maintained in Purview (2026-11-08), but the actual names are not yet recorded there. The outbound mechanism per subscriber is still TBD (Fabric proposal, open question 8).
4. Location match and survivorship rules (open question 6). The address input is decided: Esri ArcGIS Address Manager owns addresses (owner, 2026-11-10).
5. Whether Employee should carry more than one assignment (global or multiple assignments, GHR-LCY-10).
6. The attribute owner and survivorship rule for every composite column, and who approves them (the domain data steward is assumed).
7. Matching rules for entities with no shared key: which attributes match, and when a steward must confirm. (POSSE applicants are settled: each one is a Dynamics 365 customer, owner 2026-11-08; how the POSSE applicant id reaches the Dynamics 365 account is still to confirm.)
8. Whether every Octave EAM vendor (parts and services) is an Oracle supplier, so that the EAM vendor code is only a cross-reference to `mdm.supplier`, or whether some EAM vendors exist only in Octave EAM. The same answer settles the EAM vendor sites, payment terms and contract references.
9. Whether every Octave EAM stock and spare part is an Oracle item, so that the EAM part code is only a cross-reference to `mdm.item`, and how EAM part classes map to purchasing categories.
10. Whether the purchasing categories follow UNSPSC, and at which level the commodity hierarchy maps to UNSPSC codes.
11. How a supplier that is also a Dynamics 365 customer is matched (shared tax registration, steward confirmation), so that `mdm.supplier_360` can carry the `mdm.customer` key.
12. Whether the procurement domains get MDS publication flows in `XAP-RPT`, and to which subscribers (recorded in Purview).
13. Whether Octave EAM takes employees and organizations from the MDS-03 and MDS-02 publications instead of its direct OIC feed from Oracle HCM (XAP-EAM-WRK-01; Entra identity spec, open question 2). Listed as an option (owner, 2026-11-10); the direct OIC feed stays the design until it is chosen.
14. How each application's own data warehouse in Fabric (owner, 2026-11-12; the EAM Data Warehouse first) takes the shared MDM values, and how the GL control values for the interim NetSuite journals (`XAP-NSI-GLJ-01`) are mapped to `mdm.gl_account` and `mdm.cost_centre`.
