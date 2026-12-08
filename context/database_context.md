Tables available:
    Sales: sales_opportunity, sales_account, sales_user
    Finance: financial_clientportfoliomapping, financial_cliententitymapping, financial_mmactualbacklog, financial_mmplan, financial_mmtargetportfolio, financial_dbactualbacklog, financial_dbplantarget, financial_takticalactualbacklog, financial_tdplantarget

All column names below are case-sensitive and contain spaces/mixed case in several tables — always double-quote them in SQL, e.g. "Client Name", "Apr-26".

IMPORTANT — data quality: financial_mmactualbacklog, financial_mmplan, financial_mmtargetportfolio, financial_dbactualbacklog, financial_dbplantarget, financial_takticalactualbacklog, and financial_tdplantarget all mix real client rows with rollup/placeholder rows (e.g. "Board Plan NC", "Board Plan EC", "Target", "NC Target", "EC Target"). Each of these tables has an is_aggregate boolean column that flags these rows directly — always filter WHERE is_aggregate = false (or = FALSE) before doing any client-level sum, average, or join. Do not fall back to name-pattern matching (ILIKE '%target%'/'%board%') to find these rows — is_aggregate already does it reliably.

IMPORTANT — client access control: every table below that is tagged **Client-scoped** carries a column that identifies the client the row belongs to. Access to this data is restricted per user — before running any query against a client-scoped table, call get_mapped_clients to get the list of clients the current user is allowed to see, then add a filter on that table's client column restricting rows to that list (e.g. WHERE "Client Name" = ANY(:mapped_clients)). Never return or aggregate client-scoped rows outside the user's mapped client list, even if the user asks for "all clients" or a client by name that isn't in their mapped list.

sales_opportunity and sales_account are also client-scoped, even though neither carries a client name column directly — resolve each row's client through the Sales ↔ Finance Bridge join below (sales_account.Client_ID__c -> financial_clientportfoliomapping."MM ID", with Name/SF Client Name/Client Entity as fallbacks), then restrict the resolved client name to the get_mapped_clients list. This filter applies to every query against these two tables, not only ones naming a client directly.

Call get_mapped_clients once per conversation, on the very first question asked — regardless of topic, and even if that question doesn't appear to need a query — rather than waiting until a client-scoped table is actually queried.

Examples (every table is restricted to its latest snapshot_date, as every query must be — without it each row is counted once per snapshot and totals come out about twice as large):

- Wrong (includes placeholder rows, double-counts against real clients):
  SELECT SUM("FY27 Total") FROM financial_mmtargetportfolio
  WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM financial_mmtargetportfolio);

- Right (client-level total, placeholders excluded):
  SELECT SUM("FY27 Total") FROM financial_mmtargetportfolio
  WHERE is_aggregate = false
    AND snapshot_date = (SELECT MAX(snapshot_date) FROM financial_mmtargetportfolio);

- Wrong (fragile, will miss/mismatch rows like "EC Target" or catch legitimate client names containing "target"):
  SELECT * FROM financial_dbplantarget
  WHERE "Account" NOT ILIKE '%target%' AND "Account" NOT ILIKE '%board%'
    AND snapshot_date = (SELECT MAX(snapshot_date) FROM financial_dbplantarget);

- Right (same intent, reliable):
  SELECT * FROM financial_dbplantarget
  WHERE is_aggregate = false
    AND snapshot_date = (SELECT MAX(snapshot_date) FROM financial_dbplantarget);

- If you actually want the pre-computed rollup/company-wide total (e.g. "what's the total NC target across all clients"), query the is_aggregate = true row directly instead of summing client rows yourself:
  SELECT "FY27 Total" FROM financial_mmtargetportfolio
  WHERE is_aggregate = true AND "Client Name" = 'NC Target'
    AND snapshot_date = (SELECT MAX(snapshot_date) FROM financial_mmtargetportfolio);

- Joining to the mapping table should also filter first, so placeholder rows don't produce spurious/null-matched join rows, and must restrict both tables to their latest snapshot_date so rows are not repeated once per snapshot:
  SELECT b."Client Name", b."Total", m."Portfolio Lead"
  FROM financial_mmactualbacklog b
  JOIN financial_clientportfoliomapping m ON m."Client Name" = b."Client Name"
  WHERE b.is_aggregate = false
    AND b.snapshot_date = (SELECT MAX(snapshot_date) FROM financial_mmactualbacklog)
    AND m.snapshot_date = (SELECT MAX(snapshot_date) FROM financial_clientportfoliomapping);

