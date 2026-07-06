#!/usr/bin/env python3
"""rutausa-manifest v2 generator — Group 1/2/3 expansion.

ACCURACY GATES (any failure aborts, nothing is written):
  G1. Every address line seeded below must appear VERBATIM (whitespace/
      dash/quote-normalized) in its own page's evidence text.
  G2. Each chart page is independently PARSED (state names → lockbox blocks);
      the hand-written state groups below must EXACTLY equal the parse.
  G3. State-code sanity: no code appears twice within one chart; all codes
      are real; coverage counts reported.
"""
import json, re, sys, os, collections

SCRATCH = '/private/tmp/claude-501/-Users-afrometa-Documents-Claude/f7e1c41d-f339-4661-abf0-4e4205bd3891/scratchpad'
OUT_DIR = os.path.expanduser('~/Documents/rutausa-manifest')

def norm(s):
    s = s.replace('’', "'").replace('‘', "'")
    s = s.replace('“', '"').replace('”', '"')
    s = s.replace('–', '-').replace('—', '-')
    return re.sub(r'\s+', ' ', s).strip()

EV = {}  # page key -> normalized full text
for key, fname in [('main', 'i765_where_to_file.txt'),
                   ('nfb', 'nonfam_chart.txt'),
                   ('fb', 'fam_chart.txt'),
                   ('vtu', 'vawa_page.txt')]:
    EV[key] = norm(open(f'{SCRATCH}/{fname}').read())

FAILS = []
def verified(page, addr):
    for line in addr.split('\n'):
        if norm(line) not in EV[page]:
            FAILS.append(f'[{page}] address line not on page: {line!r}')
    return addr

# ---- state-name → USPS code (with the pages' naming variants) -------------
NAME2CODE = {
 'Alabama':'AL','Alaska':'AK','Arizona':'AZ','Arkansas':'AR','California':'CA',
 'Colorado':'CO','Connecticut':'CT','Delaware':'DE','Florida':'FL','Georgia':'GA',
 'Hawaii':'HI','Idaho':'ID','Illinois':'IL','Indiana':'IN','Iowa':'IA',
 'Kansas':'KS','Kentucky':'KY','Louisiana':'LA','Maine':'ME','Maryland':'MD',
 'Massachusetts':'MA','Michigan':'MI','Minnesota':'MN','Mississippi':'MS',
 'Missouri':'MO','Montana':'MT','Nebraska':'NE','Nevada':'NV',
 'New Hampshire':'NH','New Jersey':'NJ','New Mexico':'NM','New York':'NY',
 'North Carolina':'NC','North Dakota':'ND','Ohio':'OH','Oklahoma':'OK',
 'Oregon':'OR','Pennsylvania':'PA','Rhode Island':'RI','South Carolina':'SC',
 'South Dakota':'SD','Tennessee':'TN','Texas':'TX','Utah':'UT','Vermont':'VT',
 'Virginia':'VA','Washington':'WA','West Virginia':'WV','Wisconsin':'WI',
 'Wyoming':'WY',
 'District of Columbia':'DC','Washington D.C.':'DC',
 'Puerto Rico':'PR','Guam':'GU','U.S. Virgin Islands':'VI',
 'American Samoa':'AS',
 'Northern Mariana Islands':'MP',
 'Commonwealth of the Northern Mariana Islands':'MP',
 'Commonwealth of Northern Mariana Islands':'MP',
 'Micronesia':'FM','Palau':'PW',
 'Armed Forces - America':'AA','Armed Forces - Europe':'AE',
 'Armed Forces - Pacific':'AP',
}
# longest names first so e.g. 'Washington D.C.' wins over 'Washington'
NAMES_BY_LEN = sorted(NAME2CODE, key=len, reverse=True)

