#!/usr/bin/env python3
"""Schedule Minecraft world border updates from a CSV using RCON."""

from __future__ import annotations

import argparse
import csv
import json
import logging
import os
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from mcrcon import MCRcon

DEFAULT_SCHEDULE = Path(__file__).with_name("radiusDates.csv")
DEFAULT_LOG = Path(__file__).with_name("border_scheduler.log")
DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


@dataclass(frozen=True)
class ScheduleEntry:
    when: datetime
    radius: int


@dataclass(frozen=True)
class RconConfig:
    host: str
    port: int
    password: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Apply world border sizes from a CSV at scheduled real-world times."
    )
    parser.add_argument(
        "--schedule",
        type=Path,
        default=DEFAULT_SCHEDULE,
        help=f"CSV schedule file (default: {DEFAULT_SCHEDULE.name})",
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("RCON_HOST", "localhost"),
        help="RCON host (default: localhost, or RCON_HOST env var)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("RCON_PORT", "25575")),
        help="RCON port (default: 25575, or RCON_PORT env var)",
    )
    parser.add_argument(
        "--password",
        default=os.environ.get("RCON_PASSWORD", ""),
        help="RCON password (default: RCON_PASSWORD env var)",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=DEFAULT_LOG,
        help=f"Log file path (default: {DEFAULT_LOG.name})",
    )
    parser.add_argument(
        "--discord-webhook",
        default=os.environ.get("DISCORD_WEBHOOK_URL", ""),
        help="Discord webhook URL for expansion alerts (or DISCORD_WEBHOOK_URL env var)",
    )
    return parser.parse_args()


def configure_logging(log_file: Path) -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s  %(levelname)s  %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(),
        ],
    )


def load_schedule(path: Path) -> list[ScheduleEntry]:
    entries: list[ScheduleEntry] = []
    with path.open(newline="", encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            when = datetime.strptime(row["date"], DATETIME_FORMAT)
            radius = int(round(float(row["radius"])))
            entries.append(ScheduleEntry(when=when, radius=radius))

    entries.sort(key=lambda entry: entry.when)
    logging.info("Loaded %d scheduled events from %s", len(entries), path)
    return entries


def radius_to_width(radius: int) -> int:
    """Minecraft /worldborder set takes diameter (width), not radius."""
    return radius * 2


def previous_radius(schedule: list[ScheduleEntry], entry: ScheduleEntry) -> int:
    index = schedule.index(entry)
    return schedule[index - 1].radius if index > 0 else 0


def notify_discord(webhook_url: str, message: str) -> None:
    if not webhook_url:
        return

    payload = json.dumps({"content": message}).encode("utf-8")
    request = urllib.request.Request(
        webhook_url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "INHWorldBorder/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10):
            pass
    except urllib.error.URLError:
        logging.exception("Failed to post Discord notification")


def set_border(config: RconConfig, width: int) -> str:
    command = f"/worldborder set {width}"
    with MCRcon(config.host, config.password, port=config.port) as mcr:
        response = mcr.command(command)
    return response.strip()


def wait_until(target: datetime) -> None:
    while True:
        remaining = (target - datetime.now()).total_seconds()
        if remaining <= 0:
            return
        time.sleep(min(remaining, 60))


def run_schedule(
    schedule: list[ScheduleEntry],
    config: RconConfig,
    *,
    discord_webhook: str,
) -> None:
    upcoming = [entry for entry in schedule if entry.when >= datetime.now()]
    if not upcoming:
        logging.info("No upcoming events. Exiting.")
        return

    for entry in upcoming:
        wait_seconds = (entry.when - datetime.now()).total_seconds()
        previous = previous_radius(schedule, entry)
        width = radius_to_width(entry.radius)
        previous_width = radius_to_width(previous)
        expansion = width - previous_width
        logging.info(
            "Waiting %.1fh until %s (+%d blocks wide, total width -> %d)",
            wait_seconds / 3600,
            entry.when.strftime(DATETIME_FORMAT),
            expansion,
            width,
        )
        wait_until(entry.when)

        try:
            response = set_border(config, width)
            logging.info(
                "Border width set to %d (+%d). Server said: %r",
                width,
                expansion,
                response,
            )
            notify_discord(
                discord_webhook,
                (
                    f"World border expanded by **{expansion}** blocks! "
                    f"The border is now **{width}** blocks wide."
                ),
            )
        except Exception:
            logging.exception(
                "Failed to set border width to %d (+%d)",
                width,
                expansion,
            )

    logging.info("All scheduled events complete. Exiting.")


def main() -> int:
    args = parse_args()
    configure_logging(args.log_file)

    if not args.password:
        logging.error(
            "RCON password is required. Set RCON_PASSWORD or pass --password."
        )
        return 1

    if not args.schedule.is_file():
        logging.error("Schedule file not found: %s", args.schedule)
        return 1

    config = RconConfig(host=args.host, port=args.port, password=args.password)
    schedule = load_schedule(args.schedule)
    run_schedule(schedule, config, discord_webhook=args.discord_webhook)
    return 0


if __name__ == "__main__":
    sys.exit(main())
