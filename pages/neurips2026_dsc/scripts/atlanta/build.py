"""Build the data files of the NeurIPS 2026 Atlanta Explorer: every paper presented in Atlanta, all tracks.

Usage: venv/bin/python -I scripts/atlanta/build.py <raw_snapshot_dir> <neurips.json> <work_dir> <out_dir> <snapshot_date>

Reads the neurips.cc events feed and abstracts in <raw_snapshot_dir> (scripts/fetch.py output). A paper is "in
Atlanta" when one of its events is in an "Atlanta ..." session. Orals appear twice (Oral + Poster event) and are merged
by OpenReview forum, as in normalize.py. DSC labels (core / adjacent / out) come from <work_dir>/final_labels.json and
exist for main-track papers only; papers whose neurips.cc id changed since labelling are matched by OpenReview forum in
<neurips.json> (the labelled snapshot). Research areas are the unofficial clusters of the NeurIPS 2026 Explorer
(juevn); papers without one get the nearest cluster centroid in bge-small-en-v1.5 space.
Writes data.js, papers.js, papers.bin, neurips2026_atlanta_papers.csv, neurips2026_atlanta_institutions.csv.
"""
import csv, html, json, re, sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import institutions as I  # noqa: E402

raw, src, work, out, SNAPSHOT = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]), sys.argv[5]
out.mkdir(parents=True, exist_ok=True)
ET = ZoneInfo('America/New_York')
PROGRAM = 'https://neurips.cc/virtual/2026/'
EV = json.loads((raw / 'neurips-2026-orals-posters.json').read_text())['results']
AB = json.loads((raw / 'neurips-2026-abstracts.json').read_text())
s = (raw / 'juevn_papers.js').read_text(); JP = json.loads(s[s.index('=') + 1:].strip().rstrip(';'))
s = (raw / 'juevn_data.js').read_text(); JD = json.loads(s[s.index('=') + 1:].strip().rstrip(';'))
JIDX = {r[3].split('/')[-1]: r[2] for r in JP['rows']}
LAB = json.loads((work / 'final_labels.json').read_text())
LINKS = json.loads((work / 'links.json').read_text()) if (work / 'links.json').exists() else {}
OLD = json.loads(src.read_text())['papers']
OLD_BY_FORUM = {p['openreview']: p['id'] for p in OLD if p['openreview']}
OLD_BY_TITLE = {p['title'].lower(): p['id'] for p in OLD}
# hand labels for main-track Atlanta papers that are new since the labelled snapshot (read against the rubric)
NEW_LABELS = {
    '152039': {'tier': 'out', 'sub': None, 'reason': 'LLM agent curriculum training; not control.'},
    '149970': {'tier': 'out', 'sub': None, 'reason': 'Procedural planning from instructional video; not control.'},
}

# ---------------- areas ----------------
AREAS = [{'name': a['name'], 'short': a['short'], 'color': a['color']} for a in JD['meta']['areas']]
NA = len(AREAS)
DSC_SUB = ['Optimal control & MPC', 'System identification & learned dynamics for control', 'Stability, safety & certificates',
           'Estimation & filtering', 'Learning-based & adaptive control theory', 'Robotics & embodied control',
           'Model-based RL & world models', 'Neural ODE/PDE surrogates & physics-informed dynamics',
           'Dynamical-systems view of learning', 'Time series & dynamical-system reconstruction',
           'Sequential decision making close to control']
DSC_CODE = ['OC', 'ID', 'SF', 'ES', 'LC', 'RC', 'MB', 'NO', 'TD', 'TS', 'SD']

def track_of(e):
    u = e.get('sourceurl') or ''
    if '2026/Conference' in u: return 0
    if 'Evaluations_and_Datasets' in u: return 1
    if 'Position_Paper' in u: return 2
    if 'journal-track' in u: return 3
    if 'bridging' in u.lower(): return 4
    return 5
TRACKS = ['Main track', 'Evaluations & Datasets', 'Position paper', 'Journal track', 'Bridging the Future', 'Other']

def clean_abs(t):
    t = html.unescape((t or '').strip())
    t = re.sub(r'\*\*(.+?)\*\*', r'\1', t)
    t = re.sub(r'(?<!\w)\*(?!\s)(.+?)(?<!\s)\*(?!\w)', r'\1', t)
    return re.sub(r'[ \t]+', ' ', t).strip()