def parse_chart(page):
    """Parse a chart page: ordered list of (lockbox-name, [state codes])."""
    t = EV[page]
    start = t.find('Mail your form to:')
    end = t.find('Last Reviewed/Updated')
    seg = t[start + len('Mail your form to:'):end]
    # cut the trailing E-Notification paragraph if present
    en = seg.find('E-Notification')
    if en >= 0: seg = seg[:en]
    tokens = []  # ('lockbox', name) / ('state', code)
    i = 0
    while i < len(seg):
        m = re.match(r'USCIS (\w+) Lockbox', seg[i:])
        if m:
            tokens.append(('lockbox', m.group(1)))
            # skip past this lockbox's address block: ends at the next state
            # name or next 'USCIS X Lockbox'
            i += m.end()
            continue
        for name in NAMES_BY_LEN:
            if seg[i:i + len(name)] == name:
                # guard: 'Washington' must not match inside 'Washington D.C.'
                tokens.append(('state', NAME2CODE[name]))
                i += len(name)
                break
        else:
            i += 1
    groups = []
    pend = []
    for kind, v in tokens:
        if kind == 'state':
            if v not in pend: pend.append(v)  # address lines can echo none
        else:
            groups.append((v, pend)); pend = []
    return groups

def check_groups(page, declared):
    """G2: declared {lockbox: [codes]} must equal the page parse exactly."""
    parsed = parse_chart(page)
    pd = {name: codes for name, codes in parsed}
    if set(pd) != set(declared):
        FAILS.append(f'[{page}] lockbox set mismatch: page {sorted(pd)} vs declared {sorted(declared)}')
        return
    for name, codes in declared.items():
        if sorted(pd[name]) != sorted(codes):
            missing = set(pd[name]) - set(codes)
            extra = set(codes) - set(pd[name])
            FAILS.append(f'[{page}] {name}: missing={sorted(missing)} extra={sorted(extra)}')
    # G3: no duplicates across the chart
    allc = [c for cs in declared.values() for c in cs]
    dups = [c for c, n in collections.Counter(allc).items() if n > 1]
    if dups: FAILS.append(f'[{page}] duplicate state codes: {dups}')
    print(f'  {page}: {len(allc)} states/territories across {len(declared)} lockboxes ✓')

U = 'https://www.uscis.gov'
MAIN = U + '/forms/all-forms/direct-filing-addresses-for-form-i-765-application-for-employment-authorization'
NONFAM = U + '/uscis-lockbox-filing-locations-chart'
FAM = U + '/forms/all-forms/uscis-lockbox-filing-locations-chart-for-certain-family-based-forms'
VAWA = U + '/Certain-VAWA-T-U-Filing-Locations'
TPS = U + '/humanitarian/temporary-protected-status'
ABC = U + '/humanitarian/refugees-and-asylum/asylum/american-baptist-churches-v-thornburgh-abc-settlement-agreement'
VERIFIED = '2026-07-06'
def bi(en, es): return collections.OrderedDict([("en", en), ("es", es)])

# ============ ADDRESS SETS (each lockbox defined ONCE) ======================
NFB_GROUPS = {
 'Phoenix': ['AZ','CA','MN','OR','PA'],
 'Elgin':   ['CT','DC','ME','MD','MA','NH','NJ','NY','RI','VT','VA'],
 'Chicago': ['IL','IN','IA','MI','MO','OH','WA','WV','WI'],
 'Dallas':  ['AL','AK','AS','AR','AA','AE','AP','CO','DE','FL','GA','GU','HI',
             'ID','KS','KY','LA','FM','MS','MT','NE','NV','NM','NC','ND','MP',
             'PW','PR','SC','SD','OK','TN','TX','VI','UT','WY'],
}
FB_GROUPS = {
 'Dallas':  ['TX'],
 'Elgin':   ['DE','GA','IN','IA','KS','MD','MI','MS','MO','NE','NY','NC','ND',
             'PA','SD','VA','WV','WI'],
 'Phoenix': ['AL','AK','AZ','AR','CO','HI','ID','KY','LA','MT','NV','NM','OK',
             'OR','TN','UT','WA','WY'],
 'Chicago': ['CA','MP','CT','DC','FL','GU','IL','ME','MA','MN','NH','NJ','OH',
             'PR','RI','SC','VI','VT'],
}
VTU_GROUPS = {
 'Elgin':   ['FL'],
 'Dallas':  ['AL','GA','KY','LA','MS','TN','TX'],
 'Phoenix': ['AS','AA','AE','AP','AZ','AR','CA','CO','MP','GU','HI','ID','IA',
             'KS','FM','MN','MO','MT','NE','NV','NM','ND','OK','OR','PW','PR',
             'SD','VI','UT','WA','WY'],
 'Chicago': ['AK','CT','DC','DE','IL','IN','ME','MD','MA','MI','NH','NJ','NY',
             'NC','OH','PA','RI','SC','VT','VA','WV','WI'],
}
print('G2/G3 chart parse cross-checks:')
check_groups('nfb', NFB_GROUPS)
check_groups('fb', FB_GROUPS)
check_groups('vtu', VTU_GROUPS)

