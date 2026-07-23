#!/usr/bin/env python3
"""Regenerate index.html from picks.json.
Daily routine: append today's pick object to picks["picks"], then run `python3 generate.py`.
The most recent pick (last in the list) is rendered as the featured card; all picks form the history table.
"""
import json, html, datetime, sys, os

HERE = os.path.dirname(os.path.abspath(__file__))
data = json.load(open(os.path.join(HERE, "picks.json"), encoding="utf-8"))
picks = data.get("picks", [])
if not picks:
    print("No picks in picks.json"); sys.exit(1)

def esc(x): return html.escape(str(x), quote=True)

def fmt_date(iso):
    try:
        return datetime.date.fromisoformat(iso).strftime("%d %b %Y")
    except Exception:
        return iso

feat = picks[-1]  # newest = featured
sectors_confirmed = sorted({p["sector"] for p in picks if p.get("status") == "CONFIRMED"})
badge = lambda s: ('<span class="badge c">Confirmed</span>' if s == "CONFIRMED"
                   else '<span class="badge p">Pending</span>' if s == "PENDING"
                   else f'<span class="badge s">{esc(s.title())}</span>')

chips = "".join(f'<span class="chip">{esc(c)}</span>' for c in feat.get("chips", []))
why = "".join(f"<li>{esc(w)}</li>" for w in feat.get("why", []))
watch = "".join(f"<li>{esc(w)}</li>" for w in feat.get("watchouts", []))
stats = []
for k, v in [("Price", f'${feat["price_usd"]}'), ("Dividend yield", feat.get("yield", "—")),
             ("Fwd P/E", feat.get("fwd_pe") or "—"), ("Analyst target", feat.get("target") or "—")]:
    cls = " grn" if k == "Dividend yield" else " acc" if k == "Analyst target" else ""
    stats.append(f'<div class="stat"><div class="k">{esc(k)}</div><div class="v{cls}">{esc(v)}</div></div>')
stats = "".join(stats)

hist_rows = ""
for p in sorted(picks, key=lambda x: x["date"], reverse=True):
    hist_rows += (f'<tr><td>{fmt_date(p["date"])}</td><td><b>{esc(p["ticker"])}</b></td>'
                  f'<td>{esc(p["sector"])}</td><td>${esc(p["price_usd"])}</td>'
                  f'<td>{esc(p.get("yield","—"))}</td><td>{esc(p.get("est_shares","—"))} sh</td>'
                  f'<td>{badge(p.get("status",""))}</td></tr>')

sell = feat.get("sell_review") or "No sell actions flagged today."
updated = fmt_date(data.get("updated", feat["date"]))

# --- Allocation gauge: target ~50% ETFs/index funds vs individual stocks (confirmed holdings, by value) ---
def is_etf(p):
    t = (p.get("type") or "").lower()
    return t in ("etf", "index", "index fund", "fund")
def value(p):
    try:
        return float(p["price_usd"]) * float(str(p.get("est_shares", "0")).replace("~", "").strip())
    except Exception:
        return 0.0
confirmed = [p for p in picks if p.get("status") == "CONFIRMED"]
etf_val = sum(value(p) for p in confirmed if is_etf(p))
stk_val = sum(value(p) for p in confirmed if not is_etf(p))
tot_val = etf_val + stk_val
etf_pct = round(100 * etf_val / tot_val) if tot_val else 0
stk_pct = 100 - etf_pct if tot_val else 0
if not confirmed:
    alloc_msg = "No confirmed holdings yet."
elif etf_pct < 45:
    alloc_msg = f"ETFs are under the 50% target — next picks should lean toward broad UCITS index/dividend ETFs to rebalance."
elif etf_pct > 55:
    alloc_msg = f"ETFs are above the 50% target — next picks should lean toward individual stocks to rebalance."
else:
    alloc_msg = "Balanced — within a few points of the 50/50 target."
# Currency & geography mix (confirmed holdings, by value)
def mix_by(field, default):
    agg = {}
    for p in confirmed:
        key = p.get(field) or default
        agg[key] = agg.get(key, 0) + value(p)
    tot = sum(agg.values())
    if not tot:
        return [], "No confirmed holdings yet."
    rows = sorted(((k, round(100 * v / tot)) for k, v in agg.items()), key=lambda x: -x[1])
    return rows, ""