# ---------------- papers ----------------
groups = defaultdict(list)
for e in EV:
    groups[e.get('paper_url') or f"event:{e['id']}"].append(e)
PAP = []
for key, evs in groups.items():
    if not any((e.get('session') or '').startswith('Atlanta') for e in evs): continue
    evs.sort(key=lambda e: (e['event_type'] == 'Oral', e['id']))   # poster event first (its id is the paper page)
    e = evs[0]
    trk = track_of(e)
    pid = str(e['id'])
    types = [x['event_type'] for x in evs]; decs = ' '.join((x.get('decision') or '') for x in evs).lower()
    pres = 2 if 'Oral' in types or 'oral' in decs else 1 if 'spotlight' in decs else 0
    poster = next((x for x in evs if x['event_type'] != 'Oral'), e)
    lab = None
    if trk == 0:
        lid = pid if pid in LAB else OLD_BY_FORUM.get(e.get('paper_url') or '') or OLD_BY_TITLE.get(html.unescape(' '.join((e.get('name') or '').split())).lower())
        lab = LAB.get(lid) if lid else NEW_LABELS.get(pid)
        if lab is None: lab = NEW_LABELS.get(pid)
        assert lab is not None, ('unlabelled main-track paper', pid, e['name'])
        lid = lid or pid
    jidx = next((JIDX[str(x['id'])] for x in evs if str(x['id']) in JIDX), None)
    media = lambda typ: next((m.get('file') or m.get('uri') for x in evs for m in (x.get('eventmedia') or []) if m.get('type') == typ and m.get('visible', True) and (m.get('file') or m.get('uri'))), '')
    absu = lambda u: ('https://neurips.cc' + u) if u and u.startswith('/') else u
    PAP.append({
        'id': pid, 'title': html.unescape(' '.join((e.get('name') or '').split())),
        'abstract': clean_abs(next((AB.get(str(x['id'])) for x in evs if AB.get(str(x['id']))), '')),
        'authors': [[html.unescape(a.get('fullname', '').strip()), html.unescape((a.get('institution') or '').strip()), str(a.get('id'))] for a in e.get('authors') or []],
        'track': trk, 'pres': pres,
        'sessions': [x for x in evs if (x.get('session') or '').startswith('Atlanta')],
        'board': (poster.get('poster_position') or '').strip(),
        'openreview': e.get('paper_url') or '', 'url': 'https://neurips.cc' + (poster.get('virtualsite_url') or e.get('virtualsite_url') or ''),
        'poster': absu(media('Poster')), 'slides': absu(media('PDF')),
        'jidx': jidx, 'lab': lab, 'link': LINKS.get(lid) or {} if trk == 0 else {},
    })

# ---------------- embeddings (fresh title + abstract) + area for unclustered papers ----------------
from sentence_transformers import SentenceTransformer  # noqa: E402
model = SentenceTransformer('BAAI/bge-small-en-v1.5', device='cpu')
E = model.encode([(p['title'] + '. ' + p['abstract']).strip() for p in PAP], batch_size=32, normalize_embeddings=True, show_progress_bar=True).astype(np.float32)
E_ALL = np.load(work / 'emb.npy'); assert E_ALL.shape[0] == len(OLD)
cent = np.zeros((NA, E.shape[1]), np.float32)
for p, v in zip(OLD, E_ALL):
    if p.get('jidx') is not None: cent[p['jidx']] += v
cent /= np.linalg.norm(cent, axis=1, keepdims=True)
n_assigned = 0
for p, v in zip(PAP, E):
    if p['jidx'] is None: p['jidx'] = int(np.argmax(cent @ v)); p['area_guess'] = 1; n_assigned += 1

# ---------------- institutions (same normalization as the DSC site) ----------------
EXTRA = (HERE.parent / 'institutions_extra.txt').read_text()
extra_rules = []
for line in EXTRA.strip().splitlines():
    line = line.strip()
    if not line or line.startswith('#'): continue
    name, cc, sec, pats = line.split('|', 3)
    rx = re.compile(r'(?<![a-z0-9])(?:' + '|'.join(p.strip() for p in pats.split(';')) + r')(?![a-z0-9])')
    extra_rules.append((name, cc, sec, rx))
