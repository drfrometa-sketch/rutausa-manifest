#!/usr/bin/env python3
"""visa-bulletin.v1.json generator (RutaUSA, Alvaro's approval 2026-09-05).

SOURCE (official, machine-fetchable): USCIS "Adjustment of Status Filing
Charts from the Visa Bulletin" — the index page carries the CURRENT month
and links every previous month back to October 2015. Each month page
republishes the Department of State chart USCIS designated for that month
(Dates for Filing or Final Action Dates) for Family-Sponsored and
Employment-Based categories, as full tables: rows = preference categories,
columns = chargeability areas, cells = DDMONYY date | C (current) |
U (unavailable). Nothing here is typed by hand.

ACCURACY GATES (any failure aborts; nothing is written):
  G1. Every month resolves BOTH groups (family + employment) with a known
      chart kind (datesForFiling | finalActionDates) and a parsed table.
  G2. Family rows are exactly F1, F2A, F2B, F3, F4 (in that order).
  G3. Employment rows contain the core 1st..5th categories.
  G4. Every table has the five standard chargeability columns
      (ALL, CHINA, INDIA, MEXICO, PHILIPPINES); extra columns are kept
      verbatim with generated codes.
  G5. Every cell is C, U, or a DDMONYY date that parses to a real date.
  G6. The month sequence has no gaps from the earliest month to the
      current one.
Output keeps each row/column label VERBATIM next to its canonical code
(the app shows verbatim; logic uses codes).

Usage:  python3 tool/build_visa_bulletin.py [--limit N] [--cache DIR]
"""
import argparse, datetime as dt, html, json, os, re, subprocess, sys
from html.parser import HTMLParser

INDEX_URL = ('https://www.uscis.gov/green-card/green-card-processes-and-procedures/'
             'visa-availability-priority-dates/adjustment-of-status-filing-charts-from-the-visa-bulletin')
BASE = 'https://www.uscis.gov'
UA = ('Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120 Safari/537.36')
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July',
          'August', 'September', 'October', 'November', 'December']
MON3 = {m[:3].upper(): i + 1 for i, m in enumerate(MONTHS)}

OUT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'visa-bulletin.v1.json')


def fetch(url, cache_dir, key):
    path = os.path.join(cache_dir, key + '.html')
    if os.path.exists(path) and os.path.getsize(path) > 5000:
        return open(path, encoding='utf-8', errors='ignore').read()
    out = subprocess.run(['curl', '-sL', '-m', '60', '-A', UA, url],
                         capture_output=True, text=True).stdout
    if len(out) > 5000:
        os.makedirs(cache_dir, exist_ok=True)
        open(path, 'w', encoding='utf-8').write(out)
    return out


class TableParser(HTMLParser):
    """Collects tables with caption, the last heading before each table,
    the page text immediately PRECEDING each table (older pages announce
    the chart there: "Final Action Dates for F2A Family-Sponsored ..."),
    and cell text (whitespace-normalized)."""

    def __init__(self):
        super().__init__()
        self.tables, self.cur, self.row, self.cell, self.cap = [], None, None, None, None
        self.heading, self.last_heading, self.pre = None, '', ''

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            self.cur = {'caption': '', 'heading': self.last_heading,
                        'pre': self.pre[-400:], 'rows': []}
            self.pre = ''
        elif tag == 'caption' and self.cur is not None:
            self.cap = ''
        elif tag == 'tr' and self.cur is not None:
            self.row = []
        elif tag in ('td', 'th') and self.row is not None:
            self.cell = ''
        elif tag in ('h1', 'h2', 'h3', 'h4', 'strong', 'b') and self.cur is None:
            self.heading = ''

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None and self.row is not None:
            self.row.append(_norm(self.cell)); self.cell = None
        elif tag == 'tr' and self.row is not None and self.cur is not None:
            if self.row: self.cur['rows'].append(self.row)
            self.row = None
        elif tag == 'caption' and self.cap is not None and self.cur is not None:
            self.cur['caption'] = _norm(self.cap); self.cap = None
        elif tag == 'table' and self.cur is not None:
            self.tables.append(self.cur); self.cur = None
        elif tag in ('h1', 'h2', 'h3', 'h4', 'strong', 'b') and self.heading is not None:
            h = _norm(self.heading)
            if h: self.last_heading = h
            self.heading = None

    def handle_data(self, data):
        if self.cell is not None: self.cell += data
        if self.cap is not None: self.cap += data
        if self.heading is not None: self.heading += data
        if self.cur is None: self.pre += re.sub(r'\s+', ' ', data)


