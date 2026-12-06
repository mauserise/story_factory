#!/usr/bin/env python3
"""
$0 Kaggle-Ready YouTube Outlier Scanner (YOUTUBE_OUTLIER_ANALYSIS_AND_REMIX_V1)

Scans competitor YouTube channels listed in `config/competitor_channels.txt` using
`yt-dlp` and Python standard library only (zero paid SaaS APIs, zero Browser Agent).

For each channel URL:
  1. Fetches recent uploads via `yt-dlp --flat-playlist`.
  2. Filters out Shorts (duration < 180s) and videos older than 180 days.
  3. Computes baseline median views across the last 10-20 qualifying long-form videos.
  4. Calculates `outlier_score = video_views / channel_baseline_median_views`.
  5. Flags candidates with `outlier_score >= 3.0x` (Strong >= 5.0x, Extreme >= 10.0x).
  6. Enriches flagged candidates via `yt-dlp` metadata extraction to obtain exact
     `upload_date`, `vph`, `channel_follower_count`, and `like_to_view_ratio`
     (helping surface `Execution_Gap` high-opportunity targets).
  7. Saves results sorted by `outlier_score` descending to `outliers_report.json`.

Kaggle Notebook Quickstart:
  !pip install -q yt-dlp
  !python3 scripts/outlier_scanner.py \
      --channels config/competitor_channels.txt \
      --output outliers_report.json
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


MODULE_ID = "YOUTUBE_OUTLIER_ANALYSIS_AND_REMIX_V1"
DEFAULT_CHANNELS_FILE = "config/competitor_channels.txt"
DEFAULT_OUTPUT_FILE = "outliers_report.json"
DEFAULT_MIN_DURATION_SEC = 180
DEFAULT_MAX_AGE_DAYS = 180
DEFAULT_BASELINE_MIN = 10
DEFAULT_BASELINE_MAX = 20
DEFAULT_MIN_COMPUTABLE_VIDEOS = 3
DEFAULT_OUTLIER_THRESHOLD = 3.0
DEFAULT_FETCH_LIMIT = 35
DEFAULT_SLEEP_SECONDS = 2.5
DEFAULT_TIMEOUT_SECONDS = 90
EXECUTION_GAP_LIKE_RATIO_HINT = 0.025
MEGA_CHANNEL_SUBS_LIMIT = 1_000_000


def resolve_yt_dlp_cmd() -> list[str] | None:
    """Return the command prefix to invoke yt-dlp, or None if unavailable."""
    binary = shutil.which("yt-dlp")
    if binary:
        return [binary]
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "yt_dlp", "--version"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if proc.returncode == 0:
            return [sys.executable, "-m", "yt_dlp"]
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def load_channel_urls(channels_path: Path) -> list[str]:
    """Read non-empty, non-comment channel URLs from a text file."""
    if not channels_path.exists():
        raise FileNotFoundError(f"Channels file not found: {channels_path}")
    urls: list[str] = []
    seen: set[str] = set()
    for raw_line in channels_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # Allow inline comments separated by whitespace + '#'
        if " #" in line:
            line = line.split(" #", 1)[0].strip()
        if line and line not in seen:
            seen.add(line)
            urls.append(line)
    return urls


def normalize_channel_url(url: str) -> str:
    """Ensure a YouTube channel URL targets the long-form `/videos` tab."""
    cleaned = url.strip().rstrip("/")
    parsed = urlparse(cleaned)
    path_lower = parsed.path.rstrip("/").lower()
    if not parsed.scheme:
        cleaned = f"https://{cleaned}"
        parsed = urlparse(cleaned)
        path_lower = parsed.path.rstrip("/").lower()

    if "watch" in path_lower or "playlist" in path_lower:
        return cleaned

    tab_suffixes = ("/videos", "/streams", "/shorts", "/playlists", "/featured", "/live")
    if any(path_lower.endswith(suffix) for suffix in tab_suffixes):
        return cleaned

    return f"{cleaned}/videos"


def parse_publish_datetime(entry: dict[str, Any]) -> dt.datetime | None:
    """Extract a UTC publish datetime from yt-dlp metadata fields if present."""
    for key in ("release_timestamp", "timestamp"):
        val = entry.get(key)
        if isinstance(val, (int, float)) and val > 0:
            try:
                return dt.datetime.fromtimestamp(val, tz=dt.timezone.utc)
            except (OverflowError, OSError, ValueError):
                continue

    upload_date = entry.get("upload_date")
    if isinstance(upload_date, str) and len(upload_date) == 8 and upload_date.isdigit():
        try:
            return dt.datetime.strptime(upload_date, "%Y%m%d").replace(tzinfo=dt.timezone.utc)
        except ValueError:
            return None
    return None


def classify_outlier_tier(score: float) -> str:
    """Map an outlier multiplier to protocol tier labels."""
    if score >= 10.0:
        return "EXTREME (>=10.0x)"
    if score >= 5.0:
        return "STRONG (>=5.0x)"
    if score >= 3.0:
        return "OUTLIER (>=3.0x)"
    return "BELOW_THRESHOLD"


def compute_like_to_view_ratio(like_count: Any, view_count: Any) -> float | None:
    """Return like_count / view_count rounded to 5 decimals, or None if unavailable."""
    if not isinstance(like_count, (int, float)) or not isinstance(view_count, (int, float)):
        return None
    if like_count < 0 or view_count <= 0:
        return None
    return round(float(like_count) / float(view_count), 5)


def build_video_url(entry: dict[str, Any]) -> str:
    """Construct a canonical YouTube watch URL from a yt-dlp entry."""
    webpage = entry.get("webpage_url")
    if isinstance(webpage, str) and webpage.startswith("http"):
        return webpage
    url = entry.get("url")
    if isinstance(url, str) and url.startswith("http"):
        return url
    vid_id = entry.get("id") or url
    if isinstance(vid_id, str) and vid_id:
        return f"https://www.youtube.com/watch?v={vid_id}"
    return ""


def flatten_entries(raw_entries: Any) -> list[dict[str, Any]]:
    """Flatten nested playlist/tab entries returned by yt-dlp."""
    flat: list[dict[str, Any]] = []
    if not isinstance(raw_entries, list):
        return flat
    for item in raw_entries:
        if not isinstance(item, dict):
            continue
        nested = item.get("entries")
        if isinstance(nested, list):
            flat.extend(flatten_entries(nested))
        else:
            flat.append(item)
    return flat


def run_yt_dlp_json(
    yt_dlp_cmd: list[str],
    args: list[str],
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> tuple[dict[str, Any] | None, str | None]:
    """Execute yt-dlp returning parsed JSON dict or (None, error_message)."""
    cmd = yt_dlp_cmd + args
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return None, f"yt-dlp timed out after {timeout}s"
    except OSError as exc:
        return None, f"Failed to execute yt-dlp: {exc}"

    stdout = (proc.stdout or "").strip()
    stderr = (proc.stderr or "").strip()

    if not stdout:
        err_detail = stderr.splitlines()[-1] if stderr else f"exit code {proc.returncode}"
        return None, f"yt-dlp returned no data ({err_detail})"

    # If multiple JSON lines were emitted, prefer the last valid JSON object.
    for candidate in (stdout, *reversed(stdout.splitlines())):
        candidate = candidate.strip()
        if not candidate.startswith("{"):
            continue
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return data, None
        except json.JSONDecodeError:
            continue

    return None, "Failed to parse JSON output from yt-dlp"


def fetch_channel_flat(
    yt_dlp_cmd: list[str],
    channel_url: str,
    fetch_limit: int,
    timeout: int,
) -> tuple[dict[str, Any] | None, str | None]:
    """Fetch recent channel uploads quickly using `--flat-playlist`."""
    target_url = normalize_channel_url(channel_url)
    args = [
        "--flat-playlist",
        "--dump-single-json",
        "--no-warnings",
        "--ignore-errors",
        "--playlist-end",
        str(fetch_limit),
        "--extractor-args",
        "youtubetab:approximate_date",
        target_url,
    ]
    return run_yt_dlp_json(yt_dlp_cmd, args, timeout=timeout)


def fetch_video_metadata(
    yt_dlp_cmd: list[str],
    video_url: str,
    timeout: int,
) -> tuple[dict[str, Any] | None, str | None]:
    """Fetch full single-video metadata (without downloading media)."""
    args = [
        "--skip-download",
        "--dump-single-json",
        "--no-warnings",
        video_url,
    ]
    return run_yt_dlp_json(yt_dlp_cmd, args, timeout=timeout)


def analyze_channel_entries(
    channel_data: dict[str, Any],
    source_url: str,
    *,
    now: dt.datetime,
    min_duration: int = DEFAULT_MIN_DURATION_SEC,
    max_age_days: int = DEFAULT_MAX_AGE_DAYS,
    baseline_min: int = DEFAULT_BASELINE_MIN,
    baseline_max: int = DEFAULT_BASELINE_MAX,
    min_computable: int = DEFAULT_MIN_COMPUTABLE_VIDEOS,
    threshold: float = DEFAULT_OUTLIER_THRESHOLD,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """
    Filter channel uploads, compute baseline median views (10-20 long-form uploads),
    and return `(channel_summary, candidate_outliers)`.
    """
    entries = flatten_entries(channel_data.get("entries"))
    channel_name = (
        channel_data.get("channel")
        or channel_data.get("uploader")
        or channel_data.get("title")
        or source_url
    )
    channel_subs = channel_data.get("channel_follower_count")

    qualifying: list[dict[str, Any]] = []
    skipped_shorts = 0
    skipped_old = 0
    skipped_invalid = 0

    for entry in entries:
        live_status = entry.get("live_status")
        if live_status in {"is_upcoming", "is_live"}:
            skipped_invalid += 1
            continue

        duration = entry.get("duration")
        if isinstance(duration, (int, float)) and duration < min_duration:
            skipped_shorts += 1
            continue

        view_count = entry.get("view_count")
        if not isinstance(view_count, (int, float)) or view_count <= 0:
            skipped_invalid += 1
            continue

        published_dt = parse_publish_datetime(entry)
        age_days: float | None = None
        if published_dt is not None:
            age_days = round((now - published_dt).total_seconds() / 86400.0, 2)
            if age_days > max_age_days:
                skipped_old += 1
                continue

        qualifying.append(
            {
                "entry": entry,
                "view_count": int(view_count),
                "duration": int(duration) if isinstance(duration, (int, float)) else None,
                "published_dt": published_dt,
                "age_days": age_days,
            }
        )

    window = qualifying[:baseline_max]
    sample_size = len(window)

    summary: dict[str, Any] = {
        "channel": channel_name,
        "source_url": source_url,
        "channel_subscribers": channel_subs,
        "fetched_entries": len(entries),
        "skipped_shorts": skipped_shorts,
        "skipped_older_than_window": skipped_old,
        "skipped_invalid": skipped_invalid,
        "baseline_sample_size": sample_size,
        "baseline_confidence": (
            "full (10-20)"
            if sample_size >= baseline_min
            else ("low (<10)" if sample_size >= min_computable else "insufficient")
        ),
        "channel_baseline_median_views": None,
        "outliers_flagged": 0,
        "status": "ok",
        "error": None,
    }

    if sample_size < min_computable:
        summary["status"] = "skipped_insufficient_videos"
        summary["error"] = (
            f"Only {sample_size} qualifying long-form video(s) within {max_age_days} days "
            f"(minimum required: {min_computable})."
        )
        return summary, []

    median_views = float(statistics.median(item["view_count"] for item in window))
    summary["channel_baseline_median_views"] = round(median_views, 2)
    if median_views <= 0:
        summary["status"] = "skipped_zero_baseline"
        return summary, []

    candidates: list[dict[str, Any]] = []
    for item in window:
        entry = item["entry"]
        views = item["view_count"]
        score = round(views / median_views, 2)
        if score < threshold:
            continue

        published_dt = item["published_dt"]
        age_days = item["age_days"]
        vph: float | None = None
        upload_date_iso: str | None = None
        if published_dt is not None:
            age_hours = max((now - published_dt).total_seconds() / 3600.0, 1.0)
            vph = round(views / age_hours, 2)
            upload_date_iso = published_dt.strftime("%Y-%m-%d")

        like_count = entry.get("like_count")
        like_ratio = compute_like_to_view_ratio(like_count, views)
        subs = entry.get("channel_follower_count") or channel_subs

        candidates.append(
            {
                "video_id": entry.get("id") or "",
                "title": (entry.get("title") or "").strip(),
                "url": build_video_url(entry),
                "channel": entry.get("channel") or entry.get("uploader") or channel_name,
                "channel_url": source_url,
                "channel_subscribers": subs,
                "upload_date": upload_date_iso,
                "age_days": age_days,
                "duration_seconds": item["duration"],
                "view_count": views,
                "channel_baseline_median_views": round(median_views, 2),
                "baseline_sample_size": sample_size,
                "outlier_score": score,
                "outlier_tier": classify_outlier_tier(score),
                "vph": vph,
                "like_count": int(like_count) if isinstance(like_count, (int, float)) else None,
                "like_to_view_ratio": like_ratio,
                "execution_gap_hint": (
                    like_ratio is not None and like_ratio < EXECUTION_GAP_LIKE_RATIO_HINT
                ),
                "size_matching_note": (
                    "MEGA_CHANNEL (>1M subs): format extraction only per Size_Matching_Rule"
                    if isinstance(subs, (int, float)) and subs > MEGA_CHANNEL_SUBS_LIMIT
                    else "OK_OR_UNKNOWN_VERIFY_SUBS"
                ),
                "metadata_enriched": False,
            }
        )

    summary["outliers_flagged"] = len(candidates)
    return summary, candidates


def enrich_candidate(
    yt_dlp_cmd: list[str],
    candidate: dict[str, Any],
    *,
    now: dt.datetime,
    min_duration: int,
    max_age_days: int,
    threshold: float,
    timeout: int,
) -> dict[str, Any] | None:
    """
    Enrich a flagged candidate with single-video metadata (likes, exact upload date,
    subscriber count, duration). Returns None if exact metadata violates Short or
    Recency filters; falls back to flat metadata on transient yt-dlp error.
    """
    video_url = candidate.get("url")
    if not video_url:
        return candidate

    meta, err = fetch_video_metadata(yt_dlp_cmd, video_url, timeout=timeout)
    if err or not meta:
        candidate["enrichment_warning"] = err or "Metadata fetch failed"
        return candidate

    duration = meta.get("duration")
    if isinstance(duration, (int, float)):
        if duration < min_duration:
            return None
        candidate["duration_seconds"] = int(duration)

    published_dt = parse_publish_datetime(meta)
    if published_dt is not None:
        age_days = round((now - published_dt).total_seconds() / 86400.0, 2)
        if age_days > max_age_days:
            return None
        candidate["upload_date"] = published_dt.strftime("%Y-%m-%d")
        candidate["age_days"] = age_days

    views = meta.get("view_count")
    if isinstance(views, (int, float)) and views > 0:
        candidate["view_count"] = int(views)
        median = candidate["channel_baseline_median_views"]
        if median and median > 0:
            new_score = round(float(views) / float(median), 2)
            if new_score < threshold:
                return None
            candidate["outlier_score"] = new_score
            candidate["outlier_tier"] = classify_outlier_tier(new_score)

    if published_dt is not None and candidate.get("view_count"):
        age_hours = max((now - published_dt).total_seconds() / 3600.0, 1.0)
        candidate["vph"] = round(candidate["view_count"] / age_hours, 2)

    like_count = meta.get("like_count")
    if isinstance(like_count, (int, float)):
        candidate["like_count"] = int(like_count)
    like_ratio = compute_like_to_view_ratio(candidate.get("like_count"), candidate.get("view_count"))
    candidate["like_to_view_ratio"] = like_ratio
    candidate["execution_gap_hint"] = (
        like_ratio is not None and like_ratio < EXECUTION_GAP_LIKE_RATIO_HINT
    )

    subs = meta.get("channel_follower_count")
    if isinstance(subs, (int, float)):
        candidate["channel_subscribers"] = int(subs)
        candidate["size_matching_note"] = (
            "MEGA_CHANNEL (>1M subs): format extraction only per Size_Matching_Rule"
            if subs > MEGA_CHANNEL_SUBS_LIMIT
            else "WITHIN_NON_MEGA_CAP (verify 0.2x-5x target)"
        )

    if meta.get("title"):
        candidate["title"] = str(meta["title"]).strip()
    if meta.get("channel") or meta.get("uploader"):
        candidate["channel"] = str(meta.get("channel") or meta.get("uploader")).strip()

    candidate["metadata_enriched"] = True
    return candidate


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="$0 Kaggle-ready YouTube Outlier Scanner using yt-dlp."
    )
    parser.add_argument(
        "--channels",
        default=DEFAULT_CHANNELS_FILE,
        help=f"Path to competitor channels list (default: {DEFAULT_CHANNELS_FILE})",
    )
    parser.add_argument(
        "--output",
        default=DEFAULT_OUTPUT_FILE,
        help=f"Path to output JSON report (default: {DEFAULT_OUTPUT_FILE})",
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=DEFAULT_OUTLIER_THRESHOLD,
        help=f"Minimum Outlier_Score multiplier (default: {DEFAULT_OUTLIER_THRESHOLD})",
    )
    parser.add_argument(
        "--min-duration",
        type=int,
        default=DEFAULT_MIN_DURATION_SEC,
        help=f"Exclude Shorts shorter than N seconds (default: {DEFAULT_MIN_DURATION_SEC})",
    )
    parser.add_argument(
        "--max-age-days",
        type=int,
        default=DEFAULT_MAX_AGE_DAYS,
        help=f"Recency window in days (default: {DEFAULT_MAX_AGE_DAYS})",
    )
    parser.add_argument(
        "--window-size",
        type=int,
        default=DEFAULT_BASELINE_MAX,
        help=f"Max recent long-form videos for baseline median (default: {DEFAULT_BASELINE_MAX})",
    )
    parser.add_argument(
        "--fetch-limit",
        type=int,
        default=DEFAULT_FETCH_LIMIT,
        help=f"Number of recent uploads to fetch per channel before filtering (default: {DEFAULT_FETCH_LIMIT})",
    )
    parser.add_argument(
        "--sleep",
        type=float,
        default=DEFAULT_SLEEP_SECONDS,
        help=f"Rate-limit sleep in seconds between yt-dlp requests (default: {DEFAULT_SLEEP_SECONDS})",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"Per-request yt-dlp timeout in seconds (default: {DEFAULT_TIMEOUT_SECONDS})",
    )
    parser.add_argument(
        "--skip-enrich",
        action="store_true",
        help="Skip per-video metadata enrichment (faster, but omits like_to_view_ratio).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    channels_path = Path(args.channels)
    output_path = Path(args.output)

    try:
        channel_urls = load_channel_urls(channels_path)
    except FileNotFoundError as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    now = dt.datetime.now(tz=dt.timezone.utc)
    if not channel_urls:
        print(
            f"[INFO] No active channel URLs found in {channels_path}. "
            "Add 10-20 competitor URLs (uncommented, one per line) and re-run."
        )
        empty_report = {
            "generated_at": now.isoformat(),
            "module": MODULE_ID,
            "config": {
                "channels_file": str(channels_path),
                "min_duration_seconds": args.min_duration,
                "max_age_days": args.max_age_days,
                "baseline_window_max": args.window_size,
                "min_outlier_threshold": args.threshold,
            },
            "summary": {
                "channels_scanned": 0,
                "channels_succeeded": 0,
                "channels_failed": 0,
                "total_outliers_found": 0,
            },
            "channel_summaries": [],
            "outliers": [],
        }
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(empty_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"[INFO] Wrote empty report -> {output_path}")
        return 0

    yt_dlp_cmd = resolve_yt_dlp_cmd()
    if not yt_dlp_cmd:
        print(
            "[ERROR] yt-dlp is not installed or not on PATH. "
            "Install it with: pip install -q yt-dlp",
            file=sys.stderr,
        )
        return 1

    all_outliers: list[dict[str, Any]] = []
    channel_summaries: list[dict[str, Any]] = []
    channels_succeeded = 0
    channels_failed = 0

    print(
        f"=== {MODULE_ID} ===\n"
        f"Scanning {len(channel_urls)} channel(s) | "
        f"Shorts < {args.min_duration}s excluded | Recency <= {args.max_age_days}d | "
        f"Threshold >= {args.threshold}x"
    )

    for idx, url in enumerate(channel_urls, start=1):
        print(f"\n[{idx}/{len(channel_urls)}] Scanning: {url}")
        try:
            channel_data, err = fetch_channel_flat(
                yt_dlp_cmd,
                url,
                fetch_limit=max(args.fetch_limit, args.window_size),
                timeout=args.timeout,
            )
            if err or not channel_data:
                channels_failed += 1
                print(f"  [WARN] Skipping channel due to error: {err}")
                channel_summaries.append(
                    {
                        "channel": url,
                        "source_url": url,
                        "status": "error",
                        "error": err or "Unknown yt-dlp error",
                    }
                )
            else:
                summary, candidates = analyze_channel_entries(
                    channel_data,
                    url,
                    now=now,
                    min_duration=args.min_duration,
                    max_age_days=args.max_age_days,
                    baseline_max=args.window_size,
                    threshold=args.threshold,
                )

                verified_outliers: list[dict[str, Any]] = []
                for cand in candidates:
                    if args.skip_enrich:
                        verified_outliers.append(cand)
                        continue
                    if args.sleep > 0:
                        time.sleep(args.sleep)
                    enriched = enrich_candidate(
                        yt_dlp_cmd,
                        cand,
                        now=now,
                        min_duration=args.min_duration,
                        max_age_days=args.max_age_days,
                        threshold=args.threshold,
                        timeout=args.timeout,
                    )
                    if enriched is not None:
                        verified_outliers.append(enriched)

                summary["outliers_flagged"] = len(verified_outliers)
                channel_summaries.append(summary)
                all_outliers.extend(verified_outliers)
                channels_succeeded += 1

                print(
                    f"  [OK] {summary['channel']} | baseline_n={summary['baseline_sample_size']} "
                    f"| median={summary['channel_baseline_median_views']} "
                    f"| outliers(>={args.threshold}x)={len(verified_outliers)}"
                )
        except Exception as exc:  # noqa: BLE001 — guarantee Kaggle batch never aborts mid-run
            channels_failed += 1
            print(f"  [WARN] Unexpected error on {url}: {exc}")
            channel_summaries.append(
                {
                    "channel": url,
                    "source_url": url,
                    "status": "error",
                    "error": str(exc),
                }
            )

        if idx < len(channel_urls) and args.sleep > 0:
            time.sleep(args.sleep)

    all_outliers.sort(
        key=lambda row: (
            row.get("outlier_score") or 0.0,
            row.get("vph") or 0.0,
            row.get("view_count") or 0,
        ),
        reverse=True,
    )

    report = {
        "generated_at": now.isoformat(),
        "module": MODULE_ID,
        "config": {
            "channels_file": str(channels_path),
            "min_duration_seconds": args.min_duration,
            "max_age_days": args.max_age_days,
            "baseline_window_target": f"{DEFAULT_BASELINE_MIN}-{args.window_size}",
            "min_outlier_threshold": args.threshold,
            "enriched_video_metadata": not args.skip_enrich,
        },
        "summary": {
            "channels_scanned": len(channel_urls),
            "channels_succeeded": channels_succeeded,
            "channels_failed": channels_failed,
            "total_outliers_found": len(all_outliers),
        },
        "channel_summaries": channel_summaries,
        "outliers": all_outliers,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(
        f"\n=== SCAN COMPLETE ===\n"
        f"Channels: {channels_succeeded}/{len(channel_urls)} succeeded ({channels_failed} failed)\n"
        f"Outliers found (>= {args.threshold}x): {len(all_outliers)}\n"
        f"Saved report -> {output_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