## Table: public.sales_opportunity

**Client-scoped (indirect)** — no client column on this table; resolve client via sales_account (see Sales ↔ Finance Bridge below), then filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| snapshot_date | date |
| Id | text |
| AccountId | text |
| Name | text |
| Description | text |
| StageName | text |
| Probability | double precision |
| CloseDate | date |
| IsClosed | boolean |
| OwnerId | text |
| CreatedDate | timestamptz |
| Annual_Contracted_Value__c | double precision |
| LeadSource | text |
| Company_Group__c | text |
| Go_Live_Date__c | text |
| HeadCount__c | text |
| Resource_Type__c | text |
| Service_Delivery_Model__c | text |
| LastStageChangeInDays | integer |
| Revenue_Type__c | text |
| LastActivityInDays | integer |
| Project_Duration__c | text |
| Portfolio_Lead__c | text (full name typed on the deal, e.g. 'Sarah Rose'; '' on most rows) |
| Revenue_Start_Date__c | date |

## Table: public.sales_account

**Client-scoped (indirect)** — resolve client via the Sales ↔ Finance Bridge join below (Client_ID__c -> financial_clientportfoliomapping."MM ID", falling back to Name/SF Client Name/Client Entity), then filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| snapshot_date | date |
| Id | text |
| Name | text |
| Status__c | text (Active / Deactivated / Inactive) |
| Type | text (Prospect / Other / New Business / Partner / Customer / '') |
| Industry | text |
| Account_Type__c | text (Existing Client / New Client) |
| OwnerId | text |
| Primary_Account_Lead_Source__c | text |
| Client_ID__c | text (join key: MM ID, blank for many rows) |

## Table: public.sales_user

| Column | Type |
|---|---|
| id | bigint |
| snapshot_date | date |
| Id | text |
| Name | text |
| IsActive | boolean |

## Table: public.financial_clientportfoliomapping

Central mapping sheet: Client ↔ Portfolio Lead ↔ Entity

**Client-scoped** — client column: "Client Name" — filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| snapshot_date | date |
| Client Name | text |
| Portfolio Lead | text |
| Client Partner | text |
| Client Entity | text |
| MM ID | text |
| Operational Group | text (Mediamint / DataBeat / Taktical) |
| Portfolio Lead Email | text |
| Client Partner Email | text |
| Client Type | text (Existing Client / New Client) |
| SF Client Name | text |

## Table: public.financial_cliententitymapping

Client partnership tier mapping

**Client-scoped** — client column: Client — filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| snapshot_date | date |
| Client | text |
| Partnership Level | text (1. Mint Platinum / 2. Mint Elite / 3. Mint Core / 4. Mint Agencies / 5. Mint SMB) |

## Table: public.financial_mmactualbacklog

Mediamint Actual & Backlog by client

**Client-scoped** — client column: "Client Name" — filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| Apr-26 ... Mar-27 | integer (monthly values) |
| snapshot_date | date |
| Client Name | text |
| is_aggregate | boolean (true = rollup/placeholder row, e.g. "Board Plan NC" — exclude for client-level analysis) |
| Total | integer |

## Table: public.financial_mmplan

Mediamint FY27 Board Plan by client

**Client-scoped** — client column: "Client Name" — filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| Apr-26 ... Mar-27 | integer (monthly values) |
| snapshot_date | date |
| Client Name | text |
| is_aggregate | boolean (true = rollup/placeholder row, e.g. "Board Plan NC" — exclude for client-level analysis) |
| FY27 Total | integer |

## Table: public.financial_mmtargetportfolio

Mediamint FY27 Target by client, w/ portfolio

**Client-scoped** — client column: "Client Name" — filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| Apr-26 ... Mar-27 | integer (monthly values) |
| snapshot_date | date |
| Client Name | text |
| is_aggregate | boolean (true = rollup/placeholder row, e.g. "NC Target" — exclude for client-level analysis) |
| FY27 Total | integer |

## Table: public.financial_dbactualbacklog

DataBeat Actual & Backlog by client