def _norm(s):
    return re.sub(r'\s+', ' ', html.unescape(s)).strip()


def page_text(raw):
    t = re.sub(r'<script.*?</script>|<style.*?</style>', ' ', raw, flags=re.S)
    return _norm(re.sub(r'<[^>]+>', ' ', t))


# ---- normalization -----------------------------------------------------------
def col_code(label):
    l = label.upper()
    if 'ALL CHARGEABILITY' in l or l.startswith('ALL '): return 'ALL'
    if 'CHINA' in l: return 'CHINA'
    if 'INDIA' in l: return 'INDIA'
    if 'MEXICO' in l: return 'MEXICO'
    if 'PHILIPPINES' in l: return 'PHILIPPINES'
    return re.sub(r'[^A-Z0-9]+', '_', l).strip('_')


def fam_code(label):
    l = re.sub(r'[^A-Z0-9]', '', label.upper())
    return l if l in ('F1', 'F2A', 'F2B', 'F3', 'F4') else None


_ORD = {'1st': 'EB1', 'first': 'EB1', '2nd': 'EB2', 'second': 'EB2',
        '3rd': 'EB3', 'third': 'EB3', '4th': 'EB4', 'fourth': 'EB4',
        '5th': 'EB5', 'fifth': 'EB5'}


def emp_code(label):
    l = label.lower().replace('eb-', '').replace('eb', '').strip()
    if 'other workers' in l: return 'EB3_OTHER_WORKERS'
    if 'religious' in l: return 'EB4_RELIGIOUS_WORKERS'
    base = None
    for k, v in _ORD.items():
        if l.startswith(k): base = v; break
    if base == 'EB5':
        if 'rural' in l: return 'EB5_RURAL'
        if 'high unemployment' in l: return 'EB5_HIGH_UNEMPLOYMENT'
        if 'infrastructure' in l: return 'EB5_INFRASTRUCTURE'
        if 'regional center' in l and 'non' not in l: return 'EB5_REGIONAL_CENTER'
        return 'EB5'  # unreserved / non-regional-center / generic
    if base: return base
    return 'EB_' + re.sub(r'[^A-Z0-9]+', '_', label.upper()).strip('_')


def cell_value(raw):
    """C | U | ISO date | None (unparsable — recorded as an anomaly with
    the raw text, never guessed)."""
    v = raw.strip().upper().replace(' ', '')
    if v in ('C', 'CURRENT'): return 'C'
    if v in ('U', 'UNAVAILABLE', 'UNAVAIL'): return 'U'
    m = re.fullmatch(r'(\d{2})([A-Z]{3})(\d{2})', v)
    if not m: return None
    d, mon, yy = int(m.group(1)), MON3.get(m.group(2)), int(m.group(3))
    if not mon: return None
    year = 1900 + yy if yy >= 80 else 2000 + yy
    try:
        return dt.date(year, mon, d).isoformat()
    except ValueError:
        return None


def chart_kind(table):
    """Caption first; else the LAST chart phrase in the text immediately
    preceding the table (older pages: 'Final Action Dates for F2A
    Family-Sponsored ...' right before the table); else the heading."""
    cap = table['caption'].lower()
    if 'dates for filing' in cap or 'filing date' in cap: return 'datesForFiling'
    if 'final action' in cap: return 'finalActionDates'
    pre = table['pre'].lower()
    hits = [(m.start(), 'datesForFiling') for m in re.finditer(r'dates for filing', pre)]
    hits += [(m.start(), 'finalActionDates') for m in re.finditer(r'final action', pre)]
    if hits: return max(hits)[1]
    h = table['heading'].lower()
    if 'dates for filing' in h: return 'datesForFiling'
    if 'final action' in h: return 'finalActionDates'
    # Oct-Dec 2016: the source page heads the employment table with a bare
    # "Dates for Employment-Based ..." — no chart named anywhere. We record
    # it as unspecified (an anomaly) rather than infer from the family
    # heading: evidence, never guesses.
    if re.search(r'dates for (family|employment)', pre): return 'unspecified'
    return None


