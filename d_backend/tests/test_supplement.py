import json,os,sys,tempfile,threading,unittest,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch
from collections import Counter
from d_backend.question_bank import load_questions
from d_backend.supplement import public_recommendation,_public_material
from c_knowledge.finance_case_supplement import is_whitelisted_material
from d_backend.studio import Studio
from d_backend.studio_server import StudioServer
from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.coach_api import CoachKnowledge
BANK={q['question_id']:q for q in load_questions()}
class CatalogTests(unittest.TestCase):
 def test_catalog_and_real_time(self):
  rows={qid:public_recommendation(q) for qid,q in BANK.items()}
  counts=Counter(r['status'] for r in rows.values())
  self.assertEqual(len(rows),300);self.assertEqual(counts,{'recommended':49,'no_match':251})
  self.assertEqual(sum(counts.values()),counts['recommended']+counts['no_match'])
  for r in rows.values():
   if r['status']=='recommended':
    m=r['material'];self.assertEqual(m['category'],'finance_case');self.assertEqual(m['kind'],'video')
    self.assertEqual(m['verification'],'public_finance_metadata');self.assertEqual(m['match_level'],'topic');self.assertIn(m['platform'],('bilibili','douyin'))
    self.assertTrue(is_whitelisted_material(m),m)
    self.assertTrue(m['author_id'])
   else:self.assertIsNone(r['material'])
  for q in ('Q011','Q040','Q058','Q139'):
   m=rows[q]['material'];self.assertEqual(m['url'],'https://www.bilibili.com/video/BV1S3411g7Gh/?p=1&t=665');self.assertEqual(m['playback'],{'bvid':'BV1S3411g7Gh','part':1,'start_seconds':665})
  print('Strict whitelist actual coverage:',dict(counts))
 def test_unsafe_sources(self):
  m=public_recommendation(BANK['Q011'])['material']
  for change in ({'url':'https://bilibili.com.evil.invalid/video/BV1S3411g7Gh/'},{'verification':'public_video_metadata'},
                 {'kind':'article'},{'platform':'wechat'},{'author_id':'not-whitelisted'},{'match_level':'subject'}):
   self.assertIsNone(_public_material({**m,**change}),change)
  self.assertIsNone(_public_material({**m,'match_level':'subject'},'subject'))
  self.assertIsNone(_public_material({**m,'url':'https://www.bilibili.com/video/BV14A4y197Qx/?p=37'}))
 def test_error_optional(self):
  with patch('c_knowledge.finance_case_supplement.recommend_finance_case',side_effect=OSError('private')):
   self.assertEqual(public_recommendation(BANK['Q011']),{'status':'search_incomplete','stage':'finance_whitelist','material':None})
 def test_subject_or_teaching_never_fallback(self):
  # There is no teaching/subject fallback module in this release. Even if unavailable, C misses stay empty.
  with patch.dict(sys.modules,{'c_knowledge.subject_supplement':None,'c_knowledge.supplement':None}):
   with patch('c_knowledge.finance_case_supplement.recommend_finance_case',return_value={'status':'recommended','match_level':'subject','material':{}}):
    self.assertEqual(public_recommendation(BANK['Q011'])['status'],'no_match')
   with patch('c_knowledge.finance_case_supplement.recommend_finance_case',return_value={'status':'no_match','material':None}):
    self.assertEqual(public_recommendation(BANK['Q011'])['status'],'no_match')
class HTTPTests(unittest.TestCase):
 def setUp(self):
  td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);root=Path(td.name)
  env=patch.dict(os.environ,{'JINGWEI_KB_DIR':str(root/'missing')});env.start();self.addCleanup(env.stop)
  self.s=StudioServer(0,Studio(root/'isolated.sqlite3',provider=KnowledgeDemoProvider(),retrieve=CoachKnowledge(),timeout=8))
  self.t=threading.Thread(target=self.s.serve_forever,daemon=True);self.t.start();self.base='http://127.0.0.1:'+str(self.s.server_port)
 def tearDown(self):
  self.s.shutdown();self.s.server_close();self.s.close_current();self.t.join(3)
 def req(self,path,body=None,expected=None):
  r=urllib.request.Request(self.base+path,data=json.dumps(body).encode() if body is not None else None,headers={'Content-Type':'application/json', 'X-Model-Revision':self.s.model_revision})
  try:
   with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r,timeout=3) as resp:return json.load(resp)
  except urllib.error.HTTPError as e:
   if e.code!=expected:raise
   return json.load(e)
 def create(self,q):return self.req('/x/sessions',{'questionId':q,'interview_track':'professional'})['id']
 def test_snapshot_and_no_cross_question(self):
  for q in ('Q011','Q058'):
   pid=self.create(q);before=self.req('/x/items/'+pid);r=self.req('/x/items/'+pid+'/supplement?questionId=Q300')
   self.assertEqual(r['status'],'recommended');self.assertEqual(r['material']['playback']['start_seconds'],665);self.assertEqual(before,self.req('/x/items/'+pid))
  q=next(q for q,item in BANK.items() if public_recommendation(item)['status']=='no_match')
  p=self.create(q);r=self.req('/x/items/'+p+'/supplement?questionId=Q011')
  self.assertEqual(r['status'],'no_match');self.assertIsNone(r['material'])
  self.assertEqual(self.req('/x/items/'+'0'*32+'/supplement',expected=404)['error']['code'],'practice_not_found')
 def test_failure_and_answer(self):
  p=self.create('Q011')
  with patch('c_knowledge.finance_case_supplement.recommend_finance_case',side_effect=OSError('private')):
   self.assertEqual(self.req('/x/items/'+p+'/supplement')['status'],'search_incomplete')
   self.req('/api/practice/'+p+'/initial',{'answer':'先核对借款成本。'})
   self.req('/api/practice/'+p+'/revision',{'answer':'再核对政策条件。'})
  self.assertEqual(self.req('/x/items/'+p)['stage'],'complete')
 def test_slow_does_not_hold_practice_lock(self):
  p=self.create('Q011');started=threading.Event();release=threading.Event();finished=[]
  def delay(_):
   started.set();release.wait(6);return {'status':'no_match','material':None}
  with patch('c_knowledge.finance_case_supplement.recommend_finance_case',side_effect=delay):
   t=threading.Thread(target=lambda:finished.append(self.req('/x/items/'+p+'/supplement')),daemon=True);t.start()
   try:
    self.assertTrue(started.wait(2));self.assertEqual(self.req('/x/items/'+p)['question']['question_id'],'Q011');d=self.req('/api/practice/'+p+'/initial',{'answer':'按题干分析。'})
    self.assertEqual(d['stage'],'awaiting_revision');self.assertFalse(finished)
   finally:release.set();t.join(3)
   self.assertEqual(finished[0]['status'],'no_match');self.assertIsNone(finished[0]['material'])
 def test_real_miss_and_failure_are_optional(self):
  q=next(q for q,item in BANK.items() if public_recommendation(item)['status']=='no_match')
  p=self.create(q)
  self.assertEqual(self.req('/x/items/'+p+'/supplement')['status'],'no_match')
  with patch('c_knowledge.finance_case_supplement.recommend_finance_case',side_effect=OSError('private')):
   self.assertEqual(self.req('/x/items/'+p+'/supplement')['status'],'search_incomplete')
  self.assertEqual(self.req('/x/items/'+p)['question']['question_id'],q)
if __name__=='__main__':unittest.main()
