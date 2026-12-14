#!/usr/bin/env python3
"""Workflow helper for fb-group-to-page skill in e:\\FB."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from PIL import Image, ImageOps

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")


WORKSPACE_ROOT = Path(__file__).resolve().parents[4]
DEFAULT_CONFIG_PATH = WORKSPACE_ROOT / "config" / "sources.json"
DEFAULT_HISTORY_PATH = WORKSPACE_ROOT / "data" / "history.json"
DEFAULT_DRAFTS_ROOT = WORKSPACE_ROOT / "data" / "drafts"

DEFAULT_REACTION_TIERS = [
    {"name": "tier_1_5000_plus", "label": ">= 5.000", "min": 5000, "max": None},
    {"name": "tier_2_1000_to_5000", "label": "1.000 - 4.999", "min": 1000, "max": 4999},
    {"name": "tier_3_200_to_1000", "label": "200 - 999", "min": 200, "max": 999},
]

VALID_IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
UI_JUNK_LINE_RE = re.compile(
    r"^(?:[\.\u2026\s]*)(?:xem thêm|thu gọn|see more|see less)(?:\s*)$",
    re.IGNORECASE,
)
UI_JUNK_TRAILING_RE = re.compile(
    r"(?:\s*(?:\.\.\.|\u2026)?\s*(?:xem thêm|thu gọn|see more|see less))\s*$",
    re.IGNORECASE,
)
HASHTAG_RE = re.compile(r"(?<!\S)(?:#[\w\u0300-\u036f]+)+", re.UNICODE)
AND_OTHERS_RE = re.compile(
    r"^(?P<prefix>.+?)\s+(?:và|and)\s+(?P<rest>.+?)\s+(?:người khác|others?)\.?\s*$",
    re.IGNORECASE,
)
COMPACT_NUM_RE = re.compile(
    r"(?P<num>\d+(?:[.,]\d+)*)\s*(?P<unit>nghìn|nghin|triệu|trieu|tr|k|m|n)?(?![a-zA-Z\u00C0-\u1EF9])",
    re.IGNORECASE,
)
TRACKING_QUERY_KEYS = {"ref", "mibextid", "rdid", "__tn__"}


def get_timezone(tz_name: str) -> timezone | Any:
    """Resolve IANA timezone with a safe +07:00 fallback on Windows without tzdata."""
    if ZoneInfo is not None:
        try:
            return ZoneInfo(tz_name)
        except Exception:
            pass
    if tz_name in {"Asia/Ho_Chi_Minh", "Asia/Saigon", "Asia/Bangkok"}:
        return timezone(timedelta(hours=7), name=tz_name)
    if tz_name.upper() == "UTC":
        return timezone.utc
    raise ValueError(f"Unsupported timezone without tzdata: {tz_name}")


def load_json(path: Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    """Load a UTF-8 JSON file, returning a copy of default if it does not exist."""
    if not path.exists():
        if default is not None:
            return json.loads(json.dumps(default))
        raise FileNotFoundError(f"JSON file not found: {path}")
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def atomic_write_json(path: Path, data: dict[str, Any]) -> None:
    """Atomically write UTF-8 JSON to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent)
    )
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def sanitize_id(value: str) -> str:
    """Sanitize a post ID into a safe single-segment filesystem name."""
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", value.strip()).strip("_")
    if not cleaned:
        raise ValueError("post_id cannot be empty after sanitization")
    return cleaned


def natural_sort_key(path: Path) -> list[Any]:
    """Return a natural sorting key so img_2.jpg precedes img_10.jpg."""
    parts = re.split(r"(\d+)", path.name.lower())
    return [int(part) if part.isdigit() else part for part in parts]


def normalize_post_url(url: str | None) -> str:
    """Normalize a Facebook post URL by removing tracking query params and fragments."""
    if not url:
        return ""
    raw = url.strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    kept_params = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if k not in TRACKING_QUERY_KEYS and not k.startswith("__cft__")
    ]
    clean_path = parts.path.rstrip("/") or "/"
    clean_query = urlencode(kept_params)
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), clean_path, clean_query, "")
    )


