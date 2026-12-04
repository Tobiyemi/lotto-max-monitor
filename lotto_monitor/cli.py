"""Command-line workflow: sync, import, backtest, forecast, publish and email."""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import os
import smtplib
from datetime import date, datetime
from email.message import EmailMessage
from pathlib import Path
from . import MODEL_VERSION
from .core import (PRED_HEADERS, TIMEZONE, import_file, load_source, merge_draws,
                   latest_due_draw, next_draw_day, prediction_window_open, pool_for_day, read_draws,
                   next_result_due, save_draws, missing_draw_dates)
from .diagnostics import analyze_history
from .prospective import summarize_live
from .evaluate import evaluate_live, run_backtest, save_backtest
from .models import MODELS, LABELS, select
from .report import build_static_report

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DRAW_FILE = ROOT / "data" / "draws.csv"
DEFAULT_PRED_FILE = ROOT / "data" / "predictions.csv"
DEFAULT_REPORTS = ROOT / "reports"


def read_predictions(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as f:
        out = list(csv.DictReader(f))
    if len({(r["target_date"], r["model"]) for r in out}) != len(out):
        raise ValueError("Predictions CSV contains duplicate date/model entries")
    return out


def save_predictions(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=PRED_HEADERS)
        writer.writeheader()
        writer.writerows(sorted(rows, key=lambda d: (d["target_date"], d["model"])))
    temp.replace(path)


class ResultPending(ValueError):
    """The official feed is reachable and has yet to include the expected draw."""


def sync(draw_file: Path, source_type: str = "official", url: str | None = None, *, required_day: date | None = None):
    fetched = load_source(source_type, url=url)
    if required_day and not any(d.day == required_day for d in fetched):
        raise ResultPending(f"Expected draw {required_day} is missing from the official source (latest {fetched[-1].day})")
    existing = read_draws(draw_file)
    combined, added, upgraded = merge_draws(existing, fetched)
    save_draws(draw_file, combined)
    print(f"SOURCE {source_type} | input={len(fetched)} | added={added} | upgraded={upgraded} | total={len(combined)} | last={combined[-1].day}")
    if added == 0 and upgraded == 0:
        print("INFO No updates: source may not have published a newer draw yet.")
    return added, upgraded


def generate(draw_file: Path, pred_file: Path, target: date | None = None, *, now: datetime | None = None):
    now = now or datetime.now(TIMEZONE)
    draws = read_draws(draw_file)
    if not draws:
        raise ValueError("No draw history; run sync or import first")
    target = target or next_draw_day(now)
    if target <= draws[-1].day or target < next_draw_day(now):
        raise ValueError("Cannot save forecasts for past/already-known draw dates. Use backtest instead.")
    if target.weekday() not in (1, 4):
        raise ValueError("LOTTO MAX draws Tuesday and Friday")
    history = [d for d in draws if d.day < target]
    existing = read_predictions(pred_file)
    used = {(r["target_date"], r["model"]) for r in existing}
    created_at = now.isoformat(timespec="seconds")
    fresh = []
    for model in MODELS:
        if (target.isoformat(), model) in used:
            continue  # immutable pre-draw record; never overwrite after seeing results
        numbers = select(model, history, target)
        row = {"target_date": target.isoformat(), "model": model,
               "numbers": " ".join(map(str, numbers)), "created_at": created_at,
               "train_through": history[-1].day.isoformat(),
               "pool_size": pool_for_day(target), "model_version": MODEL_VERSION}
        fresh.append(row)
    if fresh:
        save_predictions(pred_file, existing + fresh)
    print(f"FORECAST target={target} | new={len(fresh)} | already_saved={len(MODELS)-len(fresh)} | trained_to={history[-1].day}")
    return fresh


def run_pre_draw(draw_file: Path, pred_file: Path, *, refresh: bool = True):
    now = datetime.now(TIMEZONE)
    if not prediction_window_open(now):
        raise ValueError("Run is available Tuesday and Friday before 8:00 PM (UTC−6)")
    target = next_draw_day(now)
    saved = {row["model"] for row in read_predictions(pred_file)
             if row["target_date"] == target.isoformat()}
    if all(model in saved for model in MODELS):
        return target, []
    if refresh:
        sync(draw_file, required_day=latest_due_draw(now))
    # Recheck the real clock after fetching to enforce the cutoff.
    return target, generate(draw_file, pred_file, target)


def check_results(draw_file: Path):
    target = latest_due_draw(datetime.now(TIMEZONE))
    sync(draw_file, required_day=target)
    return target


def recalculate_reports(draw_file: Path, pred_file: Path, report_dir: Path, n_test: int = 400):
    draws = read_draws(draw_file)
    if not draws:
        raise ValueError("Cannot report without real historical draws")
    report_dir.mkdir(parents=True, exist_ok=True)
    summary, rows = run_backtest(draws, n_test=n_test)
    save_backtest(report_dir, summary, rows)
    predictions = read_predictions(pred_file)
    settled = evaluate_live(draws, predictions)
    live = summarize_live(draws, predictions, settled)
    (report_dir / "live_monitoring.json").write_text(json.dumps(live, indent=2) + "\n", encoding="utf-8")
    diagnostic_path = report_dir / "diagnostics.json"
    archive_hash = hashlib.sha256(draw_file.read_bytes()).hexdigest()
    diagnostics = {}
    if diagnostic_path.exists():
        try:
            diagnostics = json.loads(diagnostic_path.read_text(encoding="utf-8"))
        except ValueError:
            pass
    if diagnostics.get("archive_sha256") != archive_hash or diagnostics.get("schema") != 2:
        diagnostics = analyze_history(draws) | {"schema": 2, "archive_sha256": archive_hash}
        diagnostic_path.write_text(json.dumps(diagnostics, separators=(",", ":")) + "\n", encoding="utf-8")
    with (report_dir / "live_results.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "model", "selected", "actual", "matches", "pool_size", "model_version"])
        writer.writeheader()
        writer.writerows(settled)
    build_static_report(report_dir / "index.html", draws, predictions, summary, settled, diagnostics, live)
    print(f"REPORT backtest={summary['test_draws']} | live_settled={len(settled)} | {report_dir / 'index.html'}")
    return summary, settled


def status(draw_file: Path, pred_file: Path):
    draws = read_draws(draw_file)
    preds = read_predictions(pred_file)
    if not draws:
        print("NO DRAW DATA. Run `python -m lotto_monitor.cli sync` or import a CSV.")
        return
    age = (datetime.now(TIMEZONE).date() - draws[-1].day).days
    sources = {}
    for d in draws:
        sources[d.source] = sources.get(d.source, 0) + 1
    print(json.dumps({"draw_count": len(draws), "first": str(draws[0].day), "latest": str(draws[-1].day),
                      "last_draw_age_days": age, "stale_warning": datetime.now(TIMEZONE) >= next_result_due(draws[-1].day), "latest_source_unverified": draws[-1].source != "official",
                      "internal_missing_draw_dates": [str(d) for d in missing_draw_dates(draws)],
                      "sources": sources, "saved_predictions": len(preds),
                      "next_draw": str(next_draw_day()),
                      "note": "Source staleness is not evidence of current draw availability."}, indent=2))


def notify(subject: str, body: str):
    required = ["SMTP_HOST", "SMTP_USER", "SMTP_PASSWORD", "NOTIFY_EMAIL"]
    if not all(os.getenv(k) for k in required):
        print("NOTICE Email skipped: SMTP_HOST, SMTP_USER, SMTP_PASSWORD, NOTIFY_EMAIL not fully configured.")
        return False
    sender = os.environ["SMTP_USER"]
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = os.environ["NOTIFY_EMAIL"]
    msg.set_content(body)
    port = int(os.getenv("SMTP_PORT") or "465")
    if port == 465:
        with smtplib.SMTP_SSL(os.environ["SMTP_HOST"], port, timeout=20) as conn:
            conn.login(sender, os.environ["SMTP_PASSWORD"])
            conn.send_message(msg)
    else:
        with smtplib.SMTP(os.environ["SMTP_HOST"], port, timeout=20) as conn:
            conn.starttls()
            conn.login(sender, os.environ["SMTP_PASSWORD"])
            conn.send_message(msg)
    print("NOTICE Message handed off to SMTP provider")
    return True


def main(argv=None):
    p = argparse.ArgumentParser(prog="lotto-monitor", description="LOTTO MAX research and tracking. No predictive advantage established.")
    p.add_argument("--draw-file", type=Path, default=DEFAULT_DRAW_FILE)
    p.add_argument("--pred-file", type=Path, default=DEFAULT_PRED_FILE)
    p.add_argument("--report-dir", type=Path, default=DEFAULT_REPORTS)
    sub = p.add_subparsers(dest="command", required=True)
    im = sub.add_parser("import", help="Import a BCLC CSV/ZIP or normalized CSV")
    im.add_argument("file", type=Path)
    im.add_argument("--source", default="user", choices=["user", "official", "secondary"])
    sy = sub.add_parser("sync", help="Fetch official BCLC archive (secondary only by explicit choice)")
    sy.add_argument("--source", choices=["official", "secondary"], default="official")
    sy.add_argument("--url", help="Override source URL, HTTPS only")
    pr = sub.add_parser("predict", help="Save immutable selections for next draw")
    pr.add_argument("--date", help="YYYY-MM-DD future Tuesday/Friday (default next draw)")
    ba = sub.add_parser("backtest", help="Run chronological evaluation and publish static dashboard")
    ba.add_argument("--draws", type=int, default=400)
    pre = sub.add_parser("pre", help="Scheduled pre-draw: sync, predict, backtest, optional email")
    pre.add_argument("--scheduled", action="store_true", help="Require a draw-day run before the local cutoff")
    pre.add_argument("--offline", action="store_true", help="Skip fetch and explicitly use locally held data")
    pre.add_argument("--email", action="store_true", help="Email new selections (optional SMTP secrets)")
    post = sub.add_parser("post", help="Scheduled post-draw: sync, update results and dashboard")
    post.add_argument("--offline", action="store_true")
    post.add_argument("--email", action="store_true")
    sub.add_parser("status")
    args = p.parse_args(argv)
    if args.command == "import":
        n, added, upgraded = import_file(args.draw_file, args.file, args.source)
        print(f"IMPORTED valid={n} | added={added} | upgraded={upgraded}")
    elif args.command == "sync":
        sync(args.draw_file, args.source, args.url)
    elif args.command == "predict":
        generate(args.draw_file, args.pred_file, date.fromisoformat(args.date) if args.date else None)
    elif args.command == "backtest":
        recalculate_reports(args.draw_file, args.pred_file, args.report_dir, args.draws)
    elif args.command == "status":
        status(args.draw_file, args.pred_file)
    elif args.command == "pre":
        now = datetime.now(TIMEZONE)
        if args.scheduled:
            _, new = run_pre_draw(args.draw_file, args.pred_file, refresh=not args.offline)
        else:
            target = next_draw_day(now)
            if not args.offline:
                sync(args.draw_file, required_day=latest_due_draw(now))
            new = generate(args.draw_file, args.pred_file, target)
        recalculate_reports(args.draw_file, args.pred_file, args.report_dir)
        if args.email and new:
            lines = [f"{LABELS[r['model']]}: {r['numbers']}" for r in new]
            notify("LOTTO MAX research selections: " + new[0]["target_date"],
                   "Historical methods have no demonstrated advantage over random selection.\n\n"
                   + "\n".join(lines) + "\n\nTracking only; not financial advice.")
    elif args.command == "post":
        before = {(r["date"], r["model"]) for r in evaluate_live(read_draws(args.draw_file), read_predictions(args.pred_file))}
        if not args.offline:
            check_results(args.draw_file)
        _, settled = recalculate_reports(args.draw_file, args.pred_file, args.report_dir)
        newly = [r for r in settled if (r["date"], r["model"]) not in before]
        if args.email and newly:
            notify("LOTTO MAX research results: " + max(r["date"] for r in newly),
                   "New predictions settled:\n" + "\n".join(f"{r['date']} {r['model']}: {r['matches']}/7" for r in newly))


if __name__ == "__main__":
    main()
