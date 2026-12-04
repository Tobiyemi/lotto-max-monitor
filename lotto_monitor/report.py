"""Self-contained HTML snapshot; works without Streamlit or external CDNs."""
from __future__ import annotations
from collections import Counter
from datetime import date, datetime
from html import escape
from pathlib import Path
from .core import TIMEZONE, Draw, next_result_due
from .models import LABELS

CSS = """
:root{color-scheme:dark;font-family:Inter,ui-sans-serif,system-ui,-apple-system,Segoe UI,sans-serif;background:#0a1021;color:#eaf1fc}
*{box-sizing:border-box} body{margin:0;padding:0;background:radial-gradient(circle at 80% 0%,#182950 0,transparent 35%),#0a1021}
main{max-width:1150px;margin:auto;padding:42px 22px 70px}header{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap}
.logo{font-weight:800;letter-spacing:.15em;color:#8bd9ed;font-size:13px}.stamp{font-size:12px;color:#94a5c3}
h1{font-size:clamp(31px,5vw,51px);letter-spacing:-.045em;line-height:1.06;margin:32px 0 15px}.subtitle{max-width:760px;color:#a8b7d4;font-size:15px;line-height:1.7}
h2{font-size:20px;margin:32px 0 16px}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:13px}.card{background:#131f36;border:1px solid #263850;border-radius:16px;padding:20px}
.kpi{font-size:30px;font-weight:750;letter-spacing:-.04em}.label{color:#93a9c7;font-size:12px}.split{display:grid;grid-template-columns:1fr 1fr;gap:15px;margin-top:16px}
.small{font-size:12px;color:#9cb0cf}.ballset{display:flex;gap:8px;flex-wrap:wrap;margin:21px 0 9px}.ball{width:47px;height:47px;display:grid;place-items:center;border:1px solid #52b8d0;background:linear-gradient(145deg,#214b71,#12354c);border-radius:50%;font-weight:750;font-size:16px}
table{border-collapse:collapse;width:100%}th,td{padding:13px 10px;text-align:left;border-bottom:1px solid #29374d;font-size:13px}th{font-size:11px;color:#a4b7d3;text-transform:uppercase;letter-spacing:.07em}tr:last-child td{border-bottom:none}
.flag{display:inline-block;font-weight:700;border-radius:99px;padding:6px 11px;background:#35414e;color:#e2e9f3;font-size:11px}.warning{background:#453320;color:#ffd19a}.good{background:#1b463d;color:#b1f6d7}
.barrow{display:grid;grid-template-columns:42px 1fr 39px;gap:13px;align-items:center;margin:11px 0;font-size:13px}.track{background:#223149;height:10px;border-radius:99px;overflow:hidden}.fill{height:100%;background:linear-gradient(90deg,#317fb0,#68c9d4);border-radius:99px}
.footer{font-size:12px;color:#8d9fbb;line-height:1.65;margin-top:35px;border-top:1px solid #263850;padding-top:24px}
@media(max-width:820px){.grid{grid-template-columns:repeat(2,1fr)}.split{grid-template-columns:1fr}}@media(max-width:460px){.grid{grid-template-columns:1fr 1fr}.card{padding:15px}.ball{width:38px;height:38px;font-size:13px}th,td{padding:9px 5px;font-size:11px}}
"""