I.RULES[:0] = extra_rules
resolve, RULES = I.resolve, I.RULES
COUNTRY = {
    'US': 'United States', 'CN': 'China', 'SE': 'Sweden', 'NL': 'Netherlands', 'CH': 'Switzerland', 'IT': 'Italy',
    'GB': 'United Kingdom', 'KR': 'South Korea', 'JP': 'Japan', 'DE': 'Germany', 'FR': 'France', 'CA': 'Canada',
    'AU': 'Australia', 'SG': 'Singapore', 'HK': 'Hong Kong', 'CY': 'Cyprus', 'BE': 'Belgium', 'NO': 'Norway',
    'AT': 'Austria', 'IL': 'Israel', 'TR': 'Turkey', 'IN': 'India', 'SA': 'Saudi Arabia', 'TW': 'Taiwan',
    'DK': 'Denmark', 'GR': 'Greece', 'FI': 'Finland', 'ES': 'Spain', 'PT': 'Portugal', 'BR': 'Brazil', 'MX': 'Mexico',
    'CZ': 'Czechia', 'HU': 'Hungary', 'PL': 'Poland', 'SK': 'Slovakia', 'RO': 'Romania', 'RU': 'Russia',
    'AE': 'United Arab Emirates', 'MO': 'Macau', 'MA': 'Morocco', 'TN': 'Tunisia', 'AM': 'Armenia', 'CL': 'Chile',
    'AR': 'Argentina', 'CO': 'Colombia', 'PE': 'Peru', 'EE': 'Estonia', 'IE': 'Ireland', 'LU': 'Luxembourg',
    'QA': 'Qatar', 'LB': 'Lebanon', 'OM': 'Oman', 'PK': 'Pakistan', 'LK': 'Sri Lanka', 'VN': 'Vietnam', 'EG': 'Egypt',
    'DZ': 'Algeria', 'KZ': 'Kazakhstan', 'UA': 'Ukraine', 'NZ': 'New Zealand', 'TH': 'Thailand', 'ID': 'Indonesia',
    'MY': 'Malaysia', 'ZA': 'South Africa', 'IR': 'Iran', 'BD': 'Bangladesh', 'NG': 'Nigeria', 'KE': 'Kenya',
}
curated = {r[0] for r in RULES}
info, aliases = {}, defaultdict(Counter)
for p in PAP:
    insts, frac = [], defaultdict(float)
    n = len(p['authors']) or 1
    for a in p['authors']:
        aff = a[1]
        res = resolve(aff) if aff and aff.strip().lower() not in ('none', 'n/a', '-') else []
        for name, cc, sec in res:
            info.setdefault(name, (cc, sec)); aliases[name][aff.strip()] += 1
            frac[name] += 1 / n / len(res)
            if name not in insts: insts.append(name)
    p['insts'], p['frac'] = insts, frac
    t = (p['lab'] or {}).get('tier')
    p['dsc'] = 2 if t == 'core' else 1 if t == 'adjacent' else 0 if t == 'out' else -1

# ---------------- sessions ----------------
def when(iso):
    d = datetime.fromisoformat(iso).astimezone(ET); return d
sess = {}
for p in PAP:
    for x in p['sessions']:
        sess.setdefault(x['session'], []).append((p, x))
SES, SI = [], {}
for name in sorted(sess, key=lambda k: (min(when(x['starttime']) for _, x in sess[k] if x.get('starttime')), k)):
    items = sess[name]
    d0 = min(when(x['starttime']) for _, x in items if x.get('starttime'))
    ends = [when(x['endtime']) for _, x in items if x.get('endtime')]
    d1 = max(ends) if ends else None
    room = Counter(x['room_name'] for _, x in items if x.get('room_name')).most_common(1)
    oral = 'oral' in name.lower()
    m = re.match(r'^Atlanta Poster Session (\d+)$', name)
    code = f'PS{m.group(1)}' if m else re.sub(r'^Atlanta Orals ', 'Oral ', name).split(' ')[0] + ' ' + re.sub(r'^Atlanta Orals ', '', name).split(' ')[0]
    SI[name] = len(SES)
    SES.append([code, name, d0.strftime('%a %b %-d'), d0.strftime('%H:%M'), d1.strftime('%H:%M') if d1 else '', room[0][0] if room else '', 1 if oral else 0, d0.isoformat()])

