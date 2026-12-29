#!/usr/bin/env python3
"""Native guest's offline, public-personal-only month calendar (no networking)."""
import argparse
import datetime as dt
import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

# Release builds can supply the same pinned TZif shipped to the guest.
_TZIF = Path(__file__).resolve().parent / "tzdata/America/Los_Angeles"
if _TZIF.is_file():
    with _TZIF.open("rb") as _f:
        PACIFIC = ZoneInfo.from_file(_f, key="America/Los_Angeles")
else:
    PACIFIC = ZoneInfo("America/Los_Angeles")

SOURCE = 'Public calendar'
MONTHS = ('January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December')
MIN_YEAR, MAX_YEAR = 1900, 2100
MAX_SNAPSHOT_BYTES = 2_000_000
DEFAULT_SNAPSHOT = Path('/opt/portfolio/public-calendar.json')


def plain(value, limit=220):
    """Prevent untrusted public text from issuing terminal escape/control sequences."""
    if not isinstance(value, str):
        return ''
    return ' '.join(''.join(c for c in value if not unicodedata.category(c).startswith('C')).split())[:limit]


def timestamp(value):
    try:
        if not isinstance(value, str):
            return None
        parsed = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        return parsed.astimezone(PACIFIC) if parsed.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def public_url(value):
    try:
        if not isinstance(value, str) or any(unicodedata.category(c).startswith('C') for c in value):
            return False
        url = urlsplit(value)
        return (url.scheme == 'https' and bool(url.hostname) and url.port in (None, 443)
                and not url.username and not url.password
                and url.hostname.lower().rstrip('.') not in {'commonwealthcollective.org', 'www.commonwealthcollective.org', 'commonwealthcollective.website', 'www.commonwealthcollective.website'})
    except (ValueError, UnicodeError):
        return False


def public_snapshot(raw):
    """Consume trusted public refresh pipeline output, not arbitrary calendar credentials.

    Source filtering is defense in depth. Public verification itself happens in
    refresh_activity.py; this offline renderer cannot reverify publication.
    Return only calendar fields, never the other public activity records or URLs.
    """
    if not isinstance(raw, dict):
        raise ValueError('invalid calendar snapshot')
    statuses = raw.get('statuses', {})
    status = statuses.get(SOURCE, '') if isinstance(statuses, dict) else ''
    checked = timestamp(raw.get('checked_at'))
    mode = {'current': 'current', 'no public events': 'empty',
            'not configured · personal public calendar only': 'unconfigured',
            'unavailable · feed not published': 'unavailable'}.get(status, 'unknown')
    if not checked:
        mode = 'unknown'
    items = []
    # Unconfigured/unknown data must fail closed. On unavailable, the refresh
    # pipeline retains only explicitly curated public manual events.
    if checked and mode in {'current', 'unavailable'}:
        events = raw.get('events', [])
        if isinstance(events, list):
            for row in events[:1000]:
                if not isinstance(row, dict) or row.get('source') != SOURCE or not public_url(row.get('url')):
                    continue
                date, title = timestamp(row.get('date')), plain(row.get('title'))
                if date and title:
                    items.append((date.isoformat(), title))
    return {'checked_at': checked.isoformat() if checked else None, 'mode': mode,
            'events': [{'date': date, 'title': title} for date, title in sorted(set(items), key=lambda item: (timestamp(item[0]).astimezone(dt.timezone.utc), item[1]))[:100]]}


def load_snapshot(path):
    """Prefer a build-time narrow snapshot; also accept the public activity JSON."""
    with Path(path).open('rb') as f:
        blob = f.read(MAX_SNAPSHOT_BYTES + 1)
    if len(blob) > MAX_SNAPSHOT_BYTES:
        raise ValueError('calendar snapshot exceeds limit')
    raw = json.loads(blob)
    if not isinstance(raw, dict) or 'mode' not in raw:
        return public_snapshot(raw)
    # Validate the generated narrow format again; its origin is the immutable guest.
    checked = timestamp(raw.get('checked_at'))
    mode = raw.get('mode')
    if mode not in ('current', 'empty', 'unconfigured', 'unavailable', 'unknown'):
        raise ValueError('invalid calendar snapshot mode')
    if not checked:
        mode = 'unknown'
    events = []
    if checked and mode in ('current', 'unavailable') and isinstance(raw.get('events'), list):
        for row in raw['events'][:100]:
            if isinstance(row, dict):
                date, title = timestamp(row.get('date')), plain(row.get('title'))
                if date and title:
                    events.append({'date': date.isoformat(), 'title': title})
    return {'mode': mode, 'checked_at': checked.isoformat() if checked else None,
            'events': sorted(events, key=lambda row: (timestamp(row['date']).astimezone(dt.timezone.utc), row['title']))}


