"""Render the Atlanta Explorer flyer (atlanta/assets/flyer.png, 1600x1600) from atlanta/data.js with headless Chrome.

Usage: python3 -I scripts/atlanta/flyer.py <atlanta_dir>
Same look as the DSC Explorer flyer: dark card, Lorenz attractor, big counts, search pill, stats row.
"""
import json, subprocess, sys, tempfile
from datetime import date
from pathlib import Path

site = Path(sys.argv[1])
s = (site / 'data.js').read_text(); D = json.loads(s[s.index('=') + 1:].strip().rstrip(';')); M, INST = D['meta'], D['inst']
SHORT = {'Massachusetts Institute of Technology': 'MIT', 'Carnegie Mellon University': 'Carnegie Mellon', 'University of Illinois Urbana-Champaign': 'UIUC',
         'Georgia Institute of Technology': 'Georgia Tech', 'University of Southern California': 'USC', 'Stanford University': 'Stanford',
         'Harvard University': 'Harvard', 'University of Washington': 'UW', 'UC San Diego': 'UC San Diego', 'Purdue University': 'Purdue'}
short = lambda n: SHORT.get(n, n)
top_all = [(x['r'], short(x['n']), x['p']) for x in INST[:5]]
top_dsc = [(x['rd'], short(x['n']), x['d']) for x in sorted([x for x in INST if x['d']], key=lambda x: (x['rd'], -x['fd']))[:5]]
rows = lambda L: ''.join(f'<li><i>{r}</i><span>{n}</span><b>{v}</b></li>' for r, n, v in L)
snap = date.fromisoformat(M['snapshot']).strftime('%b %-d, %Y')
fmt = lambda n: f'{n:,}'

