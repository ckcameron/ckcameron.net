import datetime as dt
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/zsh/calendar.py'
spec = importlib.util.spec_from_file_location('guest_calendar', SCRIPT)
cal = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cal)
CHECKED = '2026-12-27T20:00:00Z'
EVENT = {'source': 'Public calendar', 'title': 'Talk\x1b[31m\x00', 'date': '2027-01-01T01:00:00+01:00', 'url': 'https://example.org/event'}

class CalendarTest(unittest.TestCase):
    def snapshot(self, status='current', events=None):
        return cal.public_snapshot({'checked_at': CHECKED, 'statuses': {'Public calendar': status}, 'events': events or [], 'entries': [EVENT]})

    def test_grid_leap_year_and_selected(self):
        text = cal.render(dt.date(2028, 2, 29), self.snapshot())
        self.assertIn('February 2028', text)
        self.assertIn('[29]', text)
        self.assertNotIn(' 30 ', text)
        self.assertIn('No public personal events listed', text)

    def test_selection_state_and_bounds(self):
        today = dt.date(2026, 12, 28)
        jan = dt.date(2028, 1, 31)
        self.assertEqual(cal.select('next', jan, today), dt.date(2028, 2, 29))
        self.assertEqual(cal.select('prev', dt.date(2027, 1, 10), today), dt.date(2026, 12, 10))
        self.assertEqual(cal.select('today', jan, today), today)
        self.assertEqual(cal.select('2027-03', jan, today), dt.date(2027, 3, 1))
        for value in ('2027-02-29', '2027-03-0', '0000-01', '2101-01', 'rm -rf'):
            with self.assertRaises(ValueError): cal.select(value, jan, today)

    def test_public_filter_and_terminal_control_removal(self):
        snapshot = self.snapshot(events=[EVENT, {**EVENT, 'title':'Collective', 'source':'CommonWealth'}, {**EVENT,'title':'Private', 'source':'Private calendar'}, {**EVENT,'title':'Org','url':'https://commonwealthcollective.org/events'}, {**EVENT,'title':'Legacy Org','url':'https://commonwealthcollective.website/events'}, {**EVENT,'title':'No timezone','date':'2027-01-01T12:00:00'}, EVENT])
        self.assertEqual(len(snapshot['events']), 1)
        self.assertNotIn('url', snapshot['events'][0])
        text = cal.render(dt.date(2026, 12, 31), snapshot)
        self.assertNotIn('\x1b', text)
        self.assertNotIn('Collective', text)
        self.assertNotIn('Private', text)
        self.assertIn('[31]*', text)
        self.assertIn('> 2026-12-31 16:00 PST', text)

    def test_unconfigured_and_unknown_fail_closed(self):
        for mode in ('not configured · personal public calendar only', 'bad'):
            data = self.snapshot(mode, [EVENT])
            self.assertEqual(data['events'], [])
        self.assertIn('No verified public personal calendar configured',cal.render(dt.date(2027,1,1),self.snapshot('not configured · personal public calendar only')))
        self.assertIn('Public feed unavailable',cal.render(dt.date(2027,1,1),self.snapshot('unavailable · feed not published')))

    def test_generated_snapshot_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'data.json'
            path.write_text(json.dumps(self.snapshot(events=[EVENT])))
            output = subprocess.check_output(['python3', str(SCRIPT), '--snapshot', str(path), '2026-12-31'],text=True)
            self.assertIn('Public events this month', output)
            self.assertEqual(subprocess.check_output(['python3',str(SCRIPT),'--resolve','--base','2027-01-31','next'],text=True).strip(),'2027-02-28')
            path.write_text('invalid')
            self.assertIn('snapshot unavailable or invalid',subprocess.check_output(['python3',str(SCRIPT),'--snapshot',str(path),'2027-01'],text=True))

    def test_pacific_boundary_and_dst(self):
        events = [{**EVENT, 'title': name, 'date': raw} for name, raw in (
            ('Winter midnight UTC', '2027-01-01T00:00:00Z'),
            ('Summer midnight UTC', '2027-07-01T00:00:00Z'),
            ('Spring before', '2027-03-14T09:59:00Z'),
            ('Spring after', '2027-03-14T10:00:00Z'),
            ('Fall before', '2027-11-07T08:30:00Z'),
            ('Fall after', '2027-11-07T09:30:00Z'))]
        snapshot = self.snapshot(events=events)
        tsv = cal.snapshot_tsv(snapshot)
        for line in ('2026-12-31 16:00 PST\tWinter midnight UTC',
                     '2027-06-30 17:00 PDT\tSummer midnight UTC',
                     '2027-03-14 01:59 PST\tSpring before',
                     '2027-03-14 03:00 PDT\tSpring after',
                     '2027-11-07 01:30 PDT\tFall before',
                     '2027-11-07 01:30 PST\tFall after'):
            self.assertIn(line, tsv)
        self.assertLess(tsv.index('Fall before'), tsv.index('Fall after'))
        self.assertIn('2026-12-27 12:00:00 PST', tsv)
        self.assertIn('[30]*', cal.render(dt.date(2027, 6, 30), snapshot))
        self.assertIn('Pacific Time', cal.render(dt.date(2027, 6, 30), snapshot))

    def test_web_month_keys_and_event_time(self):
        import sys
        from unittest.mock import patch
        script = ROOT / 'scripts/build_site.py'
        spec = importlib.util.spec_from_file_location('calendar_site_builder', script)
        site = importlib.util.module_from_spec(spec)
        # The site builder's top-level rendering is intentionally not persisted.
        with patch.object(sys, 'path', [str(ROOT / 'scripts'), *sys.path]), patch.object(Path, 'write_text'):
            spec.loader.exec_module(site)
        site.A = {'checked_at': '2027-01-01T00:00:00Z', 'statuses': {'Public calendar': 'current'},
                  'events': [EVENT], 'entries': [{**EVENT, 'source': 'GitHub', 'detail': 'Public commit'}]}
        self.assertIn('data-date="2026-12-31"', site.calendar())
        self.assertIn('31 Dec 2026 16:00 PST', site.calendar())
        self.assertIn('data-date="2026-12-31"', site.activity(('GitHub',), 'test', 'Updates'))
        self.assertIn('data-month="2026-12"', site.calendar_workbench())
        self.assertIn('Dates use Pacific Time', site.calendar_workbench())

    def test_native_zsh_renderer_matches_reference(self):
        # Native browser smoke independently tests the exact shipped guest.
        import shutil
        shell=shutil.which('zsh')
        if shell:
            result=subprocess.check_output([shell,'-fc','source "$1"; calendar 2024-02-29; calendar next; calendar prev', 'calendar-test', str(ROOT/'scripts/zsh/calendar.zsh')],text=True)
            self.assertIn('March 2024',result)
            self.assertEqual(result.count('Selected: 2024-02-29'),2)
            self.assertIn('[29]',result)

if __name__ == '__main__': unittest.main()