# ---------------- institution stats + rankings ----------------
stat = defaultdict(lambda: {'p': 0, 'd': 0, 'c': 0, 'f': 0.0, 'fd': 0.0, 'a': [0] * NA, 's': [0] * len(SES)})
for p in PAP:
    for name in p['insts']:
        x = stat[name]; x['p'] += 1; x['f'] += p['frac'][name]; x['a'][p['jidx']] += 1
        for ss in {SI[e['session']] for e in p['sessions']}: x['s'][ss] += 1
        if p['dsc'] >= 1: x['d'] += 1; x['fd'] += p['frac'][name]
        if p['dsc'] == 2: x['c'] += 1
def dense(keys, val):
    r, prev, rk = {}, None, 0
    for i, k in enumerate(keys):
        v = val(k)
        if v != prev: rk, prev = i + 1, v
        r[k] = rk
    return r
names = sorted(info, key=lambda k: (-stat[k]['p'], -stat[k]['f'], k))
R_ALL = dense(names, lambda k: stat[k]['p'])
dn = sorted([k for k in names if stat[k]['d']], key=lambda k: (-stat[k]['d'], -stat[k]['fd'], k))
R_DSC = dense(dn, lambda k: stat[k]['d'])
INST = []
for name in names:
    x = stat[name]; cc, sec = info[name]
    al = [a for a, _ in aliases[name].most_common() if a != name][:12]
    y = {'n': name, 'p': x['p'], 'd': x['d'], 'core': x['c'], 'f': round(x['f'], 1), 'fd': round(x['fd'], 1), 's': sec, 'a': x['a'], 'ss': x['s'], 'r': R_ALL[name], 'rd': R_DSC.get(name, 0)}
    if cc: y['c'], y['g'] = cc, COUNTRY.get(cc, cc)
    if al: y['k'] = al
    if name in curated: y['cur'] = 1
    INST.append(y)
IDX = {x['n']: i for i, x in enumerate(INST)}

# ---------------- authors ----------------
slots = defaultdict(list)
for p in PAP:
    for a in p['authors']: slots[a[2]].append((a[0], a[1]))
AUTH, AI = [], {}
for pid in sorted(slots, key=lambda q: Counter(n for n, _ in slots[q]).most_common(1)[0][0].split(' ')[-1]):
    sl = slots[pid]
    name = Counter(n for n, _ in sl).most_common(1)[0][0]
    affs = [a for a, _ in Counter(a for _, a in sl if a).most_common()]
    insts = []
    for aff in affs:
        for n, _, _ in resolve(aff):
            if n not in insts: insts.append(n)
    AI[pid] = len(AUTH)
    AUTH.append([name, pid, affs[0] if affs else '', [IDX[n] for n in insts if n in IDX]])

# ---------------- meta ----------------
countries = Counter()
for p in PAP:
    for c in {info[n][0] for n in p['insts'] if info[n][0]}: countries[c] += 1
dsc = [p for p in PAP if p['dsc'] >= 1]
for i, a in enumerate(AREAS): a['total'] = sum(1 for p in PAP if p['jidx'] == i)
meta = {
    'conference': 'NeurIPS 2026', 'city': 'Atlanta', 'venue': 'Georgia World Congress Center', 'when': 'December 9–11, 2026',
    'papers': len(PAP), 'main': sum(1 for p in PAP if p['track'] == 0), 'dsc': len(dsc), 'core': sum(1 for p in dsc if p['dsc'] == 2),
    'orals': sum(1 for p in PAP if p['pres'] == 2), 'spotlights': sum(1 for p in PAP if p['pres'] == 1),
    'institutions': len(INST), 'dsc_institutions': len(dn), 'authors': len(AUTH), 'snapshot': SNAPSHOT, 'program': PROGRAM,
    'calendar': 'https://neurips.cc/virtual/2026/loc/atlanta/calendar',
    'industry_share': round(sum(1 for p in PAP if any(info[n][1] == 'I' for n in p['insts'])) / max(1, len(PAP)), 4),
    'countries': [[c, COUNTRY.get(c, c), n] for c, n in countries.most_common()],
    'tracks': [[t, sum(1 for p in PAP if p['track'] == i)] for i, t in enumerate(TRACKS)],
    'areas': AREAS, 'dsc_sub': DSC_SUB, 'area_guessed': n_assigned,
}
(out / 'data.js').write_text('window.ATL=' + json.dumps({'meta': meta, 'inst': INST}, ensure_ascii=False, separators=(',', ':')) + ';\n')