def _parse_compact_number(text: str) -> int:
    """Parse a standalone Facebook reaction count like '1,2K', '3.450', or '1,5 triệu'."""
    match = COMPACT_NUM_RE.search(text)
    if not match:
        raise ValueError(f"Could not extract reaction count from: {text!r}")

    num_str = match.group("num")
    unit = (match.group("unit") or "").lower()

    if unit in {"k", "nghìn", "nghin", "n"}:
        multiplier = 1_000
    elif unit in {"m", "triệu", "trieu", "tr"}:
        multiplier = 1_000_000
    else:
        multiplier = 1

    if multiplier > 1:
        normalized = num_str.replace(",", ".")
        if normalized.count(".") > 1:
            parts = normalized.split(".")
            normalized = "".join(parts[:-1]) + "." + parts[-1]
        return int(round(float(normalized) * multiplier))

    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", num_str):
        return int(re.sub(r"[.,]", "", num_str))
    if re.fullmatch(r"\d+", num_str):
        return int(num_str)
    raise ValueError(f"Ambiguous numeric format without unit: {num_str!r}")


def parse_reactions(raw: str | int) -> int:
    """Parse Facebook reaction text (Vietnamese or English) into an integer count."""
    if isinstance(raw, bool):
        raise ValueError("Reaction count cannot be a boolean")
    if isinstance(raw, int):
        if raw < 0:
            raise ValueError("Reaction count cannot be negative")
        return raw

    text = " ".join(str(raw).split())
    if not text:
        raise ValueError("Reaction text is empty")

    and_match = AND_OTHERS_RE.match(text)
    if and_match:
        prefix = and_match.group("prefix")
        rest = and_match.group("rest")
        named_people = [item.strip() for item in prefix.split(",") if item.strip()]
        prefix_count = max(1, len(named_people))
        return prefix_count + _parse_compact_number(rest)

    return _parse_compact_number(text)


def clean_caption(raw_caption: str) -> str:
    """Normalize line endings, remove UI 'Xem thêm / See more' junk, strip hashtags, and trim spacing."""
    text = raw_caption.replace("\r\n", "\n").replace("\r", "\n")
    cleaned_lines: list[str] = []
    for line in text.split("\n"):
        if UI_JUNK_LINE_RE.match(line):
            continue
        had_non_ws = bool(line.strip())
        cleaned_line = UI_JUNK_TRAILING_RE.sub("", line)
        cleaned_line = HASHTAG_RE.sub("", cleaned_line)
        cleaned_line = re.sub(r"[ \t]{2,}", " ", cleaned_line).strip()
        if had_non_ws and not cleaned_line:
            continue
        cleaned_lines.append(cleaned_line)
    collapsed = re.sub(r"\n{3,}", "\n\n", "\n".join(cleaned_lines))
    return collapsed.strip()


def find_duplicate(
    history: dict[str, Any], post_id: str, post_url: str | None = None
) -> dict[str, Any] | None:
    """Return existing history entry if post_id or normalized post_url already exists."""
    posts = history.get("posts", {})
    if post_id in posts:
        return posts[post_id]
    norm_target = normalize_post_url(post_url)
    if norm_target:
        for entry in posts.values():
            if normalize_post_url(entry.get("post_url")) == norm_target:
                return entry
    return None


def find_matching_group(
    config: dict[str, Any], group_id: str | None = None
) -> dict[str, Any] | None:
    """Find a group entry in config/sources.json by ID or fall back to the first enabled group."""
    groups = config.get("groups", [])
    if group_id:
        for grp in groups:
            if str(grp.get("id", "")) == str(group_id):
                return grp
    for grp in groups:
        if grp.get("enabled", True):
            return grp
    return groups[0] if groups else None


def collect_sorted_images(images_dir: Path) -> list[Path]:
    """Return valid image files in natural sorted order."""
    if not images_dir.is_dir():
        raise FileNotFoundError(f"Images directory not found: {images_dir}")
    images = [
        p
        for p in images_dir.iterdir()
        if p.is_file() and p.suffix.lower() in VALID_IMAGE_EXTS
    ]
    images.sort(key=natural_sort_key)
    return images