def snapshot_tsv(snapshot, *, require_pinned=False):
    """Generate narrow native Zsh renderer data with explicit DST abbreviations."""
    if require_pinned and not _TZIF.is_file():
        raise ValueError("release calendar requires the pinned America/Los_Angeles TZif")
    checked = timestamp(snapshot.get('checked_at'))
    rows = [snapshot['mode'], checked.strftime('%Y-%m-%d %H:%M:%S %Z') if checked else 'unknown']
    for event in snapshot.get('events', []):
        date = timestamp(event.get('date'))
        title = plain(event.get('title'))
        if date and title:
            rows.append(date.strftime('%Y-%m-%d %H:%M %Z') + '\t' + title)
    return '\n'.join(rows) + '\n'


def month_end(year, month):
    nxt = dt.date(year + (month == 12), 1 if month == 12 else month + 1, 1)
    return (nxt - dt.timedelta(days=1)).day


def select(value, base, today):
    """Resolve exact ISO day/month, today, next or prev, preserving day if valid."""
    if value == 'today':
        result = today
    elif value in ('next', 'prev'):
        year, month = divmod(base.year * 12 + base.month - 1 + (1 if value == 'next' else -1), 12)
        month += 1
        if not MIN_YEAR <= year <= MAX_YEAR:
            raise ValueError('calendar year outside supported range')
        result = dt.date(year, month, min(base.day, month_end(year, month)))
    elif re.fullmatch(r'[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?', value):
        result = dt.date.fromisoformat(value + '-01' if len(value) == 7 else value)
    else:
        raise ValueError('use YYYY-MM, YYYY-MM-DD, today, next or prev')
    if not MIN_YEAR <= result.year <= MAX_YEAR:
        raise ValueError(f'calendar year must be {MIN_YEAR}–{MAX_YEAR}')
    return result


def render(selected, snapshot):
    events = []
    for row in snapshot.get('events', []):
        date = timestamp(row.get('date'))
        if date and (date.year, date.month) == (selected.year, selected.month):
            events.append((date, plain(row.get('title'))))
    days = {date.day for date, _ in events}
    label = f'{MONTHS[selected.month - 1]} {selected.year}'
    lines = [f'CK Cameron / Calendar — {label}', 'Pacific Time (America/Los_Angeles) · offline public personal calendar',
             ' Mon  Tue  Wed  Thu  Fri  Sat  Sun']
    cells = ['     '] * selected.replace(day=1).weekday()
    for day in range(1, month_end(selected.year, selected.month) + 1):
        mark = '*' if day in days else ' '
        cells.append(f'[{day:2d}]{mark}' if day == selected.day else f' {day:2d} {mark}')
    while len(cells) % 7:
        cells.append('     ')
    lines.extend(''.join(cells[i:i+7]).rstrip() for i in range(0, len(cells), 7))
    lines.extend(['', f'Selected: {selected.isoformat()}    [ ] selected · * public event',
                  f'Snapshot checked: {timestamp(snapshot.get("checked_at")).strftime("%Y-%m-%d %H:%M:%S %Z") if timestamp(snapshot.get("checked_at")) else "unknown"}'])
    mode = snapshot.get('mode')
    if mode == 'unconfigured':
        lines.append('No verified public personal calendar configured.')
    elif mode == 'unavailable':
        lines.append('Public feed unavailable; only explicitly curated public entries may appear.')
    elif mode == 'unknown':
        lines.append('Public calendar snapshot unavailable or invalid.')
    if events:
        lines.append('Public events this month:')
        for date, title in events:
            lines.append(f'{">" if date.date() == selected else " "} {date:%Y-%m-%d %H:%M %Z}  {title}')
    elif mode in ('current', 'empty'):
        lines.append('No public personal events listed for this month in the offline snapshot.')
    lines.extend(['', 'usage:', 'calendar YYYY-MM[-DD] | next | prev | today'])
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('selection', nargs='?', default='today')
    parser.add_argument('--base', help='previous selected ISO date, for next/prev')
    parser.add_argument('--snapshot', type=Path, default=DEFAULT_SNAPSHOT)
    parser.add_argument('--resolve', action='store_true', help='print selected ISO date only (Zsh wrapper)')
    args = parser.parse_args(argv)
    today = dt.datetime.now(PACIFIC).date()
    try:
        base = select(args.base, today, today) if args.base else today
        selected = select(args.selection, base, today)
    except ValueError as exc:
        parser.error(str(exc))
    if args.resolve:
        print(selected.isoformat())
        return 0
    try:
        snapshot = load_snapshot(args.snapshot)
    except (OSError, ValueError, UnicodeError, TypeError):
        snapshot = {'mode': 'unknown', 'checked_at': None, 'events': []}
    print(render(selected, snapshot))
    return 0


if __name__ == '__main__':
    sys.exit(main())