# ---------------- papers.js + papers.bin ----------------
# row: [title, insts, area, id, [sessions], pres, track, dsc(-1 n/a, 0 out, 1 adjacent, 2 core), authors, board, arXiv, [code], openreview forum, reason, dsc sub idx (-1), poster image url, slides url]
rows = []
for p in PAP:
    lab = p['lab'] or {}
    sub = DSC_CODE.index(lab['sub']) if p['dsc'] >= 1 and lab.get('sub') in DSC_CODE else -1
    forum = p['openreview'].split('id=')[-1] if p['openreview'] else ''
    ss = sorted({SI[e['session']] for e in p['sessions']})
    rows.append([p['title'], [IDX[n] for n in p['insts']], p['jidx'], p['id'], ss, p['pres'], p['track'], p['dsc'],
                 [AI[a[2]] for a in p['authors']], p['board'], p['link'].get('arxiv') or '', p['link'].get('code') or [], forum,
                 lab.get('reason', '') if p['dsc'] >= 1 else '', sub, p['poster'], p['slides']])
(out / 'papers.js').write_text('window.PAPERS=' + json.dumps({
    'n': len(rows), 'dim': int(E.shape[1]), 'model': 'Xenova/bge-small-en-v1.5', 'sessions': SES, 'authors': AUTH, 'tracks': TRACKS,
    'rows': rows}, ensure_ascii=False, separators=(',', ':')) + ';\n')
scale = np.abs(E).max(axis=1) / 127.0
Q = np.clip(np.round(E / scale[:, None]), -127, 127).astype(np.int8)
with open(out / 'papers.bin', 'wb') as f:
    f.write(scale.astype('<f4').tobytes()); f.write(Q.tobytes())

# ---------------- CSVs ----------------
with open(out / 'neurips2026_atlanta_institutions.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['rank_all', 'institution', 'atlanta_papers', 'fractional_papers', 'rank_dsc', 'dsc_papers', 'core_dsc_papers', 'country', 'sector'] + [s[1] for s in SES] + [a['name'] for a in AREAS])
    for x in INST:
        w.writerow([x['r'], x['n'], x['p'], x['f'], x['rd'] or '', x['d'], x['core'], x.get('c', ''), 'industry' if x['s'] == 'I' else 'academia'] + x['ss'] + x['a'])
with open(out / 'neurips2026_atlanta_papers.csv', 'w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['neurips_id', 'title', 'track', 'presentation', 'sessions', 'poster_board', 'research_area_unofficial', 'dsc_tier', 'dsc_subcategory', 'dsc_reason', 'authors', 'institutions', 'neurips_url', 'poster_url', 'slides_url', 'openreview_url', 'arxiv'])
    for p, r in zip(PAP, rows):
        w.writerow([p['id'], p['title'], TRACKS[p['track']], ['Poster', 'Spotlight', 'Oral'][p['pres']], ' | '.join(SES[i][1] for i in r[4]), p['board'],
                    AREAS[p['jidx']]['name'], {2: 'core', 1: 'adjacent', 0: 'out', -1: ''}[p['dsc']], DSC_SUB[r[14]] if r[14] >= 0 else '', r[13],
                    '; '.join(a[0] for a in p['authors']), '; '.join(p['insts']), p['url'], p['poster'], p['slides'], p['openreview'], r[10]])

print(f"Atlanta papers {len(PAP)} (main {meta['main']}, DSC {len(dsc)}, core {meta['core']}); tracks {meta['tracks']}")
print(f"institutions {len(INST)} (with DSC {len(dn)}); authors {len(AUTH)}; sessions {len(SES)}; area guessed {n_assigned}")
for s in SES: print('  ', s)
print('top 15 all', [(x['r'], x['n'], x['p']) for x in INST[:15]])
print('top 10 dsc', [(R_DSC[k], k, stat[k]['d']) for k in dn[:10]])
print('with poster', sum(bool(p['poster']) for p in PAP), 'with slides', sum(bool(p['slides']) for p in PAP), '| no board', sum(not p['board'] for p in PAP), '| no insts', sum(not p['insts'] for p in PAP))
