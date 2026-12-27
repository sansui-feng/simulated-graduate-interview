"""Optional E2E regression. Requires Playwright and installed Chromium/Edge.
Runs the shipped UI + D + C on loopback with throwaway history and the free rules engine.
python e_frontend/tests/browser_tracks.py [--output <new evidence directory>]
"""
import argparse, json, os, sys, tempfile, threading
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
E=Path(__file__).resolve().parents[1]
ROOT=E.parent
sys.path.insert(0,str(ROOT))
from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.coach_api import CoachKnowledge
from d_backend.studio import Studio
from d_backend.studio_server import StudioServer

def run(dest, setup_only=False):
    dest.mkdir(exist_ok=True,parents=True)
    initial='贴息降低了企业的融资成本，投资可能增加，但我还需要判断企业是否应该扩产。'
    revised='贴息会降低企业实际负担的利息，但扩产仍要看新增订单、产能利用率、未来增量现金流与净现值。融资成本和投资门槛之间存在传导条件；不能仅由政策发布推断实际投资增加。'
    issues=[]; checked=[]; posted=[]
    with tempfile.TemporaryDirectory(prefix='jw-e-ui-') as td:
        # A deliberate failure on the first revision verifies retry on the same real saved session.
        srv=StudioServer(0,Studio(Path(td)/'isolated.sqlite',provider=KnowledgeDemoProvider('revision'),retrieve=CoachKnowledge(),timeout=5),web_config=True,data_dir=Path(td))
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        try:
            origin='http://127.0.0.1:'+str(srv.server_port)
            with sync_playwright() as pw:
                exe=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE')
                if not exe and os.name=='nt':
                    candidate=Path(os.environ.get('PROGRAMFILES(X86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe'
                    if candidate.is_file():exe=str(candidate)
                browser=pw.chromium.launch(headless=True,executable_path=exe or None)
                ctx=browser.new_context(viewport={'width':1365,'height':900},device_scale_factor=1)
                ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
                page=ctx.new_page()
                page.set_default_timeout(25000)
                page.on('pageerror',lambda err:issues.append(str(err)))
                page.on('request',lambda req:posted.append(req.post_data_json) if req.method=='POST' and req.url==origin+'/x/sessions' else None)
                page.goto(origin+'/#/settings')
                expect(page.locator('[data-model-status]')).to_contain_text('本地规则演示')
                page.locator('[data-config-detail] > summary').click()
                page.select_option('[data-model-form] [name=mode]','compatible')
                expect(page.locator('[data-model-form] [name=api_key]')).to_be_visible()
                page.select_option('[data-model-form] [name=mode]','demo')
                # Do not replace the deliberately failing provider before testing the retry button.
                checked.append('设置页准确显示规则服务、可选 API 字段；未填 Key／未发起模型调用')
                page.goto(origin+'/#/choose/random')
                expect(page.locator('[name=interview_track]')).to_have_count(2)
                expect(page.locator('form[data-form=choose]')).to_contain_text('规则演示')
                expect(page.locator('[name=demo_question] option')).to_have_count(301)
                for qid in ('Q001','Q098','Q300'):
                    page.fill('[name=question_search]',qid)
                    expect(page.locator('[data-question-count]')).to_have_text('匹配 1 道')
                page.fill('[name=question_search]','')
                page.locator('[name=interview_track][value=academic]').check()
                page.reload()
                expect(page.locator('[name=interview_track][value=academic]')).to_be_checked()
                page.locator('[name=interview_track][value=professional]').check()
                page.select_option('[name=demo_question]','Q098')
                expect(page.locator('[name=questionCount]')).to_be_disabled()
                page.screenshot(path=str(dest/'01-方向与选题.png'))
                checked.append('真实页面：两方向、设置刷新、指定题按单题')
                if not setup_only:
                    page.click('#start-practice')
                    followups=[]; reports=[]
                    for ix,(key,cn) in enumerate([('professional','专硕'),('academic','学硕')]):
                        badge=page.locator('.jw-badge strong')
                        expect(badge).to_have_text(cn)
                        expect(page.locator('.qid')).to_have_text('Q098')
                        expect(page.locator('[data-action=input-voice]')).to_be_disabled()
                        expect(page.locator('#answer')).to_contain_text('你可以继续用文字作答')
                        pid=page.url.rsplit('/',1)[1]
                        assert posted[-1]['interview_track']==key and posted[-1]['questionId']=='Q098'
                        expect(page.locator('#review-direction')).to_have_count(0)
                        page.fill('#answer-text',initial);page.reload()
                        expect(badge).to_have_text(cn)
                        expect(page.locator('#answer-text')).to_have_value(initial)
                        page.click('form[data-form=answer] button[type=submit]')
                        follow=page.locator('.followup p').last
                        expect(follow).to_be_visible(timeout=120000)
                        followups.append(follow.inner_text())
                        page.screenshot(path=str(dest/(('02-' if ix==0 else '05-')+cn+'追问.png')))
                        page.fill('#answer-text',revised);page.click('form[data-form=answer] button[type=submit]')
                        if ix==0:
                            retry=page.locator('button[data-action=retry]')
                            expect(retry).to_be_visible(timeout=120000)
                            page.reload();expect(badge).to_have_text(cn)
                            assert page.url.endswith(pid)
                            retry.click()
                            checked.append('模拟一次后端超时后，在原练习刷新并重试')
                        report=page.locator('#review-direction')
                        expect(report).to_be_visible(timeout=120000)
                        expect(page.locator('#review-feedback')).to_contain_text('反馈与补差建议')
                        expect(page.locator('#review-feedback .small').first).to_contain_text('规则演示')
                        expect(page.locator('section.review-followup')).to_contain_text('规则演示')
                        expect(badge).to_have_text(cn)
                        page.reload()
                        expect(report).to_be_visible()
                        if report.locator('.jw-source-list li').count():
                            expect(report.locator('.jw-source-list li').first).to_be_visible()
                            checked.append(cn+'：复盘包含可回查的来源')
                        else:
                            expect(report.locator('.jw-gap')).to_be_visible()
                            checked.append(cn+'：此环境没有本地出处，复盘明确显示证据缺口')
                        reports.append(report.inner_text())
                        report.screenshot(path=str(dest/(('03-' if ix==0 else '06-')+cn+'复盘.png')))
                        checked.append(cn+'：开场、刷新续答、草稿、追问、重答、可回查来源与方向任务')
                        if ix==0:
                            page.click('[data-action=repeat-other-track]')
                    assert followups[0]!=followups[1] and reports[0]!=reports[1]
                    assert len(posted)==2
                    checked.append('同题换方向创建第二个独立场次，保持同题同初答；专硕与学硕追问不同')
                page.goto(origin+'/#/settings')
                expect(page.locator('[data-model-status]')).to_contain_text('本地规则演示')
                page.locator('[data-config-detail] > summary').click()
                page.click('[data-model-form] button[type=submit]')
                expect(page.locator('[data-config-detail]')).not_to_have_attribute('open','')
                expect(page.locator('[data-coach-status]')).to_contain_text('规则演示')
                checked.append('所有练习结束后，同源设置可显式应用规则模式，当前标签同步更新')
                assert not issues,issues
                browser.close()
        finally:
            srv.shutdown();srv.server_close();srv.close_current();thread.join(3)
    return {'result':'PASS','at_utc':datetime.now(timezone.utc).isoformat(),'method':'桌面真实前端 + 临时本机 HTTP；仅设置页时不生成追问/检索。全流程为本地规则模式，无付费 API；不是非组员试用','checks':checked,'page_errors':issues}
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',type=Path,help='Optional directory for local diagnostic screenshots; never commit these.')
    parser.add_argument('--setup-only',action='store_true')
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='jw-ui-evidence-') as temp:
        result=run(args.output or Path(temp),args.setup_only)
        print(json.dumps(result,ensure_ascii=False,indent=2))
