"""Real Edge/D/C metadata test. External video requests are intercepted; no media is fetched."""
import argparse,json,os,sys,tempfile,threading,time,re
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from c_knowledge.finance_case_supplement import recommend_finance_case
from d_backend.question_bank import load_questions
from d_backend.supplement import public_recommendation
from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.coach_api import CoachKnowledge
from d_backend.studio import Studio
from d_backend.studio_server import StudioServer

def run(output,knowledge_root=None):
    if knowledge_root:os.environ['JINGWEI_KB_DIR']=str(knowledge_root.resolve())
    if output:output.mkdir(parents=True,exist_ok=True)
    entered=threading.Event();release=threading.Event()
    state={'held':False,'fail':None};calls=[];player_requests=[];errors=[];aborts=[]
    bank={q['question_id']:public_recommendation(q) for q in load_questions()}
    miss=next(q for q,r in bank.items() if r['status']=='no_match')
    dy=next((q for q,r in bank.items() if r['material'] and r['material']['platform']=='douyin'),None)
    def recommendation(q):
        qid=q['question_id'];calls.append(qid)
        if qid=='Q011' and not state['held']:
            state['held']=True;entered.set();release.wait(15)
        if qid==state['fail']:raise OSError('synthetic catalog failure')
        return recommend_finance_case(q)
    with tempfile.TemporaryDirectory(prefix='jw-finance-learning-') as td,patch('c_knowledge.finance_case_supplement.recommend_finance_case',side_effect=recommendation):
        srv=StudioServer(0,Studio(Path(td)/'isolated.sqlite3',provider=KnowledgeDemoProvider(),retrieve=CoachKnowledge(),timeout=10),web_config=True,data_dir=Path(td))
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        try:
            base='http://127.0.0.1:'+str(srv.server_port)
            with sync_playwright() as pw:
                edge=Path(os.environ.get('PROGRAMFILES(X86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe'
                b=pw.chromium.launch(headless=True,executable_path=str(edge) if edge.is_file() else None)
                ctx=b.new_context(viewport={'width':1365,'height':900})
                def route(r):
                    if r.request.url.startswith(base+'/'):return r.continue_()
                    if urlsplit(r.request.url).hostname=='player.bilibili.com':
                        player_requests.append(r.request.url)
                        # Test fixture only: inspect the official endpoint without retrieving or displaying media.
                        return r.fulfill(status=200,content_type='text/html',body='<p>Local iframe-request test fixture; external media not loaded.</p>')
                    return r.abort()
                ctx.route('**/*',route);page=ctx.new_page();page.set_default_timeout(40000)
                page.on('pageerror',lambda err:errors.append(str(err)))
                page.on('requestfailed',lambda req:aborts.append(req.url) if '/supplement' in req.url else None)
                # Latest main PR17 campus/target preferences must coexist with the video card.
                page.goto(base+'/#/settings')
                page.fill('#school-target','复旦大学')
                page.locator('#school-fudan').click()
                page.select_option('#target-program','国际金融学院 EMF')
                page.locator('[name=themeMode][value=auto]').check()
                expect(page.locator('.theme-current')).to_have_attribute('data-campus-photo','09')
                page.click('form[data-form=settings] button[type=submit]')
                # Saving synchronously rerenders the form; verify persisted state instead of transient status text.
                assert page.evaluate("""() => { const s=JSON.parse(localStorage.getItem('de-http-v1:settings')||'{}'); return s.target==='复旦大学' && s.targetProgram==='国际金融学院 EMF'; }"""), page.evaluate("""() => { const f=document.querySelector('form[data-form=settings]');return {status:document.querySelector('#settings-status').textContent,valid:f.checkValidity(),stored:JSON.parse(localStorage.getItem('de-http-v1:settings')||'{}').target}; }""")
                page.reload()
                expect(page.locator('#school-target')).to_have_value('复旦大学')
                expect(page.locator('#target-program')).to_have_value('国际金融学院 EMF')
                page.goto(base+'/#/')
                expect(page.locator('.school-target-program')).to_contain_text('国际金融学院 EMF')
                expect(page.locator('.hero')).to_have_attribute('data-campus-photo','09')
                assert '09_' in (page.locator('.hero').get_attribute('style') or '')
                def choose(q):
                    page.goto(base+'/#/choose/random');page.select_option('[name=demo_question]',q);page.click('#start-practice');expect(page.locator('.qid')).to_have_text(q)
                card=page.locator('[data-learning-slot]');nav=page.locator('[data-section-jump="learning-extension"]')
                choose('Q011');assert entered.wait(4)
                expect(card).to_be_hidden();expect(nav).to_be_hidden()
                expect(page.locator('#answer-text')).to_be_enabled();page.fill('#answer-text','独立草稿')
                expect(page.locator('#answer-text')).to_have_value('独立草稿')
                assert not player_requests
                pid=page.url.rsplit('/',1)[1]
                # Change route while old C work is held; real miss hides the card completely.
                choose(miss)
                expect(card).to_be_hidden();expect(nav).to_be_hidden()
                release.set();page.wait_for_timeout(450)
                expect(card).to_be_hidden();expect(nav).to_be_hidden()
                assert nav.get_attribute('aria-current') is None
                expect(card.locator('iframe')).to_have_count(0)
                assert card.inner_html()==''
                assert any('/x/items/'+pid+'/supplement' in u for u in aborts),aborts
                assert 'search.bilibili.com' not in page.content()
                if output:page.locator('#question').screenshot(path=str(output/'03-真实无命中隐藏.png'))
                # Catalog fault is also a completely hidden optional card.
                state['fail']='Q040';choose('Q040');page.wait_for_timeout(350)
                expect(card).to_be_hidden();expect(nav).to_be_hidden()
                expect(page.locator('#answer-text')).to_be_enabled();state['fail']=None
                if dy:
                    choose(dy);expect(card).to_be_visible();expect(nav).to_be_visible()
                    expect(card.locator('.learning-label')).to_contain_text('抖音')
                    expect(card.get_by_role('link',name='在原站观看 ↗')).to_have_attribute('href',bank[dy]['material']['url'])
                    expect(card.get_by_role('button',name='页内观看')).to_have_count(0)
                    expect(card.locator('iframe')).to_have_count(0)
                    if output:card.screenshot(path=str(output/'04-抖音白名单原站视频.png'))
                # Actual C catalog Q011 and Q058, same verified video but different scope.
                choose('Q058');expect(card).to_be_visible();expect(card).to_contain_text('小Lin说');expect(card).to_contain_text('11:05')
                expect(card.locator('iframe')).to_have_count(0)
                choose('Q011');expect(card).to_be_visible();expect(nav).to_be_visible();expect(card).to_contain_text('11:05');expect(card).to_contain_text('财经白名单');expect(card).to_contain_text('与本题的关联：');expect(card).to_contain_text('居民消费需求')
                expect(card.locator('iframe')).to_have_count(0);assert not player_requests
                expect(card.get_by_role('link',name='在原站观看 ↗')).to_have_attribute('href','https://www.bilibili.com/video/BV1S3411g7Gh/?p=1&t=665')
                if output:card.screenshot(path=str(output/'01-真实匹配视频卡.png'))
                card.get_by_role('button',name='页内观看').click()
                frame=card.locator('iframe');expect(frame).to_be_visible()
                src=frame.get_attribute('src');u=urlsplit(src);par=parse_qs(u.query)
                assert u.hostname=='player.bilibili.com' and u.path=='/player.html'
                assert par['bvid']==['BV1S3411g7Gh'] and par['p']==['1'] and par['t']==['665'] and par['autoplay']==['0']
                # Intercepted route verifies request URL only; no live playback or stream.
                for _ in range(30):
                    if player_requests:break
                    page.wait_for_timeout(50)
                assert player_requests and player_requests[0]==src
                card.get_by_role('button',name='关闭播放器').click();expect(frame).to_have_count(0)
                # Complete real question. Textual evidence remains independently visible in review.
                page.fill('#answer-text','贴息会降低符合条件居民的实际付息成本。')
                page.click('form[data-form=answer] button[type=submit]')
                expect(page.locator('.followup p').last).to_be_visible(timeout=120000)
                page.fill('#answer-text','政策资格、期限和上限需要核对；消费是否增加还受收入和需求影响。')
                page.click('form[data-form=answer] button[type=submit]')
                expect(page.locator('#review-direction')).to_be_visible(timeout=120000)
                expect(page.locator('#review-material')).to_be_visible()
                expect(page.locator('[data-coach-status]')).to_be_visible()
                if knowledge_root:expect(page.locator('.jw-source-list li').first).to_be_visible()
                expect(card).to_contain_text('小Lin说')
                if output:card.screenshot(path=str(output/'02-复盘知识拓展.png'))
                assert not errors,errors
                b.close()
            result={'status':'PASS','mode':'real local Edge/D/C; external media intercepted, not played','checks':['PR17 campus school/program selection, reload persistence and actual background asset preserved','question rendered and draft editable while lookup held','switch aborts old request; real unmatched item and nav entirely hidden; no unverified search','error silently hides card; answer input usable','Q011/Q058 real catalog + time locator','iframe only on click, official BVID p/t/autoplay=0, close removes','review retains C text sources and optional separate video'],'catalog_calls':calls,'real_no_match':miss,'douyin_external_qid':dy,'aborted_old_request':True,'player_url':player_requests[0],'page_errors':errors}
            if output:(output/'运行结果.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
            print(json.dumps(result,ensure_ascii=False,indent=2))
        finally:release.set();srv.shutdown();srv.server_close();srv.close_current();thread.join(3)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path);p.add_argument('--knowledge-root',type=Path);args=p.parse_args();run(args.output,args.knowledge_root)
