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

1. Open the official page:
   [Direct Filing Addresses for Form I-765](https://www.uscis.gov/forms/all-forms/direct-filing-addresses-for-form-i-765-application-for-employment-authorization)
2. Compare every address in `manifest.json` against the page.
3. Edit `manifest.json` **here on github.com** (pencil icon) — fix anything
   that changed, and update each checked entry's `lastVerifiedDate`
   (YYYY-MM-DD). Commit. Done — the app picks it up, no deploy needed.
4. If USCIS announces online filing for more categories, set
   `"onlineFilingAvailable": true` on those entries (see below).

## Entry format (`forms.I-765.filingAddresses[]`)

| Field | Meaning |
|---|---|
| `categories` | Exact category codes this entry covers, e.g. `["(c)(8)"]`. `["default"]` = fallback for any unmatched category. |
| `uspsAddress` / `courierAddress` | Full mailing address, `\n`-separated lines. USPS vs FedEx/UPS/DHL differ — always fill both. |
| `referOnly: true` | No address is shown; the app sends the user to `officialSourceUrl` (used when the address depends on state/country/case details). |
| `abcMember` | `(c)(8)` only: `true` = ABC class member (Notice 5 letter), `false` = regular asylum applicant. |
| `byReceiptPrefix` | `(c)(26)`: keys like `"EAC,LIN,MCT"` → address pair, routed by the H-1B receipt-number prefix. |
| `byState` | Optional: keys like `"FL,GA,TX"` → address pair, routed by the user's state of residence. |
| `onlineFilingAvailable` | Set `true` only when uscis.gov confirms online filing for the category; the app then shows a link to `onlineFilingUrl`. |
| `note` | Optional bilingual `{en, es}` warning shown with the address. |
| `lastVerifiedDate` | The date YOU last checked this entry against the official page. Shown to the user. |
| `officialSourceUrl` | The official page this entry was verified against. |

## Seed data provenance

Seeded 2026-07-05 from the official USCIS page (page's own "Last
Reviewed/Updated: 03/03/2026"). Every address line was machine-checked to
appear **verbatim** on the downloaded official page before committing.
Categories whose address depends on state/country/case details are
deliberately `referOnly` (no address is safer than a wrong address).
`onlineFilingAvailable` is nowhere set yet — flip it per category only after
checking [uscis.gov/file-online](https://www.uscis.gov/file-online).
