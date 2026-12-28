"""Contracts and regression checks for Studio's single-connection history snapshot."""
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from d_backend.studio import Studio


class HistorySnapshotTests(unittest.TestCase):
    def setUp(self):
        files = tempfile.TemporaryDirectory()
        self.addCleanup(files.cleanup)
        self.s = Studio(Path(files.name) / 'practice.sqlite3')
        self.addCleanup(self.s.close)

    def test_group_and_record_contract_including_audio_and_provenance(self):
        _, legacy = self.s.create()
        _, first = self.s.start_session({'questionCount': 2, 'interview_track':'academic'})
        group = self.s.data(first)['session_id']
        self.s.submit(first, 'initial', 'initial answer')
        self.s.submit(first, 'revision', 'revised answer')
        second = self.s.next_item(group)
        _, single = self.s.start_session({'questionId':'Q001'})
        self.s.finish_group(self.s.data(single)['session_id'])
        with self.s.connect(immediate=True) as c:
            c.execute("UPDATE de_item SET timers=? WHERE pid=?", ('{"initial_think":123}', first))
            c.execute("INSERT INTO de_clip(pid,phase,id,status,transcript,duration,created) VALUES (?,?,?,?,?,?,?)",
                      (first,'initial','clip-1','ready','synthetic transcript',1.25,0))
        snapshot = self.s.overview()
        records = snapshot['records']
        self.assertEqual([r['id'] for r in records], [single,second,first])
        self.assertNotIn(legacy['id'], [r['id'] for r in records])
        for record in records:
            self.assertEqual(record, self.s.data(record['id']))
        self.assertTrue(records[0]['abandoned'])
        self.assertEqual(records[-1]['recordings']['initial'], {
            'phase':'initial','id':'clip-1','status':'ready','transcript':'synthetic transcript',
            'error':None,'duration':1.25})
        s = next(g for g in snapshot['sessions'] if g['id'] == group)
        self.assertEqual(s['size'], 2)
        self.assertEqual(s['interview_track'], 'academic')
        self.assertIsNone(s['ended'])
        self.assertTrue(self.s.has_open_sessions())
        self.s.submit(second, 'initial', 'second initial')
        self.s.submit(second, 'revision', 'second revision')
        self.assertFalse(self.s.has_open_sessions())
        s = next(g for g in self.s.overview()['sessions'] if g['id'] == group)
        self.assertEqual(s['ended'], self.s.data(second)['completed_at'])

    def test_scoped_snapshot_returns_only_changed_session_and_matches_global(self):
        _, pid=self.s.start_session({'questionCount':2})
        sid=self.s.data(pid)['session_id']
        self.s.start_session({})
        self.s.submit(pid,'initial','first')
        self.s.submit(pid,'revision','second')
        self.s.next_item(sid)
        everything=self.s.overview()
        scoped=self.s.overview(sid)
        self.assertEqual(scoped['records'],[r for r in everything['records'] if r['session_id']==sid])
        self.assertEqual(scoped['sessions'],[g for g in everything['sessions'] if g['id']==sid])
        from d_backend.service import Problem
        with self.assertRaises(Problem) as missing:
            self.s.overview('0'*32)
        self.assertEqual(missing.exception.status,404)

    def test_running_leases_and_audio_cleanup_are_not_lost(self):
        _, expired = self.s.start_session({})
        _, live = self.s.start_session({})
        self.s.active.add('active-token')
        with self.s.connect(immediate=True) as c:
            for pid,token in [(expired,'stale-token'), (live,'active-token')]:
                c.execute("UPDATE practice SET stage='initial_running',attempt=?,lease_until=0 WHERE id=?",
                          (token,pid))
                c.execute("INSERT INTO coach_attempt VALUES(?,?,'initial','{}','running',0,NULL)",(token,pid))
            c.execute("INSERT INTO de_clip(pid,phase,id,status,data,created) VALUES(?,?,?,'ready',?,0)",
                      (expired,'initial','clip',b'synthetic'))
        rows={r['id']:r for r in self.s.overview()['records']}
        self.assertEqual(rows[expired]['stage'],'initial_failed')
        self.assertEqual(rows[expired]['generation_error']['code'],'generation_interrupted')
        self.assertEqual(rows[live]['stage'],'initial_running')
        self.assertEqual(rows[expired]['recordings']['initial']['status'],'expired')
        with self.s.connect() as c:
            self.assertEqual(c.execute("SELECT outcome FROM coach_attempt WHERE token='stale-token'").fetchone()[0], 'interrupted')
            self.assertIsNone(c.execute("SELECT data FROM de_clip WHERE id='clip'").fetchone()[0])

    def test_one_connection_and_constant_select_count_at_scale(self):
        connect = self.s.connect
        totals = []
        for n in [0, 100, 300]:
            while True:
                with connect() as conn:
                    count = conn.execute("SELECT count(*) FROM de_item").fetchone()[0]
                if count == n: break
                _, pid = self.s.start_session({'questionId':'Q001'})
                self.s.finish_group(self.s.data(pid)['session_id'])
            statements = []
            @contextmanager
            def traced(*args, **kwargs):
                with connect(*args, **kwargs) as conn:
                    conn.set_trace_callback(statements.append)
                    yield conn
            with patch.object(self.s,'connect',side_effect=traced) as opened:
                state = self.s.overview()
            self.assertEqual(opened.call_count, 1)
            self.assertEqual(len(state['records']), n)
            totals.append(sum(query.lstrip().upper().startswith('SELECT') for query in statements))
        self.assertEqual(totals, [3,3,3])