def build_static_report(path: Path, draws: list[Draw], predictions: list[dict], summary: dict, settled: list[dict], diagnostics: dict, live: dict):
    last = draws[-1]
    now = datetime.now(TIMEZONE)
    due = next_result_due(last.day)
    stale = now >= due
    sourced = Counter(d.source for d in draws)
    newest_prediction = max((r["target_date"] for r in predictions), default=None)
    future = sorted({r["target_date"] for r in predictions if r["target_date"] > last.day.isoformat()})
    target = future[0] if future else newest_prediction
    latest = [r for r in predictions if r["target_date"] == target] if target else []
    latest.sort(key=lambda r: (r["model"] != "random", r["model"]))
    label = "Stale historical archive" if stale else "Recent historical archive"
    unverified = last.source != "official"
    text = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>LOTTO MAX | Monitoring Lab</title><style>',CSS,'</style></head><body><main>']
    text.append(f'<header><div class="logo">LOTTO MAX / MONITORING LAB</div><div class="stamp">Generated {now:%Y-%m-%d %H:%M} (America/Edmonton)</div></header>')
    text.append('<h1>Monitor the data.<br>Measure the models.</h1>')
    text.append('<p class="subtitle">An auditable research dashboard for historical draw patterns, timestamped pre-draw selections and walk-forward evaluations. Statistical patterns are not proof that lottery results can be forecast.</p>')
    badge_style = "warning" if stale else "good"
    text.append(f'<p><span id="freshness" data-due="{due.isoformat()}" data-last="{last.day}" class="flag {badge_style}">{label}: last result {last.day}</span> <span class="flag">No validated winning advantage</span>' + (' <span class="flag warning">Latest result not independently reconciled with official archive</span>' if unverified else '') + '</p>')
    text.append('<section class="grid">')
    for label,value in [("MAIN DRAWS",len(draws)),("LATEST DRAW",str(last.day)),("BACKTESTED DRAWS",summary["test_draws"]),("SELECTION RANGE",f'1–{summary["selection_pool_size"]}')]:
        text.append(f'<div class="card"><div class="label">{escape(str(label))}</div><div class="kpi">{escape(str(value))}</div></div>')
    text.append('</section><div class="split"><section class="card"><div class="label">MOST RECENT DRAW / MAIN NUMBERS</div><div class="ballset">')
    for n in last.numbers:
        text.append(f'<span class="ball">{n:02}</span>')
    text.append(f'</div><div class="small">Bonus: {last.bonus if last.bonus is not None else "not supplied"}. Source: {escape(last.source)}</div>')
    text.append('</section><section class="card"><div class="label">REPRODUCIBLE RANDOM REFERENCE</div>')
    random_row = next((r for r in latest if r["model"] == "random"), None)
    if random_row:
        text.append(f'<div class="small">Saved for {escape(random_row["target_date"])} before that draw. Trained through {escape(random_row["train_through"])}.</div><div class="ballset">')
        for n in random_row["numbers"].split():
            text.append(f'<span class="ball">{int(n):02}</span>')
        text.append('</div>')
    else:
        text.append('<p class="subtitle">No locked upcoming selection. Run the pre-draw command.</p>')
    text.append('</section></div><section class="card" style="margin-top:16px"><div class="label">WALK-FORWARD MODEL LEADERBOARD</div>')
    text.append(f'<p class="small">{summary["test_draws"]} test draws · random expectation {summary["expected_matches_any_fixed_model"]:.1f} matched numbers · chance expectation uses each draw’s official range. Exact one-sided tests, Holm-adjusted across models. Results are retrospective.</p>')
    text.append('<table><thead><tr><th>Method</th><th>Total matches</th><th>Average / draw</th><th>3+ draws</th><th>Adjusted p</th></tr></thead><tbody>')
    for row in summary["models"]:
        text.append(f'<tr><td>{escape(row["label"])}</td><td>{row["matches"]}</td><td>{row["average_matches"]:.3f}</td><td>{row["three_or_more"]}</td><td>{row["p_value_holm"]:.3f}</td></tr>')
    text.append('</tbody></table></section>')
    alerts = sum(test["p_holm"] <= 0.05 for era in diagnostics["eras"] for test in era["tests"].values())
    text.append(f'<section class="card" style="margin-top:16px"><h2>Archive diagnostics</h2>'
                f'<p>{len(draws)} draws across {len(diagnostics["eras"])} eras. '
                f'{alerts} of {diagnostics["tests"]} fair-draw diagnostics crossed the Holm-adjusted 5% threshold.</p>'
                '<p><a href="diagnostics.json">Download era diagnostics</a> · '
                '<a href="live_monitoring.json">Download cumulative and prospective scores</a></p>'
                f'<p>Prospective protocol starts {live["protocol"]["start"]}. No independently validated advantage.</p></section>')
    recent = [d for d in draws if d.day >= date(2026,4,14)]
    frequencies = Counter(n for d in recent for n in d.numbers)
    if recent:
        text.append(f'<section class="card" style="margin-top:16px"><div class="label">CURRENT 1–52 FORMAT · {len(recent)} DRAWS</div><h2>Most frequent main numbers</h2>')
        peak = max(frequencies.values())
        for n,v in frequencies.most_common(12):
            text.append(f'<div class="barrow"><span>{n:02}</span><span class="track"><span class="fill" style="display:block;width:{100*v/peak:.1f}%"></span></span><span>{v}</span></div>')
        text.append('</section>')
    text.append('<div class="split"><section class="card"><div class="label">SAVED SELECTIONS</div>')
    if latest:
        results = {r["model"]: r for r in settled if r["date"] == target}
        text.append(f'<p class="small">Target draw {escape(target)}. Saved selections retain their original range.</p>')
        if results:
            actual = next(iter(results.values()))["actual"]
            text.append(f'<p class="small">Actual main numbers · {escape(actual)}</p>')
        text.append('<table><thead><tr><th>Strategy</th><th>Seven numbers</th><th>Matches</th></tr></thead><tbody>')
        for row in latest:
            text.append(f'<tr><td>{escape(LABELS.get(row["model"],row["model"]))}</td><td>{escape(row["numbers"])}</td><td>{results[row["model"]]["matches"] if row["model"] in results else "Pending"}</td></tr>')
        text.append('</tbody></table>')
    else:
        text.append('<p class="small">No saved selections yet.</p>')
    text.append('</section><section class="card"><div class="label">DATA PROVENANCE & LIVE EVALUATION</div>')
    for k,v in sorted(sourced.items()):
        text.append(f'<p class="small">{escape(k)}: {v} draws</p>')
    text.append(f'<p class="small">Settled model selections: {len(settled)}. Individual prediction records are append-only and not recalculated after a draw.</p>')
    text.append('<p class="small">A source delay, conflicting record, or missed automation run must be investigated. No missing result is treated as a loss or a match.</p></section></div>')
    text.append('<div class="footer"><strong>Critical distinction:</strong> Lottery draws are designed to be random. High frequency, long absences, repeating pairs, and attractive backtest scores can occur without predictive information. Models are educational tracking baselines. 7/52 jackpot odds are 1 in 133,784,560 per seven-number selection. Four different selections in the standard $6 play cover four outcomes: 1 in 33,446,140. No strategy here claims to change these probabilities. Official game rules and results take precedence over this research tool.</div>')
    text.append("""</main><script>
const badge = document.getElementById('freshness');
if (Date.now() >= Date.parse(badge.dataset.due)) {
    badge.className = 'flag warning';
    badge.textContent = 'Stale historical archive: last result ' + badge.dataset.last;
}
</script></body></html>""")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(text), encoding="utf-8")