def get_image_processing_config(config: dict[str, Any]) -> tuple[float, bool]:
    """Read image_processing settings (crop_scale, flip_horizontal) from config."""
    img_cfg = config.get("image_processing", {})
    crop_scale = float(img_cfg.get("crop_scale", 0.9))
    flip_horizontal = bool(img_cfg.get("flip_horizontal", True))
    if not (0 < crop_scale <= 1.0):
        raise ValueError(f"Invalid image_processing.crop_scale: {crop_scale}")
    return crop_scale, flip_horizontal


def process_image(
    src: Path,
    dst: Path,
    crop_scale: float = 0.9,
    flip_horizontal: bool = True,
) -> dict[str, Any]:
    """Center-crop an image to crop_scale and optionally flip horizontally (left-to-right)."""
    ext = dst.suffix.lower()
    with Image.open(src) as opened:
        img = ImageOps.exif_transpose(opened)
        orig_w, orig_h = img.size

        if 0 < crop_scale < 1.0:
            new_w = max(1, int(round(orig_w * crop_scale)))
            new_h = max(1, int(round(orig_h * crop_scale)))
            left = (orig_w - new_w) // 2
            top = (orig_h - new_h) // 2
            img = img.crop((left, top, left + new_w, top + new_h))

        if flip_horizontal:
            img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

        dst.parent.mkdir(parents=True, exist_ok=True)
        if ext in {".jpg", ".jpeg"}:
            if img.mode not in {"RGB", "L"}:
                img = img.convert("RGB")
            img.save(dst, format="JPEG", quality=92, optimize=True)
        elif ext == ".png":
            img.save(dst, format="PNG", optimize=True)
        elif ext == ".webp":
            img.save(dst, format="WEBP", quality=92)
        else:
            img.save(dst)

        processed_w, processed_h = img.size

    return {
        "file": str(dst),
        "original_size": [orig_w, orig_h],
        "processed_size": [processed_w, processed_h],
        "crop_scale": crop_scale,
        "flip_horizontal": flip_horizontal,
    }


def emit_json(payload: dict[str, Any], exit_code: int = 0) -> int:
    """Print JSON payload to stdout and return exit_code."""
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return exit_code


def classify_reaction_tier(
    count: int, config: dict[str, Any]
) -> dict[str, Any] | None:
    """Classify a reaction count into configured priority tiers (1 = highest)."""
    tiers = config.get("reaction_tiers") or DEFAULT_REACTION_TIERS
    for idx, tier in enumerate(tiers, start=1):
        min_val = int(tier["min"])
        max_val = tier.get("max")
        if count >= min_val and (max_val is None or count <= int(max_val)):
            return {
                "priority": idx,
                "name": str(tier["name"]),
                "label": str(tier.get("label") or tier["name"]),
                "min": min_val,
                "max": int(max_val) if max_val is not None else None,
            }
    return None


