"""Assemble atlanta/index.html from the DSC site's head and CSS plus the Atlanta body.

Usage: python3 -I scripts/atlanta/assemble.py <atlanta_dir> <raw_snapshot_dir>
"""
import hashlib, html, json, sys
from collections import Counter
from pathlib import Path

site, raw = Path(sys.argv[1]), Path(sys.argv[2])
HERE = Path(__file__).resolve().parent
T = HERE.parent / 'template'
MY_ID = '152141'   # K-PWM (my NeurIPS 2026 paper, Atlanta Poster Session 2)
MY_NAME = 'Santosh M Rajkumar'

css = (T / '_base.css').read_text()
css = css.replace('--grad: linear-gradient(92deg, #2563eb 0%, #7c3aed 50%, #ea580c 100%);',
                  '--grad: linear-gradient(92deg, #1e3a8a 0%, #0ea5e9 55%, #6366f1 100%);')
css = css.replace('--accent: #4f46e5;', '--accent: #0284c7;').replace('--accent: #8b8cff;', '--accent: #38bdf8;')

head = (T / '_head.html').read_text()
for a, b in [
    ('<title>NeurIPS 2026 DSC Explorer</title>', '<title>NeurIPS 2026 Atlanta Explorer</title>'),
    ('content="The dynamic systems and control papers at NeurIPS 2026: search by institution, by topic or abstract, and by author."',
     'content="Every paper presented at NeurIPS 2026 in Atlanta: search by institution, topic, session and author, with rankings for all papers and for dynamic systems and control papers."'),
    ('content="NeurIPS 2026 Dynamic Systems &amp; Control Explorer"', 'content="NeurIPS 2026 Atlanta Explorer"'),
    ('content="Who does control, system identification, estimation and learned dynamics at NeurIPS 2026, by institution, topic and author."',
     'content="All papers presented in Atlanta at NeurIPS 2026, by institution, topic, session and author."'),
    ('content="NeurIPS 2026 DSC Explorer"', 'content="NeurIPS 2026 Atlanta Explorer"'),
    ('content="Who works on your control topic at NeurIPS 2026? Search a title or abstract, or look up any institution."',
     'content="Who is presenting in Atlanta at NeurIPS 2026? Search a topic, session, author or institution."'),
    ('content="assets/og-card.png"', 'content="assets/flyer.png"'),
    ('content="summary_large_image"', 'content="summary_large_image"'),
    ('"assets/favicon', '"../assets/favicon'),
]:
    assert a in head, a
    head = head.replace(a, b)

body = (HERE / '_body.html').read_text()
h = lambda *fs: hashlib.sha1(b''.join((site / f).read_bytes() for f in fs)).hexdigest()[:10]
body = body.replace('__DVER__', h('data.js')).replace('__PJVER__', h('papers.js')).replace('__PVER__', h('papers.js', 'papers.bin')).replace('__MY_ID__', MY_ID)

# example abstract: my paper, from the same snapshot
ev = json.loads((raw / 'neurips-2026-orals-posters.json').read_text())['results']
ab = json.loads((raw / 'neurips-2026-abstracts.json').read_text())
e = next(x for x in ev if str(x['id']) == MY_ID)
title = html.unescape(' '.join(e['name'].split()))
body = body.replace('"__EXAMPLE__"', json.dumps(title + '. ' + html.unescape(ab.get(MY_ID, '')), ensure_ascii=False).replace('</', '<\\/'))
body = body.replace('__EXAMPLE_TITLE__', html.escape(title))

# author hints: me, then the three authors with the most Atlanta papers
s = (site / 'papers.js').read_text(); PP = json.loads(s[s.index('=') + 1:].strip().rstrip(';'))
cnt = Counter(a for r in PP['rows'] for a in set(r[8]))
top = [a for a in sorted(cnt, key=lambda a: (-cnt[a], PP['authors'][a][0])) if PP['authors'][a][0] != MY_NAME][:3]
hints = f'<button data-a="{MY_NAME}">Santosh Rajkumar</button>·' + '·'.join(f'<button data-a="{html.escape(PP["authors"][a][0])}">{html.escape(PP["authors"][a][0])}</button>' for a in top)
body = body.replace('__AUTHOR_HINTS__', hints)

extra = (T / '_extra.css').read_text(); assert extra.count('</style>') == 1
out = head + css + extra.replace('</style>', (HERE / '_atl.css').read_text() + '</style>') + body
(site / 'index.html').write_text(out)
left = [t for t in ('__DVER__', '__PVER__', '__PJVER__', '__MY_ID__', '__EXAMPLE__', '__EXAMPLE_TITLE__', '__AUTHOR_HINTS__') if t in out]
print('ok', len(out), 'unreplaced:', left)