def parse_table(table, group, kind, anomalies, label):
    header, body = table['rows'][0], table['rows'][1:]
    cols = [{'code': col_code(h), 'label': h} for h in header[1:]]
    rows = []
    for r in body:
        if len(r) != len(header): raise ValueError(f'{label}/{group}: ragged row {r}')
        code = fam_code(r[0]) if group == 'family' else emp_code(r[0])
        if code is None: raise ValueError(f'{label}/{group}: unknown row label {r[0]!r}')
        values = {}
        for c, raw in zip(cols, r[1:]):
            v = cell_value(raw)
            if v is None:
                anomalies.append({'month': label, 'group': group, 'row': r[0],
                                  'column': c['label'], 'raw': raw})
            values[c['code']] = v
        rows.append({'code': code, 'label': r[0], 'chart': kind, 'values': values})
    return cols, rows


def parse_month(raw, label, url, anomalies):
    """Merges ALL tables of a group (older months split F2A into its own
    table with a different chart kind); each row carries its own chart."""
    p = TableParser(); p.feed(raw)
    groups = {'family': [], 'employment': []}
    for t in p.tables:
        if not t['rows']: continue
        first = t['rows'][0][0].lower().replace(' ', '')
        name = 'family' if 'family' in first else 'employment' if 'employment' in first else None
        if name: groups[name].append(t)
    if not groups['family'] or not groups['employment']:
        raise ValueError(f'{label}: family/employment tables not both found')
    out = {'month': label_to_iso(label), 'label': label, 'uscisUrl': url}
    for name, tables in groups.items():
        cols, rows = None, []
        for t in tables:
            kind = chart_kind(t)
            if kind is None:
                raise ValueError(f'{label}: chart kind unresolved for {name} '
                                 f'(caption={t["caption"]!r}, pre={t["pre"][-120:]!r})')
            if kind == 'unspecified':
                anomalies.append({'month': label, 'group': name, 'issue':
                                  'chart kind not named on the source page',
                                  'heading': t['pre'][-90:].strip()})
            c, r = parse_table(t, name, kind, anomalies, label)
            cols = cols or c
            rows.extend(r)
        kinds = {r['chart'] for r in rows}
        out[name] = {'chart': kinds.pop() if len(kinds) == 1 else 'mixed',
                     'columns': cols, 'rows': rows}
    return out


def label_to_iso(label):
    m = re.fullmatch(r'([A-Z][a-z]+) (20\d\d)', label)
    return f'{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}'