HTML = f"""<!doctype html><html><head><meta charset="utf-8">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&display=block" rel="stylesheet">
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{ width: 800px; height: 800px; background: #0b1428; overflow: hidden; }}
body {{ font-family: 'Space Grotesk', sans-serif; color: #fff; position: relative; padding: 38px 54px 0; }}
canvas {{ position: absolute; right: 22px; top: 44px; }}
.tops {{ display: flex; gap: 34px; margin-top: 20px; position: relative; }}
.tops > div {{ flex: 1; background: rgba(148,163,184,.08); border: 1px solid #1e293b; border-radius: 16px; padding: 12px 16px 8px; }}
.tops h3 {{ font-size: 14px; font-weight: 600; letter-spacing: 1px; text-transform: uppercase; color: #94a3b8; margin-bottom: 6px; }}
.tops h3 em {{ font-style: normal; }} .tops .a h3 em {{ color: #38bdf8; }} .tops .d h3 em {{ color: #f0abfc; }}
.tops ol {{ list-style: none; }}
.tops li {{ display: flex; align-items: baseline; gap: 10px; font-size: 19px; font-weight: 600; line-height: 1.42; }}
.tops li i {{ font-style: normal; width: 14px; color: #64748b; font-size: 15px; }}
.tops li span {{ flex: 1; }}
.tops .a li b {{ color: #38bdf8; }} .tops .d li b {{ color: #f0abfc; }}
.head {{ display: flex; align-items: center; gap: 16px; }}
.head h1 {{ font-size: 46px; font-weight: 700; letter-spacing: -.5px; color: #e9d5ff; }}
.pill {{ font-size: 21px; font-weight: 700; color: #fde047; border: 1.5px solid #38bdf8; border-radius: 999px; padding: 4px 13px; letter-spacing: .5px; }}
.nums {{ display: flex; gap: 34px; margin-top: 20px; position: relative; }}
.big {{ font-size: 72px; font-weight: 700; letter-spacing: -4px; line-height: 1; }}
.big.a {{ color: #38bdf8; }} .big.d {{ color: #f0abfc; }}
.lab {{ font-size: 21px; font-weight: 700; margin-top: 10px; line-height: 1.2; }}
.lines {{ margin-top: 18px; font-size: 23px; font-weight: 600; line-height: 1.3; position: relative; }}
.lines .c {{ color: #38bdf8; }}
.bar {{ margin-top: 16px; height: 62px; background: #fff; border-radius: 999px; display: flex; align-items: center; padding: 0 9px 0 28px; position: relative; }}
.bar svg {{ width: 22px; height: 22px; }}
.bar .ph {{ color: #111827; font-size: 22px; font-weight: 500; margin-left: 13px; flex: 1; }}
.bar .go {{ background: #38bdf8; color: #0b1428; font-weight: 700; font-size: 19px; border-radius: 999px; padding: 17px 24px; }}
.stats {{ display: flex; margin-top: 14px; }}
.stats div {{ flex: 1; }}
.stats b {{ display: block; font-size: 34px; font-weight: 600; letter-spacing: -1.5px; line-height: 1; }}
.stats span {{ font-size: 16px; color: #94a3b8; }}
.foot {{ border-top: 1px solid #1e293b; margin-top: 12px; padding-top: 12px; }}
.foot .u {{ font-size: 21px; font-weight: 600; }}
.foot .s {{ font-size: 13px; color: #94a3b8; margin-top: 3px; }}
</style></head><body>
<canvas id="c" width="480" height="408" style="width:240px;height:204px"></canvas>
<div class="head"><h1>NeurIPS 2026</h1><span class="pill">ATLANTA</span></div>
<div class="nums">
  <div><div class="big a">{fmt(M['papers'])}</div><div class="lab">papers presented<br>in Atlanta.</div></div>
  <div><div class="big d">{fmt(M['dsc'])}</div><div class="lab">Dynamic Systems<br>&amp; Control papers.</div></div>
</div>
<div class="tops">
  <div class="a"><h3>Top 5 · <em>all papers</em></h3><ol>{rows(top_all)}</ol></div>
  <div class="d"><h3>Top 5 · <em>DSC papers</em></h3><ol>{rows(top_dsc)}</ol></div>
</div>
<div class="lines">Find papers related to you. Find your <span class="c">people</span><br>and your <span class="c">session</span>: every poster board, poster and author.</div>
<div class="bar"><svg viewBox="0 0 24 24" fill="none" stroke="#111827" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
  <span class="ph">Paste your topic</span><span class="go">Discover related work →</span></div>
<div class="stats">
  <div><b>{fmt(M['institutions'])}</b><span>institutions</span></div>
  <div><b>{len(M['countries'])}</b><span>countries</span></div>
  <div><b>12</b><span>sessions, Dec 9–11</span></div>
</div>
<div class="foot"><div class="u">santoshrajkumar.github.io/pages/neurips2026_dsc/atlanta</div><div class="s">Unofficial explorer · all tracks · Snapshot: {snap}</div></div>
<script>
// Lorenz attractor, projected on (x, z), coloured from cyan (inner) to violet / pink (outer)
const cv = document.getElementById('c'), g = cv.getContext('2d');
let x = 0.1, y = 0, z = 0; const dt = 0.005, pts = [];
for (let i = 0; i < 16000; i++) {{ const dx = 10 * (y - x), dy = x * (28 - z) - y, dz = x * y - 8 / 3 * z; x += dx * dt; y += dy * dt; z += dz * dt; if (i > 300) pts.push([x, z]); }}
const sx = (v) => 240 + v * 9.9, sz = (v) => 397 - v * 7.7;
g.lineWidth = 1.6; g.globalAlpha = .85;
const cols = ['#22d3ee', '#38bdf8', '#818cf8', '#c084fc', '#f0abfc', '#f9a8d4', '#fdba74'];
for (let i = 1; i < pts.length; i++) {{
  const [a, b] = pts[i - 1], [c, d] = pts[i];
  const r = Math.min(1, Math.hypot(Math.abs(c) - 8.5, d - 27) / 17);
  g.strokeStyle = cols[Math.min(cols.length - 1, Math.floor(r * cols.length))];
  g.beginPath(); g.moveTo(sx(a), sz(b)); g.lineTo(sx(c), sz(d)); g.stroke();
}}
</script></body></html>"""

out = site / 'assets'; out.mkdir(exist_ok=True)
with tempfile.TemporaryDirectory() as td:
    p = Path(td) / 'flyer.html'; p.write_text(HTML)
    subprocess.run(['google-chrome', '--headless=new', '--no-sandbox', '--disable-gpu', f'--user-data-dir={td}/chr', '--hide-scrollbars',
                    '--window-size=800,800', '--force-device-scale-factor=2', '--virtual-time-budget=8000',
                    f'--screenshot={out / "flyer.png"}', p.as_uri()], check=True, capture_output=True)
print('wrote', out / 'flyer.png')