def key(codes): return ','.join(codes)

ADDRESS_SETS = collections.OrderedDict([
 ('NFB', collections.OrderedDict([
   ('officialSourceUrl', NONFAM),
   ('sourcePageLastUpdated', '2024-10-11'),
   ('byState', collections.OrderedDict([
     (key(NFB_GROUPS['Phoenix']), {
       'uspsAddress': verified('nfb', 'USCIS\nAttn: NFB\nP.O. Box 21281\nPhoenix, AZ 85036-1281'),
       'courierAddress': verified('nfb', 'USCIS\nAttn: NFB (Box 21281)\n2108 E. Elliot Rd.\nTempe, AZ 85284-1806')}),
     (key(NFB_GROUPS['Elgin']), {
       'uspsAddress': verified('nfb', 'USCIS\nAttn: NFB\nP.O. Box 4115\nCarol Stream, IL  60197-4115'),
       'courierAddress': verified('nfb', 'USCIS\nAttn: NFB (Box 4115)\n2500 Westfield Drive\nElgin, IL 60124-7836')}),
     (key(NFB_GROUPS['Chicago']), {
       'uspsAddress': verified('nfb', 'USCIS\nAttn: NFB\nP.O. Box 805371\nChicago, IL 60680-5371'),
       'courierAddress': verified('nfb', 'USCIS\nAttn: NFB (Box 805371)\n131 S. Dearborn St. - 3rd Floor\nChicago, IL 60603-5517')}),
     (key(NFB_GROUPS['Dallas']), {
       'uspsAddress': verified('nfb', 'USCIS\nAttn: NFB\nP.O. Box 660867\nDallas, TX 75266-0867'),
       'courierAddress': verified('nfb', 'USCIS\nAttn: NFB (Box 660867)\n2501 S. State Hwy. 121 Business\nSuite 400\nLewisville, TX 75067-8003')}),
   ])),
 ])),
 ('FB', collections.OrderedDict([
   ('officialSourceUrl', FAM),
   ('sourcePageLastUpdated', '2024-10-11'),
   ('byState', collections.OrderedDict([
     (key(FB_GROUPS['Dallas']), {
       'uspsAddress': verified('fb', 'USCIS\nAttn: AOS\nP.O. Box 650288\nDallas, TX 75265-0288'),
       'courierAddress': verified('fb', 'USCIS\nAttn: AOS (Box 650288)\n2501 S. State Hwy. 121 Business\nSuite 400\nLewisville, TX 75067-8003')}),
     (key(FB_GROUPS['Elgin']), {
       'uspsAddress': verified('fb', 'USCIS\nAttn: AOS\nP.O. Box 4109\nCarol Stream, IL 60197-4109'),
       'courierAddress': verified('fb', 'USCIS\nAttn: AOS (Box 4109)\n2500 Westfield Drive\nElgin, IL 60124-7836')}),
     (key(FB_GROUPS['Phoenix']), {
       'uspsAddress': verified('fb', 'USCIS\nAttn: AOS\nP.O. Box 20500\nPhoenix, AZ 85036-0500'),
       'courierAddress': verified('fb', 'USCIS\nAttn: AOS (Box 20500)\n2108 E. Elliot Rd.\nTempe, AZ 85284-1806')}),
     (key(FB_GROUPS['Chicago']), {
       'uspsAddress': verified('fb', 'USCIS\nAttn: AOS\nP.O. Box 805887\nChicago, IL 60680'),
       'courierAddress': verified('fb', 'USCIS\nAttn: AOS (Box 805887)\n131 S. Dearborn St., 3rd Floor\nChicago, IL 60603-5517')}),
   ])),
 ])),
 ('VTU', collections.OrderedDict([
   ('officialSourceUrl', VAWA),
   ('sourcePageLastUpdated', '2026-02-05'),
   ('byState', collections.OrderedDict([
     (key(VTU_GROUPS['Elgin']), {
       'uspsAddress': verified('vtu', 'USCIS\nAttn: 1367\nP.O. Box 4205\nCarol Stream, IL 60197-4205'),
       'courierAddress': verified('vtu', 'USCIS\nAttn: 1367 (Box 4205)\n2500 Westfield Drive\nElgin, IL 60124-7836')}),
     (key(VTU_GROUPS['Dallas']), {
       'uspsAddress': verified('vtu', 'USCIS\nAttn: 1367\nP.O. Box 650745\nDallas, TX 75265-0745'),
       'courierAddress': verified('vtu', 'USCIS\nAttn: 1367 (Box 650745)\n2501 S. State Hwy. 121 Business\nSuite 400\nLewisville, TX 75067-8003')}),
     (key(VTU_GROUPS['Phoenix']), {
       'uspsAddress': verified('vtu', 'USCIS\nAttn: 1367\nP.O. Box 20020\nPhoenix, AZ 85036-0020'),
       'courierAddress': verified('vtu', 'USCIS\nAttn: 1367 (Box 20020)\n2108 E. Elliot Rd.\nTempe, AZ 85284-1806')}),
     (key(VTU_GROUPS['Chicago']), {
       'uspsAddress': verified('vtu', 'USCIS\nAttn: 1367\nP.O. Box 8075\nChicago, IL 60680-8075'),
       'courierAddress': verified('vtu', 'USCIS\nAttn: 1367 (Box 8075)\n131 S. Dearborn St. - 3rd Floor\nChicago, IL 60603-5517')}),
   ])),
 ])),
])

