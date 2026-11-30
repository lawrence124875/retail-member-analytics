"""Build a standalone public page (index.html at repo root) from dashboard/index.html + output/dash/*.csv.

The Claude dashboard page relies on the host's `dash` runtime; this script adds a small shim
and inlines the CSV data so the page works on GitHub Pages. Rerun after the analysis updates.
"""
import csv, json, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent.parent
page = (ROOT / "dashboard" / "index.html").read_text(encoding="utf-8")
data = {}
for f in sorted((ROOT / "output" / "dash").glob("*.csv")):
    with f.open(encoding="utf-8") as fh:
        data[f.stem] = list(csv.DictReader(fh))

page = re.sub(r"<meta[^>]*>\s*", "", page)
m = re.search(r"<script>(.*)</script>", page, re.S)
page_script, body = m.group(1), page[: m.start()] + page[m.end():]

CSS = """:root{--font-anthropic-sans:system-ui,-apple-system,"Segoe UI","Noto Sans TC","PingFang TC",sans-serif;
--font-anthropic-serif:Georgia,"Noto Serif TC","PMingLiU",serif;--color-fg:#1f1e1d;--color-fg-muted:#6b6a68;
--color-bg:#ffffff;--color-panel:#faf9f7;--color-border-line:#e5e3df;--color-bad:#b42318;--cds-text-secondary:#6b6a68;
--cds-border:#e5e3df;--cds-surface-popover:#ffffff;--cds-shadow-popover:0 4px 16px rgba(0,0,0,.12);--cds-radius:10px;
--cds-font-size-title:28px;--cds-font-size-heading:19px;--cds-font-size-body:16px;--cds-font-size-caption:13px;
--cds-font-weight-medium:600;--cds-gap-xs:6px;--cds-gap-md:12px;--cds-gap-lg:20px;--cds-gap-xl:36px;
--cds-pad-xs:4px;--cds-pad-sm:8px;--cds-pad-lg:16px}
body{margin:0;background:var(--color-bg)}#dash-root{max-width:1100px;margin:0 auto;padding:24px 16px 48px}
svg text{font-family:var(--font-anthropic-sans);font-size:12px;fill:var(--color-fg)}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:6px 8px;border-bottom:1px solid var(--color-border-line);font-size:14px;vertical-align:top}
td.n{text-align:right;font-variant-numeric:tabular-nums}td.bad{color:var(--color-bad)}.tbl{overflow-x:auto}
.footer{margin-top:40px;color:var(--color-fg-muted);font-size:13px}"""

SHIM = """const RAW = %s;
const calcs = {}, draws = {};
window.dash = {
  colors: ['#2f6fb0', '#d97a3a', '#5a9e6f', '#9b6bb3', '#c9a227', '#6b6a68'],
  calc(id, o) { calcs[id] = o; },
  data(id) {
    if (RAW[id]) { const d = RAW[id].slice(); d.columns = Object.keys(RAW[id][0] || {}); return {status: 'ok', data: d}; }
    if (calcs[id]) { const c = calcs[id]; return {status: 'ok', data: c.fn(...c.inputs.map((i) => RAW[i]))}; }
    return {status: 'missing', data: []};
  },
  draw(name, fn) { draws[name] = fn; document.querySelectorAll('[data-draw="' + name + '"]').forEach((el) => fn(el)); },
};
let rt; window.addEventListener('resize', () => { clearTimeout(rt); rt = setTimeout(() => {
  Object.entries(draws).forEach(([n, fn]) => document.querySelectorAll('[data-draw="' + n + '"]').forEach((el) => fn(el)));
}, 150); });"""

FOOT = ('<p class="footer">資料：UCI Online Retail II（公開資料集）。程式與完整 playbook：'
        '<a href="https://github.com/lawrence124875/retail-member-analytics">github.com/lawrence124875/retail-member-analytics</a></p>')

html = f"""<!DOCTYPE html>
<html lang="zh-Hant"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>零售會員分析：RFM 分群、回購與喚回</title>
<style>{CSS}</style>
<script src="https://cdn.jsdelivr.net/npm/d3@7/dist/d3.min.js"></script>
</head><body><div id="dash-root">
{body.strip()}
{FOOT}
</div>
<script>{SHIM % json.dumps(data, ensure_ascii=False)}</script>
<script>{page_script}</script>
</body></html>
"""
(ROOT / "index.html").write_text(html, encoding="utf-8")
print("wrote index.html", len(html), "bytes")
