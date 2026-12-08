# Internal Sales & Finance Dashboard — Project Reference

## 1. What This Is

An internal Sales and Finance dashboard for **Mediamint** (parent company) and its subsidiaries, **DataBeat** and **Taktical Digital**. It blends Sales pipeline data with Finance actuals/plan data to give a unified view of revenue, pipeline, and target performance per client, portfolio lead, and entity.

The application only shows data for the current fiscal year: **April 2026 – March 2027 ("FY27")**.

---

## 2. Organizational Structure

- **Parent:** Mediamint (MM)
- **Subsidiaries:** DataBeat (DB), Taktical Digital (TD)
- These three are referred to as **Operational Groups** in the mapping sheet, and correspond to the entity-level filters/rollups in the app (also referred to as "Business Group" / "Biz Group").

---

## 3. Data Sources

### 3.1 Sales Tables:
- **Opportunity**
- **Account**
- **User**

### 3.2 Finance Tables:
- Taktical Actual & Backlog
- CP & portfolio lead mapped
- MM Actual & Backlog
- MM FY27 Plan
- MM Target with Portfolio FY27
- DB Actual & Backlog
- DB FY27 Plan & Target
- TD FY27 Plan & Target
- **Note:** Only Mediamint has a client-level breakdown for *Target*. DataBeat and Taktical only have client-level breakdown for *Plan* — but both still have a cumulative monthly Target across all clients.

---

## 4. Central Mapping Sheet — "CP & Portfolio Lead Mapped"

This is the tab used to tie together Client, Financial data, and Sales data. It has 11 columns; 10 are currently in use.

| Column | Purpose |
|---|---|
| Client Name | Join key to match clients across Actual, Backlog, Plan, and Target sheets |
| Portfolio Lead | Employee managing the client |
| Client Partner | Employee managing the client |
| Client Entity | Parent organization of the client; used to roll up related subsidiary companies under one cumulative number, and also used to map a client's Financial data to Sales data |
| MM ID | ID used to map a client's Financial data to Sales data |
| Operational Group | Entity name of the organization (MM / DB / TD) |
| Portfolio Lead Email | Employee email |
| Client Partner Email | Employee email |
| Client Type | Existing vs. New client |
| Client Tier | *Not currently used* — Client Tier is instead pulled from the Client Entity Mapping tab |
| SF Client Name | Manually verified alternate spelling used, after MM ID, to map Financial data to Sales data |

---

## 5. Client ↔ Deal Mapping ("Waterfall" / Fallback Logic)

**Problem:** The client/account name typed into Salesforce doesn't always match the name used internally in the Finance sheet (e.g. Salesforce "Amazon Web Services" vs. internal "Amazon"). Without a fallback, these deals show as **unmapped** and their dollars aren't counted toward that client.

**Solution:** Try matching methods in order of reliability; stop at the first one that finds a match; only fall through to the next step if the current one is empty.

### 5.1 The Steps

1. **Match by ID** (most reliable) — Opportunity's `AccountId` → Account table's `Client_id__c`, matched against **MM ID** in the mapping sheet.
2. **Match by "SF Client Name"** — the mapping sheet's manually-verified Salesforce spelling, matched against the Account table's `Name` column.
3. **Match by Client Entity name** — direct comparison of Client Entity to the Account table's `Name` column.

A deal that fails every step is correctly left **unmapped** rather than being force-matched — including at the group level. There is no group-level fallback: the Opportunity table's `Company_Group__c` field is not used for client or group attribution (it produced false-positive group matches and has been removed from the waterfall), so it must never be joined against the mapping sheet's Operational Group column to attribute a deal.

### 5.2 Known Gap
Some deals have no ID, no SF Client Name entry, and a Salesforce name that doesn't match the internal records at all. These are unmapped — not attributable to a specific account, and not countable toward any group-level total either. Closing this gap means adding more entries to the SF Client Name column for the clients still falling through.

---

## 6. Key Metric Definitions