cur_rows, _ = mix_by("currency", "USD")
reg_rows, _ = mix_by("region", "US")
def top_pct(rows):
    return rows[0][1] if rows else 0
def mix_chips(rows):
    return "".join(f'<span class="chip">{esc(k)} · {v}%</span>' for k, v in rows) or '<span class="chip">—</span>'
cur_note = ("Concentrated in one currency — add EUR-denominated names/ETFs to diversify." if top_pct(cur_rows) >= 80
            else "Reasonably spread across currencies." if cur_rows else "")
reg_note = ("Concentrated in one region — add European / global exposure to diversify." if top_pct(reg_rows) >= 80
            else "Reasonably spread across regions." if reg_rows else "")

alloc_card = f"""
  <div class="card">
    <h2>Portfolio balance</h2>
    <div class="mini2">Type · target 50% ETFs / 50% stocks</div>
    <div class="bar"><span class="etf" style="width:{etf_pct}%"></span><span class="mark"></span></div>
    <div class="barlbl"><span><b style="color:var(--acc)">{etf_pct}%</b> ETFs / index</span><span><b>{stk_pct}%</b> individual stocks</span></div>
    <p style="margin:8px 0 2px;color:var(--mut);font-size:13px">{esc(alloc_msg)}</p>
    <div class="mini2" style="margin-top:16px">Currency exposure</div>
    <div class="chips">{mix_chips(cur_rows)}</div>
    <p style="margin:6px 0 2px;color:var(--mut);font-size:13px">{esc(cur_note)}</p>
    <div class="mini2" style="margin-top:14px">Geography</div>
    <div class="chips">{mix_chips(reg_rows)}</div>
    <p style="margin:6px 0 0;color:var(--mut);font-size:13px">{esc(reg_note)}</p>
  </div>"""

# Collapsible rationale for every pick (newest first) — so older holdings show their full case too.
def detail_card(p):
    pchips = "".join(f'<span class="chip">{esc(c)}</span>' for c in p.get("chips", []))
    pwhy = "".join(f"<li>{esc(w)}</li>" for w in p.get("why", []))
    pwatch = "".join(f"<li>{esc(w)}</li>" for w in p.get("watchouts", []))
    watch_block = f'<div class="mini">Watch-outs</div><ul>{pwatch}</ul>' if pwatch else ""
    review = p.get("sell_review") or ""
    review_block = f'<p class="rev"><b>Latest view:</b> {esc(review)}</p>' if review else ""
    order = (f'~€{p.get("amount_eur",50)} → ≈ {esc(p.get("est_shares","—"))} sh at '
             f'${esc(p["price_usd"])} · {esc(p.get("yield","—"))} yield · {esc(p.get("dividend","—"))}')
    return (f'<details><summary><b>{esc(p["ticker"])}</b> · {esc(p["company"])} '
            f'<span class="tag">{esc(p["sector"])}</span> {badge(p.get("status",""))}'
            f'<span class="sdate">{fmt_date(p["date"])}</span></summary>'
            f'<div class="dbody"><div class="chips">{pchips}</div>'
            f'<p class="ord">{order}</p>'
            f'<div class="mini">Why it fits</div><ul>{pwhy}</ul>{watch_block}{review_block}</div></details>')

rationale_cards = "".join(detail_card(p) for p in sorted(picks, key=lambda x: x["date"], reverse=True))

HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Revolut Daily Picks · Catalin</title>
<style>
  :root{{--card:#171e2e;--card2:#1d2740;--line:#2a3452;--ink:#eef2fb;--mut:#9aa7c4;
    --acc:#4ea1ff;--grn:#3ecf8e;--amb:#f7b955;--chip:#22304e;}}
  *{{box-sizing:border-box}}
  body{{margin:0;background:linear-gradient(160deg,#0d111b,#131a2b 60%);color:var(--ink);
    font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    -webkit-font-smoothing:antialiased;padding:24px 14px 60px}}
  .wrap{{max-width:820px;margin:0 auto}}
  header{{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:18px}}
  .brand{{font-weight:700;letter-spacing:.3px;font-size:14px;color:var(--mut);text-transform:uppercase}}
  .date{{font-size:13px;color:var(--mut)}}
  h1{{font-size:26px;margin:6px 0 2px}}
  .sub{{color:var(--mut);margin:0 0 18px}}
  .card{{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:20px 22px;margin:14px 0;
    box-shadow:0 6px 24px rgba(0,0,0,.25)}}
  .hero{{background:linear-gradient(135deg,#1a2540,#202d4d);border-color:#365089}}
  .kicker{{font-size:12px;text-transform:uppercase;letter-spacing:.6px;color:var(--acc);font-weight:700;margin-bottom:8px}}
  .tick{{display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}}
  .tick .sym{{font-size:34px;font-weight:800;letter-spacing:.5px}}
  .tick .co{{font-size:16px;color:var(--mut)}}
  .chips{{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 4px}}
  .chip{{background:var(--chip);border:1px solid var(--line);color:#cfe0ff;font-size:12.5px;padding:4px 10px;border-radius:999px}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:10px;margin-top:16px}}
  .stat{{background:var(--card2);border:1px solid var(--line);border-radius:12px;padding:12px 14px}}
  .stat .k{{font-size:11.5px;text-transform:uppercase;letter-spacing:.5px;color:var(--mut)}}
  .stat .v{{font-size:20px;font-weight:700;margin-top:3px}}
  .v.grn{{color:var(--grn)}} .v.acc{{color:var(--acc)}}
  h2{{font-size:14px;text-transform:uppercase;letter-spacing:.6px;color:var(--mut);margin:2px 0 10px}}
  ul{{margin:0;padding-left:18px}} li{{margin:6px 0}}
  .order{{display:flex;align-items:center;gap:10px;flex-wrap:wrap;font-size:17px}}
  .order b{{color:var(--grn)}}
  .pill{{display:inline-block;background:#233a2e;color:#7ef0b8;border:1px solid #2f6a4c;border-radius:8px;padding:2px 9px;font-size:13px;font-weight:600}}
  table{{width:100%;border-collapse:collapse;margin-top:6px}}
  th,td{{text-align:left;padding:9px 8px;border-bottom:1px solid var(--line);font-size:14px}}
  th{{color:var(--mut);font-weight:600;font-size:12px;text-transform:uppercase;letter-spacing:.4px}}
  .ok{{color:var(--grn)}}
  .badge{{font-size:11.5px;padding:2px 8px;border-radius:999px;font-weight:600;white-space:nowrap}}
  .badge.c{{background:#16311f;color:#7ef0b8;border:1px solid #2f6a4c}}
  .badge.p{{background:#332a12;color:#ffd98a;border:1px solid #6a5326}}
  .badge.s{{background:#2a1f2f;color:#f0a8c8;border:1px solid #6a2f52}}
  .note{{font-size:12.5px;color:var(--mut);border-top:1px solid var(--line);margin-top:22px;padding-top:14px}}
  .cta{{background:#12261c;border:1px solid #2f6a4c;color:#c7f5dc;border-radius:12px;padding:12px 16px;margin-top:14px;font-size:14px}}
  .bar{{position:relative;height:16px;border-radius:999px;background:#2a3452;overflow:hidden;margin-top:4px}}
  .bar .etf{{position:absolute;left:0;top:0;bottom:0;background:linear-gradient(90deg,#3a7bd5,#4ea1ff);border-radius:999px}}
  .bar .mark{{position:absolute;left:50%;top:-3px;bottom:-3px;width:2px;background:#eef2fb;opacity:.5}}
  .barlbl{{display:flex;justify-content:space-between;font-size:13px;color:var(--mut);margin-top:7px}}
  .mini2{{font-size:11.5px;text-transform:uppercase;letter-spacing:.5px;color:var(--mut);font-weight:700;margin-bottom:6px}}
  details{{background:var(--card2);border:1px solid var(--line);border-radius:12px;margin:10px 0;overflow:hidden}}
  summary{{cursor:pointer;list-style:none;padding:13px 16px;font-size:15px;display:flex;align-items:center;gap:8px;flex-wrap:wrap}}
  summary::-webkit-details-marker{{display:none}}
  summary::before{{content:"▸";color:var(--mut);font-size:12px;transition:transform .15s}}
  details[open] summary::before{{transform:rotate(90deg)}}
  .tag{{font-size:11.5px;color:#cfe0ff;background:var(--chip);border:1px solid var(--line);padding:2px 8px;border-radius:999px}}
  .sdate{{margin-left:auto;font-size:12px;color:var(--mut)}}
  .dbody{{padding:2px 16px 16px}}
  .dbody .mini{{font-size:11.5px;text-transform:uppercase;letter-spacing:.5px;color:var(--mut);margin:12px 0 4px;font-weight:700}}
  .dbody .ord{{margin:8px 0 2px;color:var(--mut);font-size:13.5px}}
  .dbody .rev{{margin:12px 0 0;font-size:13.5px;color:#cfe0ff;background:#12261c;border:1px solid #2f6a4c;border-radius:8px;padding:8px 12px}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <span class="brand">Revolut · Daily Investment Picks</span>
    <span class="date">Updated {updated}</span>
  </header>

  <h1>Today's ~€{feat.get("amount_eur",50)} idea</h1>
  <p class="sub">Balanced dividend + growth · long-term buy &amp; hold · building a diversified income portfolio</p>

  <div class="card hero">
    <div class="kicker">★ Today's pick · Day {feat.get("day","")}</div>
    <div class="tick"><span class="sym">{esc(feat["ticker"])}</span><span class="co">{esc(feat["company"])} · {esc(feat.get("exchange",""))}</span></div>
    <div class="chips">{chips}</div>
    <div class="grid">{stats}</div>
  </div>

  <div class="card">
    <h2>The order on Revolut</h2>
    <div class="order">Buy <span class="pill">~€{feat.get("amount_eur",50)}</span> of <b>{esc(feat["ticker"])}</b> &nbsp;→&nbsp; ≈ <b>{esc(feat.get("est_shares","—"))} shares</b>
      <span style="color:var(--mut)">at ${esc(feat["price_usd"])} (@ EUR/USD {esc(feat.get("eurusd","1.16"))})</span></div>
    <p style="margin:12px 0 0;color:var(--mut);font-size:14px">Dividend: <b style="color:var(--ink)">{esc(feat.get("dividend","—"))}</b>.</p>
  </div>

  <div class="card"><h2>Why it fits</h2><ul>{why}</ul></div>
  <div class="card"><h2>Watch-outs</h2><ul>{watch}</ul></div>
  <div class="card"><h2>Sell / risk review</h2><p style="margin:0"><span class="ok">✔</span> {esc(sell)}</p></div>

  <div class="card">
    <h2>Pick history</h2>
    <table>
      <thead><tr><th>Date</th><th>Ticker</th><th>Sector</th><th>Price</th><th>Yield</th><th>~€50 →</th><th>Status</th></tr></thead>
      <tbody>{hist_rows}</tbody>
    </table>
    <p style="margin:12px 0 0;color:var(--mut);font-size:13.5px">Confirmed sectors: {esc(", ".join(sectors_confirmed) or "none yet")}.</p>
  </div>
{alloc_card}
  <div class="card">
    <h2>Why we hold each — full rationale</h2>
    <p style="margin:-2px 0 10px;color:var(--mut);font-size:13.5px">Tap any pick to see the case made for it, including the older holdings.</p>
    {rationale_cards}
  </div>

  <div class="cta">✅ Bought it on Revolut? Reply <b>“confirmed”</b> in your Claude chat so it's logged as a real holding.</div>

  <p class="note">Not financial advice — research-based information to help you decide. Prices as of the latest close; EUR/USD ≈ 1.16. Updated automatically each weekday.</p>
</div>
</body>
</html>
"""

open(os.path.join(HERE, "index.html"), "w", encoding="utf-8").write(HTML)
print("index.html regenerated from", len(picks), "picks; featured:", feat["ticker"])
