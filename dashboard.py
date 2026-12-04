"""Optional interactive dashboard: streamlit run dashboard.py"""
from __future__ import annotations
from collections import Counter
from datetime import date, datetime
from threading import Lock
from zipfile import BadZipFile
import streamlit as st
from lotto_monitor.cli import (
    DEFAULT_DRAW_FILE, DEFAULT_PRED_FILE, ResultPending, check_results, read_predictions,
    run_pre_draw,
)
from lotto_monitor.core import (
    SCHEDULE_TIMEZONE, latest_due_draw, next_result_due, pool_for_day,
    prediction_window_open, read_draws, results_due_at,
)
from lotto_monitor.diagnostics import analyze_history
from lotto_monitor.prospective import summarize_live
from lotto_monitor.evaluate import evaluate_live, run_backtest
from lotto_monitor.models import LABELS

st.set_page_config(page_title="LOTTO MAX Monitoring Lab", page_icon="📊", layout="wide")
st.title("LOTTO MAX — Monitoring Lab")
st.caption("Audited historical outcomes | Locked, dated selections | Real backtests | No demonstrated winning edge")
@st.cache_resource
def update_lock():
    return Lock()


@st.cache_data(max_entries=12)
def archive_diagnostics(history):
    return analyze_history(history)


@st.cache_data(max_entries=12)
def backtest_summary(history, window):
    summary, _ = run_backtest(history, n_test=window)
    return summary


now = datetime.now(SCHEDULE_TIMEZONE)
st.caption("Run on Tuesday or Friday before 8:00 PM. Results target 8:00 AM Wednesday and Saturday. All times UTC−6.")
actions = st.columns(2)
run_clicked = actions[0].button("Run", type="primary", disabled=not prediction_window_open(now))
results_clicked = actions[1].button("Check Results")
if run_clicked or results_clicked:
    try:
        with update_lock(), st.spinner("Checking the official PlayNow archive…"):
            if run_clicked:
                target_day, new = run_pre_draw(DEFAULT_DRAW_FILE, DEFAULT_PRED_FILE)
            else:
                target_day = check_results(DEFAULT_DRAW_FILE)
        st.session_state["selected_draw"] = target_day.isoformat()
        if run_clicked:
            st.success(f"{target_day} · Saved {len(new)} selections." if new else
                       f"{target_day} · Showing the selections already on record.")
        else:
            st.success(f"Official result found for {target_day}.")
    except ResultPending:
        target_day = latest_due_draw(now)
        if datetime.now(SCHEDULE_TIMEZONE) >= results_due_at(target_day):
            st.warning(f"Official result for {target_day} is still pending after 8:00 AM (UTC−6). Try Check Results again later.")
        else:
            st.info(f"Official result for {target_day} is pending. Check again by 8:00 AM (UTC−6).")
    except (OSError, ValueError, BadZipFile) as exc:
        st.error(f"Update could not be completed. {exc}")

draws = read_draws(DEFAULT_DRAW_FILE)
predictions = read_predictions(DEFAULT_PRED_FILE)
if not draws:
    st.error("No draw history loaded. Use the command-line `sync` or `import` first. No predictions can be evaluated.")
    st.code("python -m lotto_monitor.cli sync\npython -m lotto_monitor.cli backtest")
    st.stop()
last = draws[-1]
age = (now.date() - last.day).days
if last.source != "official":
    st.warning("The latest stored draw is marked as a secondary source; direct operator reconciliation is pending.")
if now >= next_result_due(last.day):
    st.warning(f"STALE DATA: latest locally held main draw is {last.day} ({age} days old). Run sync and verify against WCLC/PlayNow.")
count, latest, pool = st.columns(3)
count.metric("Historical main draws", len(draws))
latest.metric("Latest stored draw", str(last.day))
pool.metric("New selection range", f"1–{pool_for_day(now.date())}")
tabs = st.tabs(["Selections", "Backtest", "Number patterns", "Data quality"])
with tabs[0]:
    st.subheader(f"Most recent main draw · {last.day}")
    st.write(" ".join(f"**{n:02d}**" for n in last.numbers) + f"   Bonus: {last.bonus}")
    if not predictions:
        st.info("No locked predictions yet. Use Run before the next draw.")
    else:
        target_dates = sorted({r["target_date"] for r in predictions}, reverse=True)
        requested = st.session_state.get("selected_draw")
        if requested and requested not in target_dates:
            st.info(f"No pre-draw selections were saved for {requested}.")
        if requested in target_dates:
            st.session_state["target_draw_widget"] = requested
        st.session_state.pop("selected_draw", None)
        target = st.selectbox("Saved target draw", target_dates, key="target_draw_widget")
        selected = [r for r in predictions if r["target_date"] == target]
        draw = next((d for d in draws if d.day.isoformat() == target), None)
        if draw:
            st.write("Actual main numbers · " + " - ".join(map(str, draw.numbers)))
        for row in sorted(selected, key=lambda r: (r["model"] != "random",r["model"])):
            hits = len(set(map(int,row["numbers"].split())) & set(draw.numbers)) if draw else None
            st.write(f"**{LABELS.get(row['model'],row['model'])}**  ·  {' - '.join(row['numbers'].split())}" + (f" · Matched {hits}/7" if hits is not None else " · Awaiting draw"))
        st.caption("Saved selections are immutable once written. New draws never change the older selections.")
