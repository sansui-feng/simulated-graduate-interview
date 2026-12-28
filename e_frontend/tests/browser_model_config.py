"""UI acceptance for config consent, 401 recovery and profile-history isolation.
Build E first. Uses temporary DBs and a loopback wire fixture, never a real account.
"""
import os, sys, tempfile, threading
from pathlib import Path
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
from d_backend.tests.test_compatible_coach import Wire
from d_backend.studio_server import StudioServer
from d_backend.studio import Studio
from d_backend.coach_api import CoachKnowledge
from d_backend.knowledge import KnowledgeDemoProvider


def run():
    with tempfile.TemporaryDirectory(prefix='model-switch-e2e-') as directory:
        d=Path(directory)
        wire=ThreadingHTTPServer(('127.0.0.1',0),Wire);wire.seen=[];wire.kind='fail'
        http=StudioServer(0,Studio(d/'demo.sqlite3',provider=KnowledgeDemoProvider(),retrieve=CoachKnowledge()),web_config=True,data_dir=d)
        base='http://127.0.0.1:'+str(http.server_port)
        threads=[threading.Thread(target=s.serve_forever,daemon=True) for s in (wire,http)]
        for t in threads:t.start()
        try:
            with sync_playwright() as pw:
                exe=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE')
                edge=Path(os.environ.get('PROGRAMFILES(X86)','C:/Program Files (x86)'))/'Microsoft/Edge/Application/msedge.exe'
                browser=pw.chromium.launch(headless=True,executable_path=exe or (str(edge) if edge.is_file() else None))
                ctx=browser.new_context();ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(base+'/') else r.abort())
                a,b=ctx.new_page(),ctx.new_page();issues=[]
                for p in [a,b]:
                    p.set_default_timeout(15000);p.on('pageerror',lambda e:issues.append(str(e)))
                def goto(p,route):p.goto(base+'/#/'+route)
                def choose(p,q):
                    goto(p,'choose/random');p.select_option('[name=demo_question]',q);p.click('#start-practice')
                    expect(p.locator('.qid')).to_have_text(q)
                def answer(p,txt):
                    p.fill('#answer-text',txt);p.click('form[data-form=answer] button[type=submit]')
                def settings(p,mode):
                    goto(p,'settings')
                    p.click('[data-config-detail]>summary');f=p.locator('[data-model-form]');f.locator('[name=mode]').select_option(mode)
                    if mode=='compatible':
                        f.locator('[name=base_url]').fill('http://127.0.0.1:'+str(wire.server_port)+'/v1')
                        f.locator('[name=model]').fill('synthetic-fixture');f.locator('[name=api_key]').fill('SYNTHETIC-INITIAL')
                    f.locator('button').click()
                    expect(p.locator('#model-settings')).to_contain_text('已载入此模式的练习记录')
                def history(p):
                    goto(p,'review/history')
                    return p.locator('.review-history')
                # Create one real demo history entry; A deliberately stays on an old selection screen.
                goto(a,'choose/random');a.select_option('[name=demo_question]','Q098')
                choose(b,'Q001');answer(b,'第一步增加政府需求。');expect(b.locator('.followup')).to_be_visible()
                answer(b,'进一步考虑利率变化。');expect(b.locator('#review-direction')).to_be_visible()
                assert history(b).locator('a[href*="/review/"]').count()==1
                old=ctx.request.get(base+'/x/catalog').json()['model_revision']
                settings(b,'compatible')
                expect(history(b)).to_contain_text('完成一道题后可在这里回看')
                expect(a.get_by_role('dialog',name='重新确认模型配置')).to_be_visible()
                for headers in [{},{'X-Model-Revision':old}]:
                    resp=ctx.request.post(base+'/x/sessions',headers=headers,data={'questionId':'Q098'})
                    assert resp.status==409 and resp.json()['error']['code']=='model_config_changed'
                assert len(wire.seen)==0
                a.get_by_role('button',name='重新载入配置，不发送作答').click()
                expect(a.locator('form[data-form=choose]')).to_contain_text('synthetic-fixture')
                choose(a,'Q098');saved='属于这次练习的合成答案。';answer(a,saved)
                expect(a.get_by_role('link',name='前往设置重新认证')).to_be_visible()
                first=a.url.rsplit('/',1)[1];expect(a.get_by_role('button',name='结束练习并保留记录')).to_be_visible()
                a.reload();expect(a.get_by_role('link',name='前往设置重新认证')).to_be_visible()
                # A second tab retains an unsent draft while the key (only) is updated in A.
                choose(b,'Q011');b.fill('#answer-text','仅保存在本机的草稿')
                goto(a,'settings');f=a.locator('[data-reauth-form]');f.locator('input').fill('SYNTHETIC-NEW');f.locator('button').click()
                expect(a.locator('#model-settings')).to_contain_text('已载入此模式的练习记录')
                assert len(wire.seen)==1
                dialog=b.get_by_role('dialog',name='重新确认模型配置');expect(dialog.locator('textarea')).to_have_value('仅保存在本机的草稿')
                dialog.get_by_role('button').click();expect(b.locator('#answer-text')).to_have_value('仅保存在本机的草稿')
                assert len(wire.seen)==1
                # No stale/missing revision may submit or retry, even for an existing record.
                for route,body in [('initial',{'retry':True}),('revision',{'answer':'本机合成测试'})]:
                    resp=ctx.request.post(base+'/api/practice/'+first+'/'+route,headers={'X-Model-Revision':old},data=body)
                    assert resp.status==409 and resp.json()['error']['code']=='model_config_changed'
                assert len(wire.seen)==1
                goto(a,'session/'+first);a.once('dialog',lambda dlg:dlg.dismiss());a.click('[data-action=retry]')
                expect(a.locator('[data-action=retry]')).to_be_enabled();assert len(wire.seen)==1
                wire.kind='ok'
                a.once('dialog',lambda dlg:dlg.accept());a.click('[data-action=retry]')
                expect(a.locator('.followup')).to_be_visible(timeout=30000)
                assert len(wire.seen)==2 and wire.seen[-1][1]=='Bearer SYNTHETIC-NEW'
                wire.kind='fail';b.click('form[data-form=answer] button[type=submit]')
                expect(b.get_by_role('link',name='前往设置重新认证')).to_be_visible()
                assert len(wire.seen)==3
                for p in [a,b]:
                    p.once('dialog',lambda dialog:dialog.accept());p.click('[data-action=end-practice]')
                    expect(p.locator('#model-settings')).to_be_visible()
                h=history(a);stopped=h.locator('[data-stopped-answers]');stopped.locator('summary').filter(has_text='Q098').click()
                expect(stopped).to_contain_text(saved);expect(h).to_contain_text('完成一道题后可在这里回看')
                settings(a,'demo');h=history(a);assert h.locator('a[href*="/review/"]').count()==1
                expect(h.locator('[data-stopped-answers]')).to_have_count(0)
                assert not issues,issues
                assert len(wire.seen)==3
                browser.close()
        finally:
            for srv in (http,wire):srv.shutdown();srv.server_close()
            http.close_current()
            for t in threads:t.join(2)
    print('PASS two tabs: stale/missing writes blocked, unsent draft preserved, explicit reauthentication/retry, single exit retains answers, history switches both ways. Synthetic loopback only.')


if __name__=='__main__':run()