def cmd_select_candidates(args: argparse.Namespace) -> int:
    """Filter, deduplicate, and prioritize candidate posts across reaction tiers."""
    config = load_json(Path(args.config))
    history = load_json(Path(args.history), default={"posts": {}})
    matched_group = find_matching_group(config, args.group_id)
    min_reactions = int((matched_group or {}).get("min_reactions", 200))
    exclude_keywords = [
        kw.lower() for kw in config.get("exclude_keywords", []) if kw
    ]

    requested_count = args.count
    if requested_count is None:
        requested_count = int(config.get("limits", {}).get("max_posts_per_run", 5))
    if requested_count < 0:
        raise ValueError("--count cannot be negative")

    raw_payload = load_json(Path(args.candidates_file))
    if isinstance(raw_payload, list):
        candidates = raw_payload
    elif isinstance(raw_payload, dict) and isinstance(raw_payload.get("posts"), list):
        candidates = raw_payload["posts"]
    else:
        raise ValueError("Candidates JSON must be a list or an object with a 'posts' list")

    tiers = config.get("reaction_tiers") or DEFAULT_REACTION_TIERS
    tier_names = [str(t["name"]) for t in tiers]
    available_by_tier = {name: 0 for name in tier_names}
    selected_by_tier = {name: 0 for name in tier_names}

    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    qualifying: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for item in candidates:
        post_id = str(item.get("post_id", "")).strip()
        post_url = str(item.get("post_url", "")).strip()
        norm_url = normalize_post_url(post_url)

        if not post_id:
            rejected.append({"post_id": post_id, "reason": "missing_post_id"})
            continue

        if post_id in seen_ids or (norm_url and norm_url in seen_urls):
            rejected.append({"post_id": post_id, "reason": "duplicate_in_candidates"})
            continue

        if find_duplicate(history, post_id, post_url) is not None:
            rejected.append({"post_id": post_id, "reason": "duplicate_in_history"})
            continue

        raw_reactions = item.get("reactions_raw")
        if raw_reactions is None:
            raw_reactions = item.get("reactions")
        if raw_reactions is None:
            rejected.append({"post_id": post_id, "reason": "missing_reactions"})
            continue

        try:
            reactions_count = parse_reactions(raw_reactions)
        except ValueError as exc:
            rejected.append(
                {"post_id": post_id, "reason": "invalid_reactions", "detail": str(exc)}
            )
            continue

        if reactions_count < min_reactions:
            rejected.append(
                {
                    "post_id": post_id,
                    "reason": "below_min_reactions",
                    "reactions": reactions_count,
                }
            )
            continue

        tier_info = classify_reaction_tier(reactions_count, config)
        if tier_info is None:
            rejected.append(
                {
                    "post_id": post_id,
                    "reason": "no_matching_tier",
                    "reactions": reactions_count,
                }
            )
            continue

        cleaned = clean_caption(str(item.get("caption") or ""))
        cleaned_lower = cleaned.lower()
        matched_kw = next((kw for kw in exclude_keywords if kw in cleaned_lower), None)
        if matched_kw is not None:
            rejected.append(
                {
                    "post_id": post_id,
                    "reason": "excluded_keyword",
                    "matched_keyword": matched_kw,
                }
            )
            continue

        seen_ids.add(post_id)
        if norm_url:
            seen_urls.add(norm_url)

        enriched = dict(item)
        enriched["reactions"] = reactions_count
        enriched["reaction_tier"] = tier_info
        available_by_tier[tier_info["name"]] = (
            available_by_tier.get(tier_info["name"], 0) + 1
        )
        qualifying.append(enriched)

    qualifying.sort(
        key=lambda post: (post["reaction_tier"]["priority"], -post["reactions"])
    )
    selected = qualifying[:requested_count]
    for post in selected:
        tname = post["reaction_tier"]["name"]
        selected_by_tier[tname] = selected_by_tier.get(tname, 0) + 1

    return emit_json(
        {
            "ok": True,
            "requested_count": requested_count,
            "selected_count": len(selected),
            "available_by_tier": available_by_tier,
            "selected_by_tier": selected_by_tier,
            "selected": selected,
            "rejected": rejected,
        }
    )


def cmd_parse_reactions(args: argparse.Namespace) -> int:
    count = parse_reactions(args.raw_text)
    return emit_json({"raw": args.raw_text, "count": count})


def cmd_check_post(args: argparse.Namespace) -> int:
    history = load_json(Path(args.history), default={"posts": {}})
    existing = find_duplicate(history, args.post_id, args.post_url)
    return emit_json(
        {
            "duplicate": existing is not None,
            "post_id": args.post_id,
            "existing": existing,
        }
    )