| Term | Definition |
|---|---|
| **Actual** | Amount already invoiced to the client. From the Actuals sheet, everything **up to and including last month**. |
| **Backlog** | Amount expected to be invoiced to the client. From the Actuals sheet, everything **from the current month onward**. |
| **Board Plan** | Pulled from the Plan Sheet. |
| **Target** | Pulled from the Plan Sheet. |
| **ACV** | Opportunity table's `Annual_Contracted_Value__c` column. |
| **Weighted Pipeline / Pipeline Revenue** | `Annual_Contracted_Value__c` × Opportunity `Probability`. |
| **Stage** | Opportunity table's `StageName`; probability (and therefore weighted pipeline) is derived from the stage a deal sits in. |
| **Line of Sight / Landing** | Actual + Backlog + Pipeline Revenue |
| **Win Rate** | Closed Won ÷ (Closed Won + Closed Lost + Withdrawn) |
| **Open Deal** | Any deal **not** in Closed Won / Closed Lost / Withdrawn stages |
| **Closed Deal** | Deal in Closed Won, Closed Lost, or Withdrawn stage |
| **Deal Age** | `CURRENT_DATE - CreatedDate` (days). Always measured from `CreatedDate` — never substitute `LastStageChangeInDays` or `LastActivityInDays` for "age". |
| **Stuck Deal** | An **open** deal (see Open Deal above) whose Deal Age > 60 days |
| **Past Close Date Deal** | Deal whose close date has already passed |
| **Churn** | Comparison of a client's revenue this month vs. the prior month |

**Which pipeline figure is shown where:**
- **Revenue views** → Pipeline Revenue (weighted) blended with Actual + Backlog
- **Sales/Opportunity views** → ACV (unweighted)

---

## 7. Weighted Pipeline Spread Logic (Revenue Tabs)

Used wherever weighted pipeline is blended with Actual/Backlog to build revenue views. Two new fields are added alongside the existing **ACV** and **WTD Pipeline** fields on the Opportunity:

- **ACV FY27 (Current FY)** — ACV for the current financial year
- **WTD Pipeline FY27 (Current FY)** — WTD Pipeline for the current financial year

The same spreading logic applies to both ACV and WTD Pipeline; a deal's total value is spread across the months **following its revenue start date** (the Opportunity's `Revenue_Start_Date__c` — never `CloseDate`):

- **Revenue-start month:**
  - If revenue start date is **on/after the 25th** of the month → contributes **0** for that month
  - If revenue start date is **before the 25th** → contributes a prorated amount: `Monthly Amount × (Days in month − Revenue Start Day) ÷ Days in month` *(days-remaining share of that month)*
- **Every month after the revenue-start month** → full Monthly Amount (Total ACV or WTD Pipeline ÷ 12)

A deal whose `Revenue_Start_Date__c` is NULL cannot be placed in a month. Leave it out of the spread, and tell the user how many deals (and how much WTD Pipeline / ACV) were left out. Do not substitute `CloseDate` for a missing revenue start date. `CloseDate` still drives questions that are about closing itself, such as Past Close Date Deals.

**Worked example:**

| | Opportunity 1 | Opportunity 2 |
|---|---|---|
| ACV | $1,000 | $800 |
| WTD Pipeline | $500 | $700 |
| Revenue Start Date | Jul 15, 2026 | Jul 26, 2026 |
| Monthly ACV (÷12) | $83.33 | $66.67 |
| Monthly WTD (÷12) | $41.67 | $58.33 |
| July contribution (WTD) | $21.51 (prorated — before the 25th; July has 31 days, 31−15=16 days remaining) | $0 (on/after the 25th) |
| Aug onward | Full $41.67/mo | Full $58.33/mo |

This per-opportunity logic is **summed across all opportunities** to produce the total spread shown in the Revenue tabs. (Reference: Weighted Pipeline Logic Google Sheet, and attached `Weighted_Pipeline_Logic.xlsx`.)

---

## 8. Dropdown / Filter Sourcing by Page

| Page | Dropdown | Source |
|---|---|---|
| Portfolio Revenue, Revenue DataPack | Portfolio Lead | CP & Portfolio Lead Mapped |
| Portfolio Revenue, Revenue DataPack | Client Partner | CP & Portfolio Lead Mapped |
| Portfolio Revenue, Revenue DataPack | Client Name | CP & Portfolio Lead Mapped, using **Client Entity** |
| Portfolio Pipeline | Opportunity Owner | **User** table, mapped via deal's `OwnerId` |
| Portfolio Pipeline | Client Name | CP & Portfolio Lead Mapped, using **Client Entity** |
---