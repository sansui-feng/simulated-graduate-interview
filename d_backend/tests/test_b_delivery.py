"""B 2.1 fixtures through the same provider and persistence path. No remote traffic."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from d_backend.coach_api import CoachKnowledge, CompatibleCoach
from d_backend.coach_contract import DIM, TAGS, instruction, summarize, excerpt, parse
from d_backend.studio import Studio
from c_knowledge.kb_paths import knowledge_root

ROOT = Path(__file__).resolve().parents[2]
B = json.loads((ROOT / "contracts/fixtures/B_演练稿_fixtures.json").read_text(encoding="utf8"))


def replay(provider, studio, row):
    qid = B['question']['question_id']
    _, pid = studio.start_session({'practice_mode': 'topic', 'questionId': qid})
    follow = row.get('followup') or {"stage":"followup", "followup":row['followup_text'], "diagnosis":row["diagnosis"], "focus":row.get("focus",row["label"])}
    for stage, answer, data in [('initial', row['initial_answer'], follow),
                                 ('revision',row['reanswer'],row['feedback'])]:
        envelope={"status":"completed","output":[{"type":"message","role":"assistant",
                  "content":[{"type":"output_text","text":json.dumps(data,ensure_ascii=False)}]}]}
        response=SimpleNamespace(read=lambda n:json.dumps(envelope).encode())
        class Local:
            def __enter__(self):return response
            def __exit__(self,*a):pass
        provider.client=Mock()
        provider.client.open.return_value=Local()
        code, record=studio.submit(pid,stage,answer)
        assert code==200 and record['status']=='success', (stage,record.get('generation_error'))
        sent=json.loads(provider.client.open.call_args.args[0].data)
        assert "追问与反馈考官" in sent['instructions'] and "{{" not in sent["instructions"]
        assert not sent['store'] and pid not in sent['input']
        if stage=='revision':
            req=json.loads(sent['input'])
            assert req['asked']==follow['followup']
            assert 'assessment' in req['output_shape']
            assert req['question']['question_id']==qid
    return record


def fixture_coach():
    return CompatibleCoach({"MODEL_NAME":"B-v2.1-replay","MODEL_WIRE_API":"responses",
                            "MODEL_BASE_URL":"http://127.0.0.1:1/v1"})


class TestB(unittest.TestCase):
    def test_three_drills_two_boundaries_and_readback(self):
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/'check.db'
            provider=fixture_coach()
            studio=Studio(db,provider=provider,retrieve=CoachKnowledge(),timeout=20)
            saved=[]
            try:
                for item in [*B['drills'], *B['examples'].values()]:
                    with self.subTest(case=item['label']):
                        record=replay(provider,studio,item)
                        saved.append(record)
                        known=item['feedback']
                        ev=record['evidence']['revision']
                        detail=ev['coach']
                        initial=record['evidence']['initial']['coach']
                        expected_diagnosis=(item.get('followup') or {}).get('diagnosis') or item['diagnosis']
                        self.assertEqual(initial['contract'],'B-v2.1')
                        self.assertEqual(initial['diagnosis']['issue_type'],expected_diagnosis['issue_type'])
                        self.assertEqual(initial['diagnosis']['reason'],expected_diagnosis['reason'])
                        self.assertEqual(initial['diagnosis']['issue_quote'],expected_diagnosis['issue_quote'] if expected_diagnosis['issue_quote'] in item['initial_answer'] else '')
                        self.assertEqual(detail['rules_hit'],known['rules_hit'])
                        for got,want in zip(detail['still_missing'],known['still_missing']):
                            self.assertEqual(got['type'],want['type'])
                            self.assertEqual(got['point'],want['point'])
                            self.assertEqual(got['quote'],want['quote'] if want['quote'] in item['initial_answer'] or want['quote'] in item['reanswer'] else '')
                        self.assertEqual(detail['retrieval']['status'],ev['status'])
                        self.assertEqual(detail['retrieval']['cited_hit_ids'],[h['hit_id'] for h in detail['evidence']])
                        self.assertEqual(detail['weakness_tags'],known['weakness_tags'])
                        self.assertEqual(detail['improvement_task'],known['improvement_task'])
                        self.assertEqual({d['id'] for d in detail['assessment']['dimensions']},set(DIM))
                        has_index=(knowledge_root()/'01-教材知识库'/'.textbook-index.sqlite3').is_file()
                        if has_index:
                            self.assertEqual([h['hit_id'] for h in detail['evidence']],
                                             [h['hit_id'] for h in known['evidence']])
                        else:
                            self.assertEqual(detail['evidence'],[])
                            self.assertEqual(ev['sources'],[])
                            self.assertTrue(ev['gap'])
                        for h in detail['evidence']:
                            self.assertIs(h['source']['pdf_verified'],False)
                        self.assertEqual(detail['answer_join'],item['answer_join'])
                        self.assertNotIn('internal_check',json.dumps(record))
            finally:studio.close()
            reopened=Studio(db)
            try:
                for item in saved:self.assertEqual(reopened.get(item['id']),item)
            finally:reopened.close()

    def test_structured_schema_requires_diagnosis_and_sanitizes_quotes_and_retrieval(self):
        ctx={'stage':'initial','question':{'question_id':'Q001','language':'zh'},
             'initial_answer':'财政扩张可以增加产出','retrieval':{'status':'skipped','hits':[]}}
        with self.assertRaises(ValueError):
            parse({'stage':'followup','followup':'为什么？'},ctx,{})
        legacy=parse({'followup':'为什么？'},ctx,{})
        self.assertEqual(legacy['coach']['contract'],'legacy_flat')
        result=parse({'stage':'followup','followup':'为什么？','focus':'机制',
                     'diagnosis':{'already_clear':[], 'issue_type':'reasoning_gap',
                                  'reason':'尚缺机制','issue_quote':'凭空编造'},
                     'retrieval':{'used':True,'queries':['编造查询'],'hit_ids':['编造ID']},
                     'rules_hit':['R1.1-P2','无效规则']},ctx,{})
        self.assertEqual(result['coach']['diagnosis']['issue_quote'],'')
        self.assertEqual(result['coach']['retrieval'],{'used':False,'status':'skipped',
                         'queries':[],'hit_ids':[],'cited_hit_ids':[]})
        self.assertEqual(result['coach']['rules_hit'],['R1.1-P2'])
        ctx.update(stage='revision',revised_answer='收入会增加')
        with self.assertRaises(ValueError):
            parse({'stage':'feedback','feedback':'缺少结构','gap':'补充'},ctx,{})
        result=parse({'stage':'feedback','answer_join':'followup_only',
                      'correct_parts':['初答正确'],'newly_added':['补上收入'],
                      'still_missing':[{'type':'reasoning','point':'利率变化','quote':'不存在的学生原话'}],
                      'explanation':'需澄清机制'},ctx,{})
        self.assertEqual(result['coach']['still_missing'],[{'type':'reasoning','point':'利率变化','quote':''}])
        self.assertEqual(result['gap'],'利率变化')
        self.assertTrue(result['coach']['quote_check_note'])
    def test_quote_verification(self):
        self.assertTrue(excerpt('第一段……最后一段','第 一 段。中间省略。最后一段'))
        self.assertFalse(excerpt('最后一段……第一段','第一段。最后一段'))
        self.assertFalse(excerpt('不存在的原文内容','本轮资料'))

    def test_session_contract(self):
        self.assertEqual(list(TAGS),[v['id'] for v in B['weakness_tags_taxonomy']])
        def row(tags):return {'evidence':{'revision':{'coach':{'weakness_tags':tags}}}}
        s=summarize([row(['condition_missing','mechanism_gap','mechanism_gap']),
                     row(['mechanism_gap','unknown']),row([])])
        for key in ('rounds','by_tag','top_tags','rounds_without_tags'):
            self.assertEqual(s[key],B['session_summary_example'][key])
        self.assertEqual(summarize([row(['evidence_gap'])])['top_tags'],[])

    def test_session_summary_from_saved_feedback(self):
        from d_backend.service import DemoProvider
        class Simulated(DemoProvider):
            def generate(self,ctx):
                result=super().generate(ctx)
                if ctx['stage']=='revision':
                    result['coach']={'weakness_tags':['condition_missing','condition_missing']}
                return result
        with tempfile.TemporaryDirectory() as temp:
            s=Studio(Path(temp)/"group.sqlite3",provider=Simulated())
            try:
                _,pid=s.start_session({'practice_mode':'random','questionCount':2})
                sid=s.data(pid)['session_id']
                for n in range(2):
                    if n:pid=s.next_item(sid)
                    s.submit(pid,'initial','合成初答')
                    s.submit(pid,'revision','合成重答')
                    info=s.overview()['sessions'][0]['summary']
                    self.assertEqual(info['by_tag'],{'condition_missing':n+1})
                    self.assertEqual(info['top_tags'],['condition_missing'] if n else [])
            finally:s.close()