# ============ ENTRIES =======================================================
# Matching: first entry whose categories contain the user's category AND all
# `conditions` (questionId -> required answer) hold. ORDER MATTERS: put
# condition-specific entries BEFORE the category's referral fallback.
def entry(cats, **kw):
    e = collections.OrderedDict()
    e['categories'] = cats
    for k in ('conditions', 'useAddressSet', 'byReceiptPrefix', 'uspsAddress',
              'courierAddress', 'referOnly', 'note', 'onlineFilingAvailable'):
        if k in kw and kw[k] is not None: e[k] = kw[k]
    e['lastVerifiedDate'] = VERIFIED
    e['officialSourceUrl'] = kw.get('officialSourceUrl', MAIN)
    return e

STATE_CHART_NOTE = bi(
  'This address was determined from your category and the state where you live, following the official USCIS lockbox chart.',
  'Esta dirección se determinó según su categoría y el estado donde vive, siguiendo la tabla oficial de lockbox de USCIS.')
NO_I485_ENVELOPE_NOTE = bi(
  'Do not mail this Form I-765 in the same envelope as a Form I-485.',
  'No envíe este Formulario I-765 en el mismo sobre que un Formulario I-485.')
K1_NOTE = bi(
  'This work permit will only be valid for the 90-day K-1 admission period. After you marry, you may file for a new one when you apply for permanent residence.',
  'Este permiso de trabajo solo será válido durante el período de admisión K-1 de 90 días. Después de casarse, puede solicitar uno nuevo cuando pida la residencia permanente.')
IMMVI_NOTE = bi(
  'Write "IMMVI" at the top of the form before mailing. Do not submit Form I-765 together with Form I-131.',
  'Escriba "IMMVI" en la parte de arriba del formulario antes de enviarlo. No envíe el Formulario I-765 junto con el Formulario I-131.')
DALLAS_C08_USPS = 'USCIS\nAttn: I-765 C08\nP.O. Box 650888\nDallas, TX 75265-0888'
DALLAS_C08_COURIER = 'USCIS\nAttn: I-765 C08 (Box 650888)\n2501 S. State Hwy. 121 Business\nSuite 400\nLewisville, TX 75067-8003'