def cmd_prepare(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    history = load_json(Path(args.history), default={"posts": {}})
    tz = get_timezone(config.get("schedule", {}).get("timezone", "Asia/Ho_Chi_Minh"))

    existing = find_duplicate(history, args.post_id, args.post_url)
    if existing is not None:
        return emit_json(
            {
                "ok": False,
                "reason": "duplicate",
                "post_id": args.post_id,
                "existing": existing,
            },
            exit_code=2,
        )

    matched_group = find_matching_group(config, args.group_id)
    min_reactions = args.min_reactions
    if min_reactions is None:
        min_reactions = int(
            (matched_group or {}).get("min_reactions", 200)
        )

    reactions_count = parse_reactions(args.reactions)
    if reactions_count < min_reactions:
        return emit_json(
            {
                "ok": False,
                "reason": "below_min_reactions",
                "post_id": args.post_id,
                "reactions": reactions_count,
                "min_reactions": min_reactions,
            },
            exit_code=2,
        )

    if args.caption_file:
        raw_caption = Path(args.caption_file).read_text(encoding="utf-8")
    else:
        raw_caption = args.caption or ""
    cleaned_caption = clean_caption(raw_caption)

    caption_lower = cleaned_caption.lower()
    for kw in config.get("exclude_keywords", []):
        if kw and kw.lower() in caption_lower:
            return emit_json(
                {
                    "ok": False,
                    "reason": "excluded_keyword",
                    "post_id": args.post_id,
                    "matched_keyword": kw,
                },
                exit_code=2,
            )

    source_images_dir = Path(args.images_dir)
    source_images = collect_sorted_images(source_images_dir)
    if not source_images:
        return emit_json(
            {
                "ok": False,
                "reason": "no_images",
                "post_id": args.post_id,
                "images_dir": str(source_images_dir),
            },
            exit_code=2,
        )

    anonymous_label = config.get("anonymous_author_label", "Thành viên ẩn danh")
    author = (args.author or "").strip() or anonymous_label

    credit_template = config.get(
        "credit_template", "Nguồn: {author}"
    )

    group_name = (args.group_name or "").strip()
    if not group_name and matched_group:
        group_name = str(matched_group.get("name", "")).strip()
    if "{group_name}" in credit_template and not group_name:
        raise ValueError("group_name is required (pass --group-name or set it in sources.json)")

    credit_line = credit_template.format(author=author, group_name=group_name)

    if cleaned_caption:
        if cleaned_caption.endswith(credit_line):
            final_caption = cleaned_caption
        else:
            final_caption = f"{cleaned_caption}\n\n{credit_line}"
    else:
        final_caption = credit_line

    safe_post_id = sanitize_id(args.post_id)
    date_folder = (args.date or datetime.now(tz).strftime("%Y-%m-%d")).strip()
    draft_dir = Path(args.drafts_root) / date_folder / safe_post_id
    dest_images_dir = draft_dir / "images"
    dest_images_dir.mkdir(parents=True, exist_ok=True)

    crop_scale, flip_horizontal = get_image_processing_config(config)

    # Stage through a temporary folder if source and destination are the same directory.
    image_details: list[dict[str, Any]] = []
    if source_images_dir.resolve() == dest_images_dir.resolve():
        with tempfile.TemporaryDirectory(dir=str(draft_dir)) as tmp_dir:
            tmp_paths: list[tuple[Path, str]] = []
            for idx, src in enumerate(source_images, start=1):
                target_name = f"{idx:02d}{src.suffix.lower()}"
                tmp_file = Path(tmp_dir) / target_name
                shutil.copy2(src, tmp_file)
                tmp_paths.append((tmp_file, target_name))
            for old_file in dest_images_dir.iterdir():
                if old_file.is_file():
                    old_file.unlink()
            final_images: list[str] = []
            for tmp_file, target_name in tmp_paths:
                dst = dest_images_dir / target_name
                detail = process_image(
                    tmp_file,
                    dst,
                    crop_scale=crop_scale,
                    flip_horizontal=flip_horizontal,
                )
                image_details.append(detail)
                final_images.append(str(dst))
    else:
        for old_file in dest_images_dir.iterdir():
            if old_file.is_file():
                old_file.unlink()
        final_images = []
        for idx, src in enumerate(source_images, start=1):
            target_name = f"{idx:02d}{src.suffix.lower()}"
            dst = dest_images_dir / target_name
            detail = process_image(
                src,
                dst,
                crop_scale=crop_scale,
                flip_horizontal=flip_horizontal,
            )
            image_details.append(detail)
            final_images.append(str(dst))

    caption_path = draft_dir / "caption.txt"
    caption_path.write_text(final_caption, encoding="utf-8")

    tier_info = classify_reaction_tier(reactions_count, config)

    image_processing_meta = {
        "crop_scale": crop_scale,
        "flip_horizontal": flip_horizontal,
        "details": image_details,
    }

    meta_path = draft_dir / "meta.json"
    meta_data = {
        "post_id": args.post_id,
        "safe_post_id": safe_post_id,
        "post_url": args.post_url,
        "author": author,
        "group_name": group_name,
        "reactions": reactions_count,
        "reaction_tier": tier_info,
        "image_count": len(final_images),
        "images": final_images,
        "image_processing": image_processing_meta,
        "caption_path": str(caption_path),
        "credit_line": credit_line,
        "prepared_at": datetime.now(tz).isoformat(timespec="seconds"),
    }
    atomic_write_json(meta_path, meta_data)

    return emit_json(
        {
            "ok": True,
            "post_id": args.post_id,
            "draft_dir": str(draft_dir),
            "caption_path": str(caption_path),
            "meta_path": str(meta_path),
            "images": final_images,
            "image_count": len(final_images),
            "image_processing": image_processing_meta,
            "reactions": reactions_count,
            "reaction_tier": tier_info,
            "credit_line": credit_line,
        }
    )


def _parse_existing_scheduled_times(
    history: dict[str, Any], tz: timezone | Any
) -> list[datetime]:
    scheduled_times: list[datetime] = []
    for entry in history.get("posts", {}).values():
        if entry.get("status") != "scheduled":
            continue
        raw_dt = entry.get("scheduled_at")
        if not raw_dt:
            continue
        try:
            dt = datetime.fromisoformat(str(raw_dt))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=tz)
            else:
                dt = dt.astimezone(tz)
            scheduled_times.append(dt)
        except ValueError:
            continue
    return scheduled_times


