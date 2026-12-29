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
        snapshot = self.snapshot(events=[EVENT, {**EVENT, 'title':'Collective', 'source':'CommonWealth'}, {**EVENT,'title':'Private', 'source':'Private calendar'}, {**EVENT,'title':'Org','url':'https://commonwealthcollective.website/events'}, {**EVENT,'title':'No timezone','date':'2027-01-01T12:00:00'}, EVENT])
        self.assertEqual(len(snapshot['events']), 1)
        self.assertNotIn('url', snapshot['events'][0])
        text = cal.render(dt.date(2027, 1, 1), snapshot)
        self.assertNotIn('\x1b', text)
        self.assertNotIn('Collective', text)
        self.assertNotIn('Private', text)
        self.assertIn('[ 1]*', text)
        self.assertIn('> 2027-01-01 00:00', text)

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
            output = subprocess.check_output(['python3', str(SCRIPT), '--snapshot', str(path), '2027-01-01'],text=True)
            self.assertIn('Public events this month', output)
            self.assertEqual(subprocess.check_output(['python3',str(SCRIPT),'--resolve','--base','2027-01-31','next'],text=True).strip(),'2027-02-28')
            path.write_text('invalid')
            self.assertIn('snapshot unavailable or invalid',subprocess.check_output(['python3',str(SCRIPT),'--snapshot',str(path),'2027-01'],text=True))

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
