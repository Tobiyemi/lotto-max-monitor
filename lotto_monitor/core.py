"""Draw validation, data import and persistence. Only main-draw sequence 0 is accepted."""
from __future__ import annotations
import csv
import io
import json
import re
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo("America/Edmonton")
SCHEDULE_TIMEZONE = timezone(timedelta(hours=-6))
PREDICTION_CUTOFF_HOUR = 20
RESULTS_TARGET_HOUR = 8
FIRST_DRAW = date(2009, 9, 25)
FIFTY_START = date(2019, 5, 14)
FIFTY_TWO_START = date(2026, 4, 14)
OFFICIAL_ZIP = "https://www.playnow.com/resources/documents/downloadable-numbers/LOTTOMAX.zip"
ARCHIVE_CSV = "https://raw.githubusercontent.com/canadaservcorp-tech/lotto/main/data/LOTTOMAX.csv"
DRAW_HEADERS = ["date", "n1", "n2", "n3", "n4", "n5", "n6", "n7", "bonus", "source", "source_url", "loaded_at"]
PRED_HEADERS = ["target_date", "model", "numbers", "created_at", "train_through", "pool_size", "model_version"]


def pool_for_day(day: date) -> int:
    if day < FIRST_DRAW:
        raise ValueError("LOTTO MAX launched on 2009-09-25")
    return 49 if day < FIFTY_START else (50 if day < FIFTY_TWO_START else 52)


@dataclass(frozen=True)
class Draw:
    day: date
    numbers: tuple[int, ...]
    bonus: int | None
    source: str
    source_url: str = ""
    loaded_at: str = ""

    def __post_init__(self):
        if len(self.numbers) != 7 or len(set(self.numbers)) != 7:
            raise ValueError(f"{self.day}: draw must contain 7 different main numbers")
        N = pool_for_day(self.day)
        if any(type(n) is not int or n < 1 or n > N for n in self.numbers):
            raise ValueError(f"{self.day}: main numbers must be between 1 and {N}")
        if self.bonus is not None and (type(self.bonus) is not int or self.bonus not in range(1, N + 1) or self.bonus in self.numbers):
            raise ValueError(f"{self.day}: invalid bonus")
        if self.day.weekday() != 4 and not (self.day.weekday() == 1 and self.day >= FIFTY_START):
            raise ValueError(f"{self.day}: invalid LOTTO MAX draw weekday")


def draw_to_dict(draw: Draw):
    nums = sorted(draw.numbers)
    return {"date": draw.day.isoformat(), **{f"n{i+1}": n for i, n in enumerate(nums)},
            "bonus": "" if draw.bonus is None else draw.bonus,
            "source": draw.source, "source_url": draw.source_url, "loaded_at": draw.loaded_at}


def read_draws(path: Path) -> list[Draw]:
    if not path.exists():
        return []
    out = []
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if not row or not row.get("date"):
                continue
            nums = tuple(sorted(int(row[f"n{i}"]) for i in range(1, 8)))
            out.append(Draw(date.fromisoformat(row["date"]), nums,
                            int(row["bonus"]) if row.get("bonus") else None,
                            row.get("source", "unknown"), row.get("source_url", ""), row.get("loaded_at", "")))
    if len({d.day for d in out}) != len(out):
        raise ValueError("Draw file has duplicate dates")
    return sorted(out, key=lambda d: d.day)


def save_draws(path: Path, draws: list[Draw]):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=DRAW_HEADERS)
        writer.writeheader()
        for d in sorted(draws, key=lambda d: d.day):
            writer.writerow(draw_to_dict(d))
    temp.replace(path)


def _normalized_row(row):
    return {re.sub(r"\s+", " ", k.strip().upper().replace("_", " ")): v for k, v in row.items() if k is not None}


def parse_csv(blob: bytes, source: str, url: str = "") -> list[Draw]:
    """Accept BCLC headers or our normalized headers. Discard all sequence > 0.

    Never silently interpret MAXMILLIONS rows as main draws. Entire incoming
    batch is checked before any persistent file can be written.
    """
    text = blob.decode("utf-8-sig")
    rdr = csv.DictReader(io.StringIO(text))
    if not rdr.fieldnames:
        raise ValueError("Missing CSV header")
    header = {re.sub(r"\s+", " ", x.strip().upper().replace("_", " ")) for x in rdr.fieldnames}
    is_bclc = "SEQUENCE NUMBER" in header and "DRAW DATE" in header
    is_normalized = {"DATE", "N1", "N7"}.issubset(header)
    if not is_bclc and not is_normalized:
        raise ValueError(f"Unrecognized lottery CSV columns: {sorted(header)}")
    now = datetime.now(TIMEZONE).isoformat(timespec="seconds")
    out = []
    for row in rdr:
        x = _normalized_row(row)
        if is_bclc:
            if not x.get("DRAW DATE"):
                continue
            product = x.get("PRODUCT", "LOTTO MAX").strip().upper().replace(" ", "")
            if product not in ("LOTTOMAX", "MAX"):
                continue
            try:
                seq = int(x["SEQUENCE NUMBER"])
            except (KeyError, ValueError) as ex:
                raise ValueError("Unrecognized sequence field; cannot filter additional draws") from ex
            if seq != 0:
                continue
            ds = x["DRAW DATE"].strip()
            nums = tuple(int(x[f"NUMBER DRAWN {i}"]) for i in range(1, 8))
            bonus_raw = x.get("BONUS NUMBER", "").strip()
        else:
            ds = x["DATE"].strip()
            nums = tuple(int(x[f"N{i}"]) for i in range(1, 8))
            bonus_raw = x.get("BONUS", "").strip()
        draw_day = date.fromisoformat(ds)
        bonus = None if not bonus_raw else int(bonus_raw)
        out.append(Draw(draw_day, tuple(sorted(nums)), bonus, source, url, now))
    if not out:
        raise ValueError("Source contains no valid main-draw rows")
    if len({d.day for d in out}) != len(out):
        raise ValueError("Input contains duplicate main-draw dates")
    return sorted(out, key=lambda d: d.day)