entries = [
 # ---------- direct, category-determined (from batch 1 of the manifest) ----
 entry(['(c)(8)'], conditions={'abc_settlement': 'No'},
   uspsAddress=verified('main', DALLAS_C08_USPS),
   courierAddress=verified('main', DALLAS_C08_COURIER),
   note=bi('Important: asylum applicants may not submit Form I-765 until Form I-589 has been pending at least 150 days. USCIS rejects earlier filings as premature.',
           'Importante: los solicitantes de asilo no pueden enviar el Formulario I-765 hasta que su Formulario I-589 lleve al menos 150 días pendiente. USCIS rechaza como prematuras las solicitudes enviadas antes.')),
 entry(['(c)(8)'], conditions={'abc_settlement': 'Yes'}, referOnly=True,
   note=bi('As an ABC class member you must follow the special filing instructions in your "Notice 5" letter and mail your forms to the location that letter indicates.',
           'Como miembro del grupo ABC, debe seguir las instrucciones especiales de su carta "Notice 5" y enviar sus formularios a la dirección que indica esa carta.'),
   officialSourceUrl=ABC),
 entry(['(c)(3)(A)', '(c)(3)(B)', '(c)(3)(C)', '(c)(3)(ii)', '(c)(3)(iii)'],
   uspsAddress=verified('main', 'USCIS\nAttn: I-765 C03\nP.O. Box 805373\nChicago, IL 60680-5374'),
   courierAddress=verified('main', 'USCIS\nAttn: I-765 C03 (Box 805373)\n131 South Dearborn - 3rd Floor\nChicago, IL 60603-5517'),
   note=bi('This address applies when filing Form I-765 by itself (not together with Form I-907 premium processing).',
           'Esta dirección aplica cuando presenta el Formulario I-765 solo (no junto con el Formulario I-907 de procesamiento premium).')),
 entry(['(c)(26)'], byReceiptPrefix=collections.OrderedDict([
     ('EAC,LIN,MCT', {
       'uspsAddress': verified('main', 'USCIS\nAttn: H4\nP.O. Box 660921\nDallas, TX 75266-0921'),
       'courierAddress': verified('main', 'USCIS\nAttn: H4 (Box 660921)\n2501 S. State Hwy. 121 Business\nSuite 400\nLewisville, TX 75067-8003')}),
     ('WAC,SRC,IOE', {
       'uspsAddress': verified('main', 'USCIS\nAttn: H4\nP.O. Box 20400\nPhoenix, AZ 85036-0400'),
       'courierAddress': verified('main', 'USCIS\nAttn: H4 (Box 20400)\n2108 E. Elliot Rd.\nTempe, AZ 85284-1806')}),
   ]),
   note=bi("The filing address depends on the first three letters of the receipt number on your H-1B spouse's most recent Form I-797 for Form I-129.",
           'La dirección depende de las primeras tres letras del número de recibo del Formulario I-797 más reciente (para el Formulario I-129) de su cónyuge H-1B.')),
 entry(['(a)(2)', '(a)(14)', '(a)(15)'],
   uspsAddress=verified('main', 'USCIS\nAttn: V & L\nP.O. Box 7219\nChicago, IL 60680-7219'),
   courierAddress=verified('main', 'USCIS\nAttn: V & L (Box 7219)\n131 South Dearborn-3rd Floor\nChicago, IL 60603-5517')),
 entry(['(c)(22)'],
   uspsAddress=verified('main', 'USCIS\nAttn: AOS\nP.O. Box 805887\nChicago, IL 60680'),
   courierAddress=verified('main', 'USCIS\nAttn: AOS (Box 805887)\n131 South Dearborn-3rd Floor\nChicago, IL 60603-5517')),
 entry(['(c)(37)'],
   uspsAddress=verified('main', 'USCIS\nAttn: I-765 C37\nP.O. Box 650455\nDallas, TX 75265-0455'),
   courierAddress=verified('main', 'USCIS\nAttn: I-765 C37 (Box 650455)\n2501 S. State Highway 121 Business Suite 400\nLewisville, TX 75067-8003'),
   note=bi('This address is for renewal or replacement only; the initial filing period ended Aug. 17, 2020.',
           'Esta dirección es solo para renovación o reemplazo; el plazo para la solicitud inicial terminó el 17 de agosto de 2020.')),
 # ---------- GROUP 3 small wins --------------------------------------------
 entry(['(c)(24)'],  # official page's courier line is malformed → USPS only;
   # a courier request automatically falls back to the official link.
   uspsAddress=verified('main', 'USCIS\nAttn: V & L\nP.O. Box 7219\nChicago, IL 60680-7219'),
   note=bi('For FedEx/UPS/DHL deliveries, confirm the courier address on the official USCIS page.',
           'Para envíos por FedEx/UPS/DHL, confirme la dirección de mensajería en la página oficial de USCIS.')),
 entry(['(c)(7)'], conditions={'c7_sact': 'Yes'},
   uspsAddress=verified('main', 'USLO to NATO/HQ SACT\n7857 Blandy Rd. Suite 200\nNorfolk, VA 23551-2491'),
   courierAddress=verified('main', 'USLO to NATO/HQ SACT\n7857 Blandy Rd. Suite 200\nNorfolk, VA 23551-2491'),
   note=bi('Submit your complete package, including Form I-566, to this address.',
           'Envíe su paquete completo, incluido el Formulario I-566, a esta dirección.')),
 entry(['(c)(7)'], referOnly=True,
   note=bi("Dependents of NATO personnel stationed outside NATO/HQ SACT submit the package through the defense attaché's office at the NATO member's embassy. See the official page for the exact process.",
           'Los dependientes de personal de NATO asignado fuera de NATO/HQ SACT presentan el paquete a través de la oficina del agregado de defensa de la embajada del país miembro. Vea el proceso exacto en la página oficial.')),
 # ---------- GROUP 2: (c)(11) IMMVI split ----------------------------------
 entry(['(c)(11)'], conditions={'c11_immvi': 'Yes'},
   uspsAddress=verified('main', 'USCIS\nAttn: AOS\nP.O. Box 805887\nChicago, IL 60680'),
   courierAddress=verified('main', 'USCIS\nAttn: AOS (Box 805887)\n131 South Dearborn-3rd Floor\nChicago, IL 60603-5517'),
   note=IMMVI_NOTE),
 entry(['(c)(11)'], conditions={'c11_immvi': 'No'}, useAddressSet='FB',
   note=STATE_CHART_NOTE, officialSourceUrl=FAM),
 # ---------- GROUP 2: (c)(9) basis split -----------------------------------
 entry(['(c)(9)'], conditions={'c9_basis': 'Employment'}, useAddressSet='NFB',
   note=STATE_CHART_NOTE, officialSourceUrl=NONFAM),
 entry(['(c)(9)'], conditions={'c9_basis': 'Family', 'c9_receipt_type': 'Yes'},
   useAddressSet='FB', note=STATE_CHART_NOTE, officialSourceUrl=FAM),
 entry(['(c)(9)'], conditions={'c9_basis': 'VAWA-T-U'}, useAddressSet='VTU',
   note=STATE_CHART_NOTE, officialSourceUrl=VAWA),
 # ---------- GROUP 2: (c)(10) filing split ---------------------------------
 entry(['(c)(10)'], conditions={'c10_filing': 'EOIR-42'}, useAddressSet='FB',
   note=STATE_CHART_NOTE, officialSourceUrl=FAM),
 entry(['(c)(10)'], conditions={'c10_filing': 'I-881'}, useAddressSet='NFB',
   note=STATE_CHART_NOTE, officialSourceUrl=NONFAM),
 # ---------- GROUP 2: (c)(14) basis split ----------------------------------
 entry(['(c)(14)'], conditions={'c14_basis': 'U'}, useAddressSet='VTU',
   note=STATE_CHART_NOTE, officialSourceUrl=VAWA),
 entry(['(c)(14)'], conditions={'c14_basis': 'VAWA'}, useAddressSet='VTU',
   note=STATE_CHART_NOTE, officialSourceUrl=VAWA),
 entry(['(c)(14)'], conditions={'c14_basis': 'General'}, useAddressSet='FB',
   note=STATE_CHART_NOTE, officialSourceUrl=FAM),
 # ---------- GROUP 1: plain state-chart categories --------------------------
 entry(['(a)(3)', '(a)(5)'], useAddressSet='NFB',
   note=bi(NO_I485_ENVELOPE_NOTE['en'] + ' ' + STATE_CHART_NOTE['en'],
           NO_I485_ENVELOPE_NOTE['es'] + ' ' + STATE_CHART_NOTE['es']),
   officialSourceUrl=NONFAM),
 entry(['(a)(6)'], useAddressSet='NFB',
   note=bi(K1_NOTE['en'] + ' ' + STATE_CHART_NOTE['en'],
           K1_NOTE['es'] + ' ' + STATE_CHART_NOTE['es']),
   officialSourceUrl=NONFAM),
 entry(['(a)(4)', '(a)(7)', '(a)(8)', '(a)(9)', '(a)(13)', '(a)(17)',
        '(a)(18)', '(c)(2)', '(c)(5)', '(c)(6)', '(c)(12)', '(c)(17)(i)',
        '(c)(17)(ii)', '(c)(17)(iii)', '(c)(20)', '(c)(35)', '(c)(36)'],
   useAddressSet='NFB', note=STATE_CHART_NOTE, officialSourceUrl=NONFAM),
 entry(['(a)(10)', '(c)(16)', '(c)(18)'], useAddressSet='FB',
   note=STATE_CHART_NOTE, officialSourceUrl=FAM),
 entry(['(a)(19)', '(a)(20)', '(c)(25)', '(c)(31)', '(c)(40)'],
   useAddressSet='VTU', note=STATE_CHART_NOTE, officialSourceUrl=VAWA),
 # ---------- referrals that must stay referrals -----------------------------
 entry(['(a)(16)'], referOnly=True,
   note=bi('The T-1 filing location differs depending on whether this Form I-765 is mailed together with Form I-914 or separately. Find your exact situation on the official page.',
           'La dirección para T-1 es diferente si este Formulario I-765 se envía junto con el Formulario I-914 o por separado. Busque su situación exacta en la página oficial.'),
   officialSourceUrl=MAIN),
 entry(['(a)(12)', '(c)(19)'], referOnly=True,
   note=bi("TPS filing locations depend on your country's Federal Register notice, and online filing may be available for your country. Check the official TPS page.",
           'Las direcciones para TPS dependen del aviso del Registro Federal de su país, y la presentación en línea puede estar disponible para su país. Consulte la página oficial de TPS.'),
   officialSourceUrl=TPS),
 entry(['(a)(11)'], referOnly=True,
   note=bi('DED filing instructions depend on the covered country. See the official USCIS humanitarian pages.',
           'Las instrucciones para DED dependen del país cubierto. Consulte las páginas humanitarias oficiales de USCIS.'),
   officialSourceUrl=U + '/humanitarian'),
 entry(['(c)(1)', '(c)(4)'], referOnly=True,
   note=bi('Your category does not mail Form I-765 to a USCIS lockbox: it is submitted through your diplomatic mission / organization. See the official page for the exact process.',
           'Su categoría no envía el Formulario I-765 a un lockbox de USCIS: se presenta a través de su misión diplomática u organización. Vea el proceso exacto en la página oficial.'),
   officialSourceUrl=MAIN),
 # fallbacks for the split categories when the routing answer is "NotSure"
 # or missing (order: AFTER the condition entries above).
 entry(['(c)(9)', '(c)(10)', '(c)(11)', '(c)(14)'], referOnly=True,
   note=bi('For your category, the exact filing address depends on details of your underlying case. Find your exact situation on the official USCIS page.',
           'Para su categoría, la dirección exacta depende de los detalles de su caso. Busque su situación exacta en la página oficial de USCIS (enlace abajo).'),
   officialSourceUrl=MAIN),
 entry(['default'], referOnly=True,
   note=bi('Find the exact filing address for your category on the official USCIS page.',
           'Encuentre la dirección exacta para su categoría en la página oficial de USCIS (enlace abajo).'),
   officialSourceUrl=MAIN),
]

# ---- gates ----
if FAILS:
    print('\nACCURACY GATES FAILED:')
    for f in FAILS: print(' -', f)
    sys.exit(1)

manifest = collections.OrderedDict([
  ('manifestVersion', 2),
  ('generatedAt', VERIFIED),
  ('forms', collections.OrderedDict([
    ('I-765', collections.OrderedDict([
      ('whereToFileUrl', MAIN),
      ('onlineFilingUrl', U + '/file-online'),
      ('sourcePageLastUpdated', '2026-03-03'),
      ('addressSets', ADDRESS_SETS),
      ('filingAddresses', entries),
    ])),
  ])),
])
with open(os.path.join(OUT_DIR, 'manifest.json'), 'w') as f:
    json.dump(manifest, f, ensure_ascii=False, indent=2)
    f.write('\n')

cats = sorted({c for e in entries for c in e['categories'] if c != 'default'})
direct = sorted({c for e in entries for c in e['categories']
                 if 'uspsAddress' in e or 'useAddressSet' in e or 'byReceiptPrefix' in e})
print(f'\nALL GATES PASSED. manifestVersion 2 written.')
print(f'entries: {len(entries)} | categories covered: {len(cats)} | with address paths: {len(direct)}')
print('address-path categories:', direct)