with tabs[1]:
    max_test = min(400, len(draws) - 100)
    if max_test < 1:
        st.info("At least 101 results are required for the walk-forward report.")
        st.stop()
    options = sorted({min(window, max_test) for window in (30, 100, 400)})
    n = st.select_slider("Backtest window (most recent draws)", options=options, value=min(options, key=lambda x: abs(x-400)))
    with st.spinner("Running chronological, no-lookahead tests..."):
        results = backtest_summary(draws, n)
    st.metric("Random expected total matches", f"{results['expected_matches_any_fixed_model']:.1f}")
    st.info("Selections and the chance baseline use each draw’s official range. New selections use 1–52. Adjusted p-values describe this retrospective sample. No independent advantage has been established.")
    st.dataframe([{"Strategy": r["label"],"Matches": r["matches"], "Mean matches/draw": round(r["average_matches"],3),"3+ matches":r["three_or_more"],"Holm p":round(r["p_value_holm"],3),"Excess vs fair":round(r["mean_excess_vs_fair"],3)} for r in results["models"]], hide_index=True)
    st.bar_chart({"model": [r["model"] for r in results["models"]], "matches": [r["matches"] for r in results["models"]]}, x="model", y="matches")
    st.download_button("Download backtest results (JSON)", __import__("json").dumps(results,indent=2),file_name="lotto_max_backtest.json")
with tabs[2]:
    st.subheader("Historical number frequencies")
    current_only = st.checkbox("Current 1–52 era only",value=True)
    data = [d for d in draws if d.day >= date(2026,4,14)] if current_only else draws
    f = Counter(n for d in data for n in d.numbers)
    st.bar_chart(
        {"Number": list(range(1, 53)), "Occurrences": [f[n] for n in range(1, 53)]},
        x="Number", y="Occurrences",
    )
    st.caption(f"{len(data)} draws · Historical counts are not probabilities for the next draw. Earlier eras did not allow 50/51/52, so all-history counts are not comparable.")
with tabs[3]:
    st.subheader("Provenance and freshness")
    if st.checkbox("Show full-archive statistical diagnostics", value=False):
        with st.spinner("Simulating fair histories for each era…"):
            diagnostics = archive_diagnostics(draws)
        st.dataframe([{"Pool": era["pool_size"], "Draws": era["draws"], "Test": name,
                       "Statistic": test["statistic"], "Holm p": test["p_holm"]}
                      for era in diagnostics["eras"] for name, test in era["tests"].items()],
                     hide_index=True)
        st.caption(diagnostics["interpretation"])
    live = summarize_live(draws, predictions, evaluate_live(draws, predictions))
    st.caption(f"Prospective protocol starts {live['protocol']['start']} with fixed 100-draw blocks.")
    if live["cumulative"]:
        st.dataframe(live["cumulative"], hide_index=True)
    alerts = [(block["block"], model) for block in live["protocol"]["blocks"]
              for model, test in block["tests"].items() if test["below_fair_baseline_alert"]]
    if alerts:
        st.warning("Below-fair performance alerts: " + ", ".join(f"{model} (block {block})" for block, model in alerts))
    st.json({"total_main_draws":len(draws),"latest":str(last.day),"staleness_days":age,"sources":dict(Counter(d.source for d in draws)),"settled_selections":len(evaluate_live(draws,predictions))})
    st.markdown("**Sync source:** [BCLC/PlayNow official ZIP](https://www.playnow.com/resources/documents/downloadable-numbers/LOTTOMAX.zip). Supplementary MAXMILLIONS records are excluded.")
    st.caption("If the latest date does not match the official winning results, do not use the system as current. This app does not purchase tickets or promise improved odds.")
st.divider()
st.caption("Lottery draws should be treated as random. Per-line jackpot odds with 7/52: 1 in 133,784,560. For four distinct lines: 1 in 33,446,140.")