def _extract_zip_or_csv(blob: bytes) -> bytes:
    if blob[:2] != b"PK":
        return blob
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        names = [n for n in z.namelist() if not n.endswith("/") and n.lower().endswith(".csv")]
        names.sort(key=lambda n: ("lottomax" not in n.lower() and "lotto" not in n.lower(), len(n)))
        if not names:
            raise ValueError("ZIP archive does not contain a CSV file")
        for name in names:
            info = z.getinfo(name)
            if info.file_size > 20_000_000:
                continue
            candidate = z.read(name)
            if b"SEQUENCE NUMBER" in candidate[:1000] or b"DRAW DATE" in candidate[:1000]:
                return candidate
        raise ValueError("ZIP contains no recognized LOTTO MAX CSV")


def load_source(source_type: str, url: str | None = None, timeout: int = 35) -> list[Draw]:
    if source_type not in ("official", "secondary"):
        raise ValueError("source_type must be official or secondary")
    address = url or (OFFICIAL_ZIP if source_type == "official" else ARCHIVE_CSV)
    if not address.startswith("https://"):
        raise ValueError("Only HTTPS URLs permitted")
    req = urllib.request.Request(address, headers={"User-Agent": "LottoMaxMonitor/0.1 (personal research)",
                                                       "Accept": "application/zip,text/csv,*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        blob = response.read(20_000_001)
    if len(blob) > 20_000_000:
        raise ValueError("Source response exceeds 20 MB")
    return parse_csv(_extract_zip_or_csv(blob), source_type, address)


def merge_draws(old: list[Draw], incoming: list[Draw]) -> tuple[list[Draw], int, int]:
    """Atomic, conflict-safe update. Official evidence may upgrade secondary provenance."""
    current = {d.day: d for d in old}
    added, upgraded = 0, 0
    for d in incoming:
        prior = current.get(d.day)
        if prior is None:
            current[d.day] = d
            added += 1
        elif prior.numbers != d.numbers or (prior.bonus is not None and d.bonus is not None and prior.bonus != d.bonus):
            raise ValueError(f"DRAW CONFLICT {d.day}: stored={prior.numbers}/{prior.bonus} new={d.numbers}/{d.bonus}. No changes saved.")
        elif d.source == "official" and prior.source != "official":
            current[d.day] = d
            upgraded += 1
    return sorted(current.values(), key=lambda r: r.day), added, upgraded


def missing_draw_dates(draws: list[Draw]) -> list[date]:
    """Identify schedule gaps inside the stored date span, not before the archive starts.

    Before May 14, 2019 there was only a Friday draw. Since then Tuesday and
    Friday draws are expected. Publication delays are not treated as missing
    future draws; only dates on or before the newest stored draw are checked.
    """
    if not draws:
        return []
    known = {d.day for d in draws}
    first = min(known)
    last = max(known)
    day = first
    missing = []
    while day <= last:
        weekday_ok = day.weekday() == 4 or (day.weekday() == 1 and day >= FIFTY_START)
        if weekday_ok and day not in known:
            missing.append(day)
        day += timedelta(days=1)
    return missing


def latest_due_draw(now: datetime) -> date:
    """Previous scheduled draw due by the morning after draw night."""
    day = now.astimezone(SCHEDULE_TIMEZONE).date() - timedelta(days=1)
    while day.weekday() not in (1, 4):
        day -= timedelta(days=1)
    return day


def results_due_at(draw_day: date) -> datetime:
    return datetime.combine(
        draw_day + timedelta(days=1), datetime.min.time(), SCHEDULE_TIMEZONE
    ).replace(hour=RESULTS_TARGET_HOUR)


def next_result_due(last_draw: date) -> datetime:
    after_last = datetime.combine(
        last_draw + timedelta(days=1), datetime.min.time(), SCHEDULE_TIMEZONE
    )
    return results_due_at(next_draw_day(after_last))


def prediction_window_open(now: datetime) -> bool:
    local = now.astimezone(SCHEDULE_TIMEZONE)
    return local.weekday() in (1, 4) and local.hour < PREDICTION_CUTOFF_HOUR


def next_draw_day(now: datetime | None = None) -> date:
    now = now or datetime.now(TIMEZONE)
    local = now.astimezone(SCHEDULE_TIMEZONE)
    day = local.date()
    for offset in range(8):
        candidate = day + timedelta(days=offset)
        if candidate.weekday() not in (1, 4):
            continue
        if offset == 0 and (local.hour >= PREDICTION_CUTOFF_HOUR):
            continue  # an intentionally conservative cutoff, not official sales time
        return candidate
    raise RuntimeError("No draw date found")


def import_file(path: Path, incoming_file: Path, source: str = "user"):
    blob = incoming_file.read_bytes()
    parsed = parse_csv(_extract_zip_or_csv(blob), source, str(incoming_file))
    combined, added, upgraded = merge_draws(read_draws(path), parsed)
    save_draws(path, combined)
    return len(parsed), added, upgraded
