import tempfile,unittest,time,uuid
from pathlib import Path
from d_backend.studio import Studio
from d_backend.service import Problem
class TestStudio(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'trial.sqlite3';self.s=Studio(self.db)
    def tearDown(self):self.s.close();self.tmp.cleanup()
    def expect(self,code,fn,*a):
        with self.assertRaises(Problem) as err:fn(*a)
        self.assertEqual(err.exception.code,code)
    def test_chapter_and_year(self):
        self.assertEqual({q['question_id'] for q in self.s.match({'chapterId':'bodie-9-ch7','language':'en'})},{'Q018','Q052','Q175','Q176'})
        self.expect('empty_or_short_pool',self.s.start_session,{'chapterId':'bodie-9-ch7','questionCount':5})
        self.expect('unsupported_field',self.s.start_session,{'year':2025})
    def test_group_dedup_and_persistence(self):
        o=dict(client_request_id='trial-key-100',practice_mode='topic',chapterId='bodie-9-ch7',questionCount=2)
        code,p=self.s.start_session(o);self.assertEqual(code,201);self.assertEqual(self.s.start_session(o),(200,p))
        self.expect('request_conflict',self.s.start_session,{**o,'questionCount':1})
        one=self.s.data(p);sid=one['session_id'];self.assertEqual(self.s.next_item(sid),p)
        self.s.submit(p,'initial','a');self.s.submit(p,'revision','b')
        q=self.s.next_item(sid);self.assertNotEqual(q,p);self.assertEqual(q,self.s.next_item(sid));self.assertNotEqual(one['question']['question_id'],self.s.data(q)['question']['question_id'])
        self.s.close();self.s=Studio(self.db);self.assertEqual(self.s.next_item(sid),q);self.assertEqual(self.s.data(p)['revised_answer'],'b')
        self.s.finish_group(sid);self.assertTrue(self.s.data(q)['abandoned']);self.expect('abandoned',self.s.submit,q,'initial','x');self.assertEqual(self.s.data(p)['stage'],'complete')
    def test_mock_no_model_preserves_audio_and_no_fake_text(self):
        _,p=self.s.start_session({'practice_mode':'mock','questionId':'Q018'});token=uuid.uuid4().hex
        self.expect('voice_required',self.s.submit,p,'initial','invented')
        self.expect('timer_not_started',self.s.upload,p,'initial',token,'audio/wav',b'synthetic')
        dl=self.s.timer(p,'initial','answer');self.assertEqual(dl,self.s.timer(p,'initial','answer'))
        self.assertEqual(self.s.upload(p,'initial',token,'audio/wav',b'synthetic'),'queued')
        def failed():
            for i in range(150):
                clip=self.s.data(p)['recordings']['initial']
                if clip['status']=='failed':break
                time.sleep(.01)
            self.assertEqual(clip['error'],'asr_unavailable');self.assertIsNone(clip['transcript'])
            self.assertIsNone(self.s.data(p)['initial_answer'])
        failed();self.s.retry_clip(p,'initial');failed();self.expect('recording_locked',self.s.upload,p,'initial',uuid.uuid4().hex,'audio/wav',b'hello')
        _,p2=self.s.start_session({});self.expect('recording_owner',self.s.upload,p2,'initial',token,'audio/wav',b'different')
        self.expect('unsupported_audio',self.s.upload,p,'initial',token,'text/html',b'x')
        self.expect('audio_size',self.s.upload,p,'initial',token,'audio/wav',b'')
        with self.s.connect(immediate=True) as c:c.execute('UPDATE de_clip SET created=0 WHERE id=?',(token,))
        self.assertEqual(self.s.data(p)['recordings']['initial']['status'],'expired')
        self.expect('not_retryable',self.s.retry_clip,p,'initial')
    def test_upload_window(self):
        _,p=self.s.start_session({'practice_mode':'mock'});self.s.timer(p,'initial','answer')
        with self.s.connect(immediate=True) as c:c.execute('UPDATE de_item SET timers=? WHERE pid=?',('{"initial_answer":1}',p))
        self.expect('upload_window_closed',self.s.upload,p,'initial',uuid.uuid4().hex,'audio/wav',b'synthetic')
if __name__=='__main__':unittest.main()