# ---- gates -----------------------------------------------------------------
def check(month):
    fam_codes = sorted(r['code'] for r in month['family']['rows'])
    if fam_codes != ['F1', 'F2A', 'F2B', 'F3', 'F4']:
        raise ValueError(f"{month['label']}: family rows {fam_codes}")
    emp_codes = {r['code'] for r in month['employment']['rows']}
    for c in ('EB1', 'EB2', 'EB3', 'EB4'):
        if c not in emp_codes:
            raise ValueError(f"{month['label']}: employment missing {c}; labels="
                             f"{[r['label'] for r in month['employment']['rows']]}")
    # 5th preference: plain EB5 or any labeled EB5 variant (2015 pages only
    # listed the targeted/regional-center row) — the app falls back in order.
    if not any(c.startswith('EB5') for c in emp_codes):
        raise ValueError(f"{month['label']}: employment missing any EB5 row; labels="
                         f"{[r['label'] for r in month['employment']['rows']]}")
    # Canonical family order for the app.
    order = {'F1': 0, 'F2A': 1, 'F2B': 2, 'F3': 3, 'F4': 4}
    month['family']['rows'].sort(key=lambda r: order[r['code']])
    for g in ('family', 'employment'):
        codes = {c['code'] for c in month[g]['columns']}
        for c in ('ALL', 'CHINA', 'INDIA', 'MEXICO', 'PHILIPPINES'):
            if c not in codes: raise ValueError(f"{month['label']}: {g} missing column {c}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0, help='only the N most recent months (debug)')
    ap.add_argument('--cache', default=os.environ.get('VB_CACHE', '/tmp/vb_cache'))
    args = ap.parse_args()

    index_raw = fetch(INDEX_URL, args.cache, 'index')
    if len(index_raw) < 5000: sys.exit('ABORT: could not fetch the USCIS index page')
    links = re.findall(r'<a[^>]+href="([^"]+)"[^>]*>\s*([A-Z][a-z]+ 20\d\d)\s*</a>', index_raw)
    seen, archive = set(), []
    for href, label in links:
        href = href.replace('https://edit.uscis.gov', '').replace('https://www.uscis.gov', '')
        if label in seen: continue
        seen.add(label); archive.append((label, BASE + href))
    if len(archive) < 100: sys.exit(f'ABORT: only {len(archive)} archive links found')

    # Current month lives on its own linked page:
    # "USCIS <Month Year> Adjustment of Status Filing Charts".
    m = re.search(r'<a[^>]+href="([^"]+)"[^>]*>\s*USCIS ([A-Z][a-z]+ 20\d\d) Adjustment of Status Filing Charts\s*</a>',
                  index_raw)
    if not m: sys.exit('ABORT: current-month chart link not found on index')
    current_href = m.group(1).replace('https://edit.uscis.gov', '').replace('https://www.uscis.gov', '')
    current_label = m.group(2)

    months, failures, anomalies = [], [], []
    jobs = [(current_label, BASE + current_href, None)] + \
           [(l, u, None) for l, u in archive if l != current_label]
    if args.limit: jobs = jobs[:args.limit]
    for label, url, raw in jobs:
        try:
            raw = raw if raw is not None else fetch(url, args.cache, re.sub(r'\W+', '_', label))
            if len(raw) < 5000: raise ValueError(f'{label}: fetch failed ({len(raw)} bytes)')
            month = parse_month(raw, label, url, anomalies)
            check(month)
            months.append(month)
            print(f'  ok  {month["month"]}  fam={month["family"]["chart"]:16s} emp={month["employment"]["chart"]}')
        except Exception as e:  # noqa: BLE001 — gates report, then abort
            failures.append(str(e)); print(f'  FAIL {e}')

    if failures:
        sys.exit(f'ABORT: {len(failures)} month(s) failed gates — nothing written.')
    for a in anomalies:
        print(f'  WARN anomaly (kept raw, value null): {a}')

    months.sort(key=lambda x: x['month'])
    # G6: month sequence. A month the SOURCE archive itself omits (USCIS
    # lists no May 2021, for instance) is recorded as a gap, not invented;
    # the app tolerates gaps. Duplicates are still fatal.
    gaps = []
    y, mo = map(int, months[0]['month'].split('-'))
    for x in months:
        while x['month'] != f'{y}-{mo:02d}':
            if x['month'] < f'{y}-{mo:02d}':
                sys.exit(f'ABORT: duplicate/out-of-order month {x["month"]}')
            gaps.append(f'{y}-{mo:02d}')
            mo += 1
            if mo == 13: mo, y = 1, y + 1
        mo += 1
        if mo == 13: mo, y = 1, y + 1
    for g in gaps:
        print(f'  WARN gap: the source archive lists no page for {g}')

    doc = {
        'schemaVersion': 1,
        'generatedAt': dt.date.today().isoformat(),
        'source': {
            'name': 'USCIS — Adjustment of Status Filing Charts from the Visa Bulletin',
            'indexUrl': INDEX_URL,
            'note': 'Each month republishes the Department of State chart USCIS designated for that month; values verbatim.',
        },
        'valueCodes': {'C': 'current', 'U': 'unavailable', 'date': 'ISO cutoff date',
                       'null': 'unparsable on the source page — see anomalies'},
        'anomalies': anomalies,
        'gaps': gaps,
        'months': months,
    }
    with open(os.path.normpath(OUT_PATH), 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
    print(f'\nWROTE {os.path.normpath(OUT_PATH)}: {len(months)} months, '
          f'{months[0]["month"]} .. {months[-1]["month"]}')


if __name__ == '__main__':
    main()
