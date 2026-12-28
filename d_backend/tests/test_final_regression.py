import tempfile, unittest
from pathlib import Path
from d_backend.studio import Studio
from d_backend.track_coach import make_track_coaching
from d_backend.track_guides import criteria_signals
class FinalRegression(unittest.TestCase):
    def test_stance(self):
        first='政府购买增加使LM右移。'
        for revise in ['我反对IS右移。','IS右移是一个错误答案。','我不支持IS右移。']:
            for track in ('academic','professional'):
                out=make_track_coaching('Q001',track,first,revise)
                self.assertNotIn('已经重新限定',out['feedback'])
                self.assertTrue(out['concept_error'])
        good=make_track_coaching('Q001','academic',first,'IS曲线向右移，LM不变。')
        self.assertFalse(good['concept_error'])
        for refuted in ['我不支持政府购买增加使LM右移这一结论。','政府购买增加使LM右移是常见误解。']:
            self.assertFalse(make_track_coaching('Q001','academic',refuted)['concept_error'])
    def test_english_boundaries(self):
        g={'keywords':[['IS'],['LM'],['NPV'],['interest rate']]}
        self.assertEqual([v['mentioned'] for v in criteria_signals(g,'This industrial film explains NPValues and interesting rates.')],[False]*4)
        self.assertEqual([v['mentioned'] for v in criteria_signals(g,'The IS and LM models; NPV changes with INTEREST RATE.')],[True]*4)
    def test_fixed_server_group_and_profile(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            s=Studio(root/'demo.sqlite')
            try:
                profile=s.profile_id
                options={'questionCount':3,'excludeIds':['Q001','Q002'],'client_request_id':'stable-test-123'}
                _,p=s.start_session(options);sid=s.data(p)['session_id']
                self.assertEqual(s.start_session(options)[1],p)
                s.submit(p,'initial','初答');s.submit(p,'revision','重答')
                self.assertEqual(s.overview()['sessions'][0]['size'],3)
                self.assertEqual(s.overview()['sessions'][0]['ended'],None)
                self.assertTrue(s.has_open_sessions())
            finally:s.close()
            s=Studio(root/'demo.sqlite')
            try:
                self.assertEqual(profile,s.profile_id);self.assertTrue(s.has_open_sessions())
                p2=s.next_item(sid);self.assertNotEqual(p,p2);self.assertNotIn(s.data(p2)['question']['question_id'],['Q001','Q002'])
                self.assertEqual(s.next_item(sid),p2)
            finally:s.close()
            s=Studio(root/'other.sqlite')
            try:self.assertNotEqual(s.profile_id,profile)
            finally:s.close()
if __name__=='__main__':unittest.main()