def cmd_next_slots(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    history = load_json(Path(args.history), default={"posts": {}})

    sched_cfg = config.get("schedule", {})
    tz_name = sched_cfg.get("timezone", "Asia/Ho_Chi_Minh")
    tz = get_timezone(tz_name)
    daily_slots = sched_cfg.get("daily_slots", ["08:00", "12:00", "19:30"])
    min_gap_minutes = int(sched_cfg.get("min_gap_minutes", 180))
    min_lead_minutes = int(sched_cfg.get("min_lead_minutes", 30))

    if args.start_from:
        now = datetime.fromisoformat(args.start_from)
        if now.tzinfo is None:
            now = now.replace(tzinfo=tz)
        else:
            now = now.astimezone(tz)
    else:
        now = datetime.now(tz)

    earliest = now + timedelta(minutes=min_lead_minutes)
    occupied = _parse_existing_scheduled_times(history, tz)
    min_gap = timedelta(minutes=min_gap_minutes)

    parsed_slots: list[tuple[int, int]] = []
    for slot_str in daily_slots:
        hour_str, minute_str = slot_str.strip().split(":")
        parsed_slots.append((int(hour_str), int(minute_str)))
    parsed_slots.sort()

    if not parsed_slots:
        raise ValueError("schedule.daily_slots cannot be empty")

    chosen: list[dict[str, str]] = []
    day_offset = 0
    max_days = max(30, args.count * 7)

    while len(chosen) < args.count and day_offset <= max_days:
        current_date = (earliest + timedelta(days=day_offset)).date()
        for hour, minute in parsed_slots:
            candidate = datetime(
                current_date.year,
                current_date.month,
                current_date.day,
                hour,
                minute,
                tzinfo=tz,
            )
            if candidate < earliest:
                continue
            if any(abs(candidate - dt) < min_gap for dt in occupied):
                continue
            occupied.append(candidate)
            chosen.append(
                {
                    "date": candidate.strftime("%Y-%m-%d"),
                    "time": candidate.strftime("%H:%M"),
                    "iso": candidate.isoformat(timespec="seconds"),
                    "display_vi": candidate.strftime("%d/%m/%Y %H:%M"),
                }
            )
            if len(chosen) >= args.count:
                break
        day_offset += 1

    return emit_json({"timezone": tz_name, "slots": chosen})


def cmd_stage_uploads(args: argparse.Namespace) -> int:
    draft_dir = Path(args.draft_dir)
    uploads_dir = Path(args.uploads_dir)
    uploads_dir.mkdir(parents=True, exist_ok=True)

    meta_path = draft_dir / "meta.json"
    if meta_path.is_file():
        meta = load_json(meta_path)
        post_id = str(meta.get("post_id") or draft_dir.name)
        safe_post_id = sanitize_id(str(meta.get("safe_post_id") or post_id))
        image_paths = [Path(p) for p in meta.get("images", [])]
        if not image_paths:
            image_paths = collect_sorted_images(draft_dir / "images")
    else:
        post_id = draft_dir.name
        safe_post_id = sanitize_id(post_id)
        image_paths = collect_sorted_images(draft_dir / "images")

    if not image_paths:
        raise FileNotFoundError(f"No images found in draft directory: {draft_dir}")

    filenames: list[str] = []
    for idx, src in enumerate(image_paths, start=1):
        if not src.is_file():
            raise FileNotFoundError(f"Draft image missing: {src}")
        filename = f"{safe_post_id}_{idx:02d}{src.suffix.lower()}"
        dst = uploads_dir / filename
        shutil.copy2(src, dst)
        filenames.append(filename)

    return emit_json(
        {
            "uploads_dir": str(uploads_dir),
            "post_id": post_id,
            "filenames": filenames,
            "count": len(filenames),
        }
    )


def cmd_mark(args: argparse.Namespace) -> int:
    config = load_json(Path(args.config))
    history_path = Path(args.history)
    history = load_json(history_path, default={"posts": {}})
    tz = get_timezone(config.get("schedule", {}).get("timezone", "Asia/Ho_Chi_Minh"))

    posts = history.setdefault("posts", {})
    entry = dict(posts.get(args.post_id, {}))
    entry["post_id"] = args.post_id
    entry["status"] = args.status
    entry["updated_at"] = datetime.now(tz).isoformat(timespec="seconds")

    optional_fields = {
        "post_url": args.post_url,
        "author": args.author,
        "group_name": args.group_name,
        "reactions": args.reactions,
        "reaction_tier": args.reaction_tier,
        "image_count": args.image_count,
        "scheduled_at": args.scheduled_at,
        "reason": args.reason,
        "draft_dir": args.draft_dir,
    }
    for key, val in optional_fields.items():
        if val is not None:
            entry[key] = val

    posts[args.post_id] = entry
    atomic_write_json(history_path, history)
    return emit_json({"ok": True, "post_id": args.post_id, "entry": entry})


def cmd_update_names(args: argparse.Namespace) -> int:
    config_path = Path(args.config)
    config = load_json(config_path)
    updated = False

    if args.group_name is not None:
        target_group = find_matching_group(config, args.group_id)
        if target_group is None:
            raise ValueError("No matching group found in config/sources.json")
        target_group["name"] = args.group_name.strip()
        updated = True

    if args.page_name is not None:
        config.setdefault("target_page", {})["name"] = args.page_name.strip()
        updated = True

    if updated:
        atomic_write_json(config_path, config)

    return emit_json(
        {
            "ok": True,
            "updated": updated,
            "groups": config.get("groups", []),
            "target_page": config.get("target_page", {}),
        }
    )


def cmd_reprocess_draft(args: argparse.Namespace) -> int:
    """Re-process images from raw_images/ into images/ for an existing draft directory."""
    config = load_json(Path(args.config))
    crop_scale, flip_horizontal = get_image_processing_config(config)

    draft_dir = Path(args.draft_dir)
    raw_images_dir = draft_dir / "raw_images"
    dest_images_dir = draft_dir / "images"
    source_images = collect_sorted_images(raw_images_dir)
    if not source_images:
        raise FileNotFoundError(f"No raw images found in: {raw_images_dir}")

    dest_images_dir.mkdir(parents=True, exist_ok=True)
    for old_file in dest_images_dir.iterdir():
        if old_file.is_file():
            old_file.unlink()

    final_images: list[str] = []
    image_details: list[dict[str, Any]] = []
    for idx, src in enumerate(source_images, start=1):
        target_name = f"{idx:02d}{src.suffix.lower()}"
        dst = dest_images_dir / target_name
        detail = process_image(
            src,
            dst,
            crop_scale=crop_scale,
            flip_horizontal=flip_horizontal,
        )
        image_details.append(detail)
        final_images.append(str(dst))

    image_processing_meta = {
        "crop_scale": crop_scale,
        "flip_horizontal": flip_horizontal,
        "details": image_details,
    }

    meta_path = draft_dir / "meta.json"
    if meta_path.is_file():
        meta_data = load_json(meta_path)
    else:
        meta_data = {"post_id": draft_dir.name}
    meta_data["images"] = final_images
    meta_data["image_count"] = len(final_images)
    meta_data["image_processing"] = image_processing_meta
    atomic_write_json(meta_path, meta_data)

    return emit_json(
        {
            "ok": True,
            "draft_dir": str(draft_dir),
            "image_count": len(final_images),
            "images": final_images,
            "image_processing": image_processing_meta,
        }
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Workflow helper for fb-group-to-page skill."
    )
    parser.add_argument("--config", default=str(DEFAULT_CONFIG_PATH))
    parser.add_argument("--history", default=str(DEFAULT_HISTORY_PATH))
    parser.add_argument("--drafts-root", default=str(DEFAULT_DRAFTS_ROOT))

    subparsers = parser.add_subparsers(dest="command", required=True)

    p_parse = subparsers.add_parser("parse-reactions", help="Parse reaction text.")
    p_parse.add_argument("raw_text")
    p_parse.set_defaults(func=cmd_parse_reactions)

    p_check = subparsers.add_parser("check-post", help="Check duplicate post in history.")
    p_check.add_argument("--post-id", required=True)
    p_check.add_argument("--post-url", default="")
    p_check.set_defaults(func=cmd_check_post)

    p_select = subparsers.add_parser(
        "select-candidates",
        help="Prioritize and select qualifying candidates by reaction tiers.",
    )
    p_select.add_argument("--candidates-file", required=True)
    p_select.add_argument("--count", type=int, default=None)
    p_select.add_argument("--group-id", default="")
    p_select.set_defaults(func=cmd_select_candidates)

    p_prep = subparsers.add_parser("prepare", help="Validate and prepare a draft post.")
    p_prep.add_argument("--post-id", required=True)
    p_prep.add_argument("--post-url", required=True)
    p_prep.add_argument("--author", default="")
    p_prep.add_argument("--group-id", default="")
    p_prep.add_argument("--group-name", default="")
    p_prep.add_argument("--reactions", required=True)
    p_prep.add_argument("--images-dir", required=True)
    p_prep.add_argument("--caption-file", default="")
    p_prep.add_argument("--caption", default="")
    p_prep.add_argument("--date", default="")
    p_prep.add_argument("--min-reactions", type=int, default=None)
    p_prep.set_defaults(func=cmd_prepare)

    p_slots = subparsers.add_parser("next-slots", help="Compute next schedule slots.")
    p_slots.add_argument("--count", type=int, default=5)
    p_slots.add_argument("--start-from", default="")
    p_slots.set_defaults(func=cmd_next_slots)

    p_stage = subparsers.add_parser(
        "stage-uploads", help="Stage draft images into browser_sandbox/uploads."
    )
    p_stage.add_argument("--draft-dir", required=True)
    p_stage.add_argument("--uploads-dir", required=True)
    p_stage.set_defaults(func=cmd_stage_uploads)

    p_mark = subparsers.add_parser("mark", help="Record post status in history.json.")
    p_mark.add_argument("--post-id", required=True)
    p_mark.add_argument(
        "--status", required=True, choices=["scheduled", "skipped", "failed"]
    )
    p_mark.add_argument("--post-url", default=None)
    p_mark.add_argument("--author", default=None)
    p_mark.add_argument("--group-name", default=None)
    p_mark.add_argument("--reactions", type=int, default=None)
    p_mark.add_argument("--reaction-tier", default=None)
    p_mark.add_argument("--image-count", type=int, default=None)
    p_mark.add_argument("--scheduled-at", default=None)
    p_mark.add_argument("--reason", default=None)
    p_mark.add_argument("--draft-dir", default=None)
    p_mark.set_defaults(func=cmd_mark)

    p_names = subparsers.add_parser(
        "update-names", help="Update group/page display names in config/sources.json."
    )
    p_names.add_argument("--group-id", default="")
    p_names.add_argument("--group-name", default=None)
    p_names.add_argument("--page-name", default=None)
    p_names.set_defaults(func=cmd_update_names)

    p_reproc = subparsers.add_parser(
        "reprocess-draft",
        help="Re-process draft images from raw_images using image_processing config.",
    )
    p_reproc.add_argument("--draft-dir", required=True)
    p_reproc.set_defaults(func=cmd_reprocess_draft)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(
            json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
