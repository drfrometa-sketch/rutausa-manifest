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