**Client-scoped** — client column: "Account" — filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| Apr-26 ... Mar-27 | integer (monthly values) |
| snapshot_date | date |
| Account | text |
| is_aggregate | boolean |
| Total | integer |

## Table: public.financial_dbplantarget

DataBeat FY27 Plan & Target

**Client-scoped** — client column: "Account" — filter to the user's mapped clients (from get_mapped_clients) before returning results.

| Column | Type |
|---|---|
| id | bigint |
| Apr-26 ... Mar-27 | integer (monthly values) |
| snapshot_date | date |
| Account | text |
| is_aggregate | boolean (true = rollup/placeholder row, e.g. "Board Plan NC", "Target" — exclude for client-level analysis) |
| FY27 | integer |

## Table: public.financial_takticalactualbacklog

Taktical Digital Actual & Backlog by client

| Column | Type |
|---|---|
| id | bigint |
| Apr-26 ... Mar-27 | integer (monthly values) |
| snapshot_date | date |
| Client Name | text |
| is_aggregate | boolean |
| Total | integer |

## Table: public.financial_tdplantarget

Taktical FY27 Plan & Target

| Column | Type |
|---|---|
| id | bigint |
| Apr-26 ... Mar-27 | integer (monthly values) |
| snapshot_date | date |
| Client | text |
| is_aggregate | boolean (true = rollup/placeholder row, e.g. "Target" — exclude for client-level analysis) |
| FY 27 | integer |

## Relationships

### Core Sales Tables

| Table A | Column A | Table B | Column B | Relationship |
|---|---|---|---|---|
| sales_opportunity | AccountId | sales_account | Id | Deal -> owning Account |
| sales_opportunity | OwnerId | sales_user | Id | Deal -> Opportunity Owner (rep) |
| sales_account | OwnerId | sales_user | Id | Account -> Account Owner |

### Sales ↔ Finance Bridge (the "Waterfall" logic)

| Table A | Column A | Table B | Column B | Relationship / Match Priority |
|---|---|---|---|---|
| sales_account | Client_ID__c | financial_clientportfoliomapping | MM ID | Step 1 (most reliable) - ID match |
| sales_account | Name | financial_clientportfoliomapping | SF Client Name | Step 2 - verified SF spelling match |
| sales_account | Name | financial_clientportfoliomapping | Client Entity | Step 3 - direct entity name match |
| sales_opportunity | Company_Group__c | financial_clientportfoliomapping | Operational Group | Step 4 (last resort, group-level only) |

Steps 1-3 apply to specific account attribution (Use Case B). All 4 steps apply to broad group/entity classification (Use Case A) — stop at the first step that returns a match.

IMPORTANT — how to compare names in Steps 1-3: matching is case-insensitive and ignores leading/trailing spaces. Compare with lower(trim(...)) on both sides, e.g. lower(trim(a."Name")) = lower(trim(m."SF Client Name")) (Step 2) and lower(trim(a."Name")) = lower(trim(m."Client Entity")) (Step 3); for Step 1 use trim(a."Client_ID__c") = trim(m."MM ID"). Salesforce and the mapping sheet often differ only in capitalization (e.g. "Freedomcare" vs "FreedomCare"), and a plain = would wrongly leave those deals unmatched. Never match on blank values: skip rows where the trimmed value is NULL or an empty string, so blanks do not match each other.

IMPORTANT — snapshots: financial_clientportfoliomapping, sales_account, sales_opportunity and every financial_* table keep up to two snapshot_date values. Every query must restrict each table it reads to that table's latest snapshot_date. A join to the mapping table that does not do this repeats every row once per snapshot, and each extra join to it multiplies the repeats again — counts, ACV and revenue then come out several times too large.

IMPORTANT — always attribute an account to its client with the resolver below, copied as written. Never write the 3-step fallback yourself as separate LEFT JOINs with COALESCE. The resolver reads the latest snapshot of both tables, returns at most one client per account, and drops any account that cannot be attributed to exactly one client:
- Unmapped: none of the steps matched.
- Ambiguous: the first step that matched returned more than one distinct client (for example a Client Entity shared by two clients). Never pick one of them — the account is excluded from results, row-level listings and aggregates alike, exactly like an unmapped account.

#### Account → client resolver (canonical — copy as written)

