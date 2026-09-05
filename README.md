# RutaUSA remote manifest

This tiny public repo hosts `manifest.json` — remote data for the RutaUSA app
(filing addresses per USCIS form, and room for future data like form-edition
notices). The app fetches the raw file at:

```
https://raw.githubusercontent.com/drfrometa-sketch/rutausa-manifest/main/manifest.json
```

**Why a separate public repo:** the app repo is private (raw URLs from it
can't be read by the app), and filing addresses must be updatable **without
an app release** — the app never hardcodes them.

## How the app uses this file (fail-safe rules)

- On demand, the app fetches this file and caches it for **14 days**.
- If the file is unreachable, stale beyond 14 days, malformed, or has no
  entry matching the user's category → the app shows **NO address** — only a
  link to the official USCIS page. It never falls back to a possibly-wrong
  address.
- Every result screen shows `lastVerifiedDate` and a disclaimer telling the
  user to verify on uscis.gov before mailing.

## Maintenance workflow (do this on a regular schedule)

Verify **all four** official pages (each `addressSets` block and entry names
its source in `officialSourceUrl`):

1. [I-765 Direct Filing Addresses](https://www.uscis.gov/forms/all-forms/direct-filing-addresses-for-form-i-765-application-for-employment-authorization) — the direct category addresses
2. [Non-family lockbox chart](https://www.uscis.gov/uscis-lockbox-filing-locations-chart) — the `NFB` address set
3. [Family-based lockbox chart](https://www.uscis.gov/forms/all-forms/uscis-lockbox-filing-locations-chart-for-certain-family-based-forms) — the `FB` address set
4. [VAWA/T/U filing locations](https://www.uscis.gov/Certain-VAWA-T-U-Filing-Locations) — the `VTU` address set

Then edit `manifest.json` **here on github.com** (pencil icon) — fix anything
that changed, update each checked entry's `lastVerifiedDate` (YYYY-MM-DD),
commit. The app picks it up, no deploy needed. If USCIS announces online
filing for more categories, set `"onlineFilingAvailable": true` on those
entries. `tool/build_manifest.py` is the evidence-gated generator that
produced this file (it aborts unless every address line appears verbatim on
the downloaded official pages and the state groups match a fresh parse).

## Format (`forms.I-765`)

**`addressSets`** — each lockbox chart defined ONCE: `{ "NFB": { "byState":
{ "AZ,CA,MN,OR,PA": {uspsAddress, courierAddress}, ... } } }`. Entries
reference a set instead of duplicating 4 lockbox addresses each.

**`filingAddresses[]`** — matched top-to-bottom; the FIRST entry whose
`categories` contains the user's category AND whose `conditions` all hold
wins. **Order matters:** condition-specific entries must come BEFORE that
category's referral fallback.

| Field | Meaning |
|---|---|
| `categories` | Exact category codes, e.g. `["(c)(8)"]`. `["default"]` = fallback for any unmatched category. |
| `conditions` | `{questionId: requiredAnswer}` — ALL must match the user's answers. Routing questions in the app: `abc_settlement` (Yes/No), `c9_basis` (Family/Employment/VAWA-T-U/NotSure), `c9_receipt_type` (Yes/No/NotSure), `c10_filing` (EOIR-42/I-881/NotSure), `c11_immvi`, `c14_basis` (U/VAWA/General/NotSure), `c7_sact`. "NotSure" matches no condition entry → the user gets the referral fallback (fail-safe). |
| `useAddressSet` | Name of an `addressSets` block — state-routed addresses without duplication. |
| `uspsAddress` / `courierAddress` | Full mailing address, `\n`-separated. If one is missing (e.g. `(c)(24)` courier), that method falls back to the official link automatically. |
| `byReceiptPrefix` | `(c)(26)`: keys like `"EAC,LIN,MCT"` → address pair. |
| `byState` | Inline alternative to `useAddressSet`: keys like `"FL,GA"` → address pair. |
| `referOnly: true` | No address; the app sends the user to `officialSourceUrl`. |
| `onlineFilingAvailable` | Only `true` with uscis.gov/file-online evidence; shows a link to `onlineFilingUrl`. |
| `note` | Optional bilingual `{en, es}` message shown with the result. |
| `lastVerifiedDate` | The date YOU last checked this entry. Shown to the user. |
| `officialSourceUrl` | The official page this entry was verified against. |

## `visa-bulletin.v1.json` — monthly Visa Bulletin charts (auto-refreshed)

Fetched by the app at
`https://raw.githubusercontent.com/drfrometa-sketch/rutausa-manifest/main/visa-bulletin.v1.json`.

**Source (official, machine-fetchable):** USCIS
[Adjustment of Status Filing Charts from the Visa Bulletin](https://www.uscis.gov/green-card/green-card-processes-and-procedures/visa-availability-priority-dates/adjustment-of-status-filing-charts-from-the-visa-bulletin)
— the current month plus an archive back to October 2015. Each month page
republishes the Department of State chart USCIS designated for that month
(Dates for Filing or Final Action Dates) for Family-Sponsored and
Employment-Based categories. `tool/build_visa_bulletin.py` parses those
tables (nothing typed by hand) behind accuracy gates and ABORTS on any
failure, so a broken source page can never publish a bad file.

**Refresh:** `.github/workflows/visa-bulletin.yml` runs the generator on the
16th, 20th and 24th of every month (USCIS posts the next month mid-month)
and commits only when the data changed. Manual run: Actions → "Refresh visa
bulletin data" → Run workflow. No monthly hand-editing needed.

**Shape:** `months[]` sorted ascending, each `{month: "2026-09", label,
uscisUrl, family: {chart, columns[], rows[]}, employment: {...}}`.
`chart` is `datesForFiling` | `finalActionDates` | `mixed` (2020–early 2022
months where USCIS split categories across charts — then each row carries
its own `chart`) | `unspecified` (Oct–Dec 2016 employment: the source page
never names the chart; recorded, not inferred). `columns[]` = chargeability
areas `{code, label}` with the five standard codes `ALL, CHINA, INDIA,
MEXICO, PHILIPPINES` always present (extra columns keep their generated
code and verbatim label). `rows[]` = `{code, label, chart, values{colCode:
"C" | "U" | "YYYY-MM-DD" | null}}`; family codes `F1 F2A F2B F3 F4`,
employment `EB1..EB5` plus `EB3_OTHER_WORKERS`, `EB4_RELIGIOUS_WORKERS`,
`EB5_RURAL/HIGH_UNEMPLOYMENT/INFRASTRUCTURE/REGIONAL_CENTER`.

**Honesty fields:** `anomalies[]` lists every cell that could not be read
as a date (e.g. USCIS's own typo `22DECT98`, Oct 2018; cells reading "Use
Final Action Dates Chart above", Feb 2020) — value `null`, raw text kept.
`gaps[]` lists months the source archive itself omits (`2021-05`).

**App rules (mirror the manifest):** cache with TTL; on any failure show
the official link, never a guessed date; every screen shows the bulletin
month and that only USCIS/DOS decide.

## Data provenance

v1 seeded 2026-07-05; v2 (state charts + routing conditions) 2026-07-06.
Sources and their own last-update dates at generation time: main page
03/03/2026, non-family chart 10/11/2024, family chart 10/11/2024, VAWA/T/U
02/05/2026. Every address line machine-checked **verbatim** against the
downloaded official pages; state groups cross-checked against an independent
parse of each chart (see `tool/build_manifest.py`). TPS/(a)(11)/diplomatic/
ABC/(a)(16) remain `referOnly` by design — their location depends on
country/case facts no static table can promise. `onlineFilingAvailable` is
nowhere set yet — flip per category only after checking
[uscis.gov/file-online](https://www.uscis.gov/file-online).
