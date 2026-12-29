"""Offline regression tests for the personal/public calendar boundary."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('calendar_refresh',ROOT/'scripts/refresh_activity.py')
refresh=importlib.util.module_from_spec(spec);spec.loader.exec_module(refresh)

EVENT={'title':'Public personal talk','date':'2099-01-01T09:00:00Z','url':'https://example.org/events/talk'}
FEED='https://example.org/public-events.json'
COLLECTIVE={'source':'CommonWealth','title':'Collective meeting','date':'2099-01-01T09:00:00+00:00','url':'https://commonwealthcollective.org/calendar','detail':'Organization event'}
STALE={'source':'Public calendar',**EVENT,'detail':'Previously public appearance'}

class CalendarTests(unittest.TestCase):
    def test_collective_announcements_only(self):
        data={'announcements':[{'title':'Collective notice','publish_at':EVENT['date']},{'title':'Fake','publish_at':EVENT['date'],'is_test':True}]}
        with patch.object(refresh,'get_json',return_value=data) as fetch:
            entries,events=refresh.commonwealth({'commonwealth_api':'https://commonwealthcollective.org/api/public'})
        self.assertEqual([x['title'] for x in entries],['Collective notice'])
        self.assertEqual(events,[])
        fetch.assert_called_once_with('https://commonwealthcollective.org/api/public/announcements',{'commonwealthcollective.org','www.commonwealthcollective.org'})

    def test_unverified_feed_never_fetched(self):
        with patch.object(refresh,'get_json') as fetch:
            self.assertEqual(refresh.calendar({'personal_public_events':[],'public_calendar_json':FEED}),([],[]))
            fetch.assert_not_called()

    def test_explicitly_verified_feed_and_curated_entries(self):
        curated={**EVENT,'title':'Curated appearance'}
        with patch.object(refresh,'get_json',return_value={'events':[EVENT,None,{'title':'bad'}]}) as fetch:
            _,events=refresh.calendar({'personal_public_events':[curated],'public_calendar_json':FEED,'public_calendar_verified_public':True})
        fetch.assert_called_once_with(FEED,{'example.org'})
        self.assertEqual([x['title'] for x in events],['Curated appearance','Public personal talk'])
        self.assertEqual({x['source'] for x in events},{'Public calendar'})

    def test_reject_nonpublic_url_and_collective_feed(self):
        for url in ('http://example.org/events','https://user:password@example.org/events','https://example.org/events?token=secret','https://example.org/events#secret','https://commonwealthcollective.org/api/public/events','https://commonwealthcollective.website/api/public/events'):
            with self.subTest(url=url),patch.object(refresh,'get_json') as fetch:
                with self.assertRaises(ValueError):
                    refresh.calendar({'public_calendar_json':url,'public_calendar_verified_public':True})
                fetch.assert_not_called()

    def snapshot_with(self,config,fetch_response=None,feed_error=False):
        with tempfile.TemporaryDirectory() as folder:
            config_file=Path(folder)/'sources.json';out=Path(folder)/'activity.json'
            config_file.write_text(json.dumps({'personal_public_events':[], 'public_calendar_json':None, 'public_calendar_verified_public':False,**config}))
            out.write_text(json.dumps({'entries':[],'events':[COLLECTIVE,STALE]}))
            with patch.multiple(refresh,CONFIG=config_file,OUT=out),patch.object(refresh,'github',return_value=([],[])),patch.object(refresh,'commonwealth',return_value=([],[COLLECTIVE])),patch.object(refresh,'substack',return_value=([],[])),patch.object(refresh,'linkedin',return_value=([],[])),patch.object(refresh,'get_json',return_value=fetch_response,side_effect=OSError('unavailable') if feed_error else None):
                refresh.snapshot()
            return json.loads(out.read_text())

    def test_busy_github_feed_does_not_crowd_out_other_public_sources(self):
        github=[{'source':'GitHub','title':f'Commit {n}','date':f'2026-12-27T12:{n:02}:00+00:00','url':f'https://github.com/example/repo/commit/{n}','detail':'Public commit'} for n in range(40)]
        other={**COLLECTIVE,'date':'2026-12-26T09:00:00+00:00'}
        with tempfile.TemporaryDirectory() as folder:
            config_file=Path(folder)/'sources.json';out=Path(folder)/'activity.json'
            config_file.write_text(json.dumps({'personal_public_events':[],'public_calendar_json':None,'public_calendar_verified_public':False}))
            with patch.multiple(refresh,CONFIG=config_file,OUT=out),patch.object(refresh,'github',return_value=(github,[])),patch.object(refresh,'commonwealth',return_value=([other],[])),patch.object(refresh,'substack',return_value=([],[])),patch.object(refresh,'linkedin',return_value=([],[])):
                refresh.snapshot()
            rows=json.loads(out.read_text())['entries']
        self.assertEqual(sum(row['source']=='GitHub' for row in rows),30)
        self.assertIn(other,rows)

    def test_unconfigured_clears_old_and_collective_events(self):
        snapshot=self.snapshot_with({})
        self.assertEqual(snapshot['events'],[])
        self.assertEqual(snapshot['statuses']['Public calendar'],'not configured · personal public calendar only')

    def test_configured_empty_is_distinct_from_unconfigured(self):
        snapshot=self.snapshot_with({'public_calendar_json':FEED,'public_calendar_verified_public':True}, {'events':[]})
        self.assertEqual(snapshot['events'],[])
        self.assertEqual(snapshot['statuses']['Public calendar'],'no public events')

    def test_feed_failure_never_republishes_stale_events(self):
        snapshot=self.snapshot_with({'public_calendar_json':FEED,'public_calendar_verified_public':True,'personal_public_events':[EVENT]},feed_error=True)
        self.assertEqual([x['title'] for x in snapshot['events']],['Public personal talk'])
        self.assertEqual(snapshot['statuses']['Public calendar'],'unavailable · feed not published')
        self.assertNotEqual(snapshot['events'],[COLLECTIVE,STALE])

    def test_public_feed_past_events_not_upcoming(self):
        snapshot=self.snapshot_with({'public_calendar_json':FEED,'public_calendar_verified_public':True},{'events':[{**EVENT,'date':'2001-01-01T00:00:00Z'}]})
        self.assertEqual(snapshot['events'],[])
        self.assertEqual(snapshot['statuses']['Public calendar'],'no public events')

if __name__=='__main__':unittest.main()