```sql
WITH latest_map AS (
  SELECT * FROM financial_clientportfoliomapping
  WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM financial_clientportfoliomapping)
),
latest_acc AS (
  SELECT * FROM sales_account
  WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM sales_account)
),
candidates AS (
  SELECT a."Id" AS account_id, 1 AS step, m."Client Name" AS client
  FROM latest_acc a JOIN latest_map m ON trim(a."Client_ID__c") = trim(m."MM ID") AND trim(a."Client_ID__c") <> ''
  UNION
  SELECT a."Id", 2, m."Client Name"
  FROM latest_acc a JOIN latest_map m ON lower(trim(a."Name")) = lower(trim(m."SF Client Name")) AND trim(a."Name") <> ''
  UNION
  SELECT a."Id", 3, m."Client Name"
  FROM latest_acc a JOIN latest_map m ON lower(trim(a."Name")) = lower(trim(m."Client Entity")) AND trim(a."Name") <> ''
),
first_step AS (
  SELECT account_id, MIN(step) AS step FROM candidates GROUP BY account_id
),
resolved AS (
  SELECT c.account_id, MIN(c.client) AS resolved_client
  FROM candidates c
  JOIN first_step f ON f.account_id = c.account_id AND f.step = c.step
  GROUP BY c.account_id
  HAVING COUNT(DISTINCT c.client) = 1
)
```

Append your own SELECT after it, or add further CTEs separated by commas. Join sales_opportunity with o."AccountId" = r.account_id (alias resolved as r). latest_acc exposes the sales_account columns (e.g. "Name", "Type") and latest_map exposes the mapping columns (e.g. "Operational Group", "Portfolio Lead"); join latest_map on latest_map."Client Name" = r.resolved_client. Apply the get_mapped_clients filter to r.resolved_client.

IMPORTANT — access control on Step 4 rows: a row that only matches via Step 4 (Steps 1-3 all failed) has no resolved client — it is only known to belong to an Operational Group, not to a specific client, so it cannot be checked against the user's mapped client list. Never expose such a row's individual fields (deal name, account name, ACV, stage, close date, etc.). It may only be reported as part of an aggregate count/sum at the Operational Group level, and only for groups the user already has mapped clients in.

### Finance Tables ↔ Central Mapping Sheet

All finance tables join back to financial_clientportfoliomapping using client name (and MM ID where available) as the key, with both sides restricted to their latest snapshot_date:

| Table A | Column A | Table B | Column B |
|---|---|---|---|
| financial_mmactualbacklog | Client Name | financial_clientportfoliomapping | Client Name |
| financial_mmplan | Client Name | financial_clientportfoliomapping | Client Name |
| financial_mmtargetportfolio | Client Name | financial_clientportfoliomapping | Client Name |
| financial_dbactualbacklog | Account | financial_clientportfoliomapping | Client Name |
| financial_dbplantarget | Account | financial_clientportfoliomapping | Client Name * |
| financial_takticalactualbacklog | Client Name | financial_clientportfoliomapping | Client Name |
| financial_tdplantarget | Client | financial_clientportfoliomapping | Client Name * |
| financial_cliententitymapping | Client | financial_clientportfoliomapping | Client Name |

\* DB and TD Plan & Target tables mix per-client rows with cumulative/rollup rows flagged by is_aggregate = true (e.g. "Board Plan NC", "Target") — filter these out (WHERE is_aggregate = false) before doing client-level Target attribution.

### Key Notes on the Relationships

- Client_ID__c / MM ID is the most reliable join key wherever it's populated — it directly links sales_account.Client_ID__c to every finance table's client name field via the mapping sheet. It is blank for many sales_account rows.
- Client Entity in the mapping sheet serves double duty: it rolls up subsidiary companies under one parent for reporting, and acts as a fallback match key against sales_account.Name.
- Operational Group in the mapping sheet is the field that ultimately decides whether a client/deal counts under Mediamint, DataBeat, or Taktical for entity-level rollups.
- is_aggregate = true rows are pre-flagged rollup/placeholder rows (parent totals, "Board Plan NC/EC", "Target", "NC Target") mixed into the plan/target/backlog tables — always filter WHERE is_aggregate = false for client-level math; leave them in only when you deliberately want the pre-computed rollup total.
- financial_cliententitymapping gives each client's Partnership Level tier (1. Mint Platinum highest ... 5. Mint SMB lowest), separate from the client_type Existing/New flag in financial_clientportfoliomapping.
