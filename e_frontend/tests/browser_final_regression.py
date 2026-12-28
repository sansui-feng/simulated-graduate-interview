"""Fresh temporary data, actual Chrome, no external API or network requests."""
from pathlib import Path
import os
import sys,threading,tempfile,time,json
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.coach_api import CoachKnowledge
from d_backend.studio import Studio
from d_backend.studio_server import StudioServer
out=root.parent
with tempfile.TemporaryDirectory() as td:
 d=Path(td)
 def init(folder,port):
  s=Studio(d/folder/'demo.sqlite3',provider=KnowledgeDemoProvider(),retrieve=CoachKnowledge(),timeout=5);server=StudioServer(port,s,web_config=True,data_dir=d/folder);threading.Thread(target=server.serve_forever,daemon=True).start();return s,server
 s,srv=init('one',0);port=srv.server_port;origin='http://127.0.0.1:'+str(port)
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE'),headless=True,args=['--disable-background-networking'])
  def context():
   ctx=b.new_context();ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith((origin+'/', 'file:','blob:','data:')) else r.abort());return ctx
  ctx=context();a=ctx.new_page();z=ctx.new_page()
  for page in [a,z]:page.set_default_timeout(15000)
  def open_single(page,base):
   page.goto(base+'#/choose/random');page.select_option('[name=demo_question]','Q001');page.click('#start-practice');expect(page.locator('.qid')).to_have_text('Q001')
  def fill(page,text):
   page.fill('#answer-text',text);expect(page.locator('#draft-status')).to_contain_text('草稿已保存')
  def submit(page):
   page.click('form[data-form=answer] button[type=submit]')
  for base in [origin+'/',(root/'e_frontend/index.html').as_uri()]:
   open_single(a,base);url=a.url;z.goto(url);expect(z.locator('#answer-text')).to_be_visible()
   fill(a,'标签页甲未提交草稿');fill(z,'标签页乙独立草稿')
   a.reload();z.reload();expect(a.locator('#answer-text')).to_have_value('标签页甲未提交草稿');expect(z.locator('#answer-text')).to_have_value('标签页乙独立草稿')
   submit(z);expect(z.locator('.followup')).to_be_visible();a.reload();expect(a.locator('.followup')).to_be_visible()
   a.get_by_text('初答未提交草稿（可复制，未计入评价）').click();expect(a.get_by_text('标签页甲未提交草稿',exact=True)).to_be_visible()
   fill(z,'乙重答');submit(z);expect(z.get_by_role('heading',name='练习复盘')).to_be_visible()
   a.reload();expect(a.get_by_role('heading',name='练习复盘')).to_be_visible()
   print('dual-tab draft+alternate recovery',base,flush=True)
  # Using actual growth page to set mastery and review entries.
  a.goto(origin+'/#/growth/question-bank');q=a.locator('[data-bank-question=Q002]');q.locator('[data-action=toggle-mastery]').click();expect(q.locator('[data-action=toggle-mastery]')).to_have_attribute('aria-pressed','true')
  # Separate question (reviewing same question would remove mastery).
  q3=a.locator('[data-bank-question=Q003]');q3.locator('[data-action=toggle-bank-review]').click();expect(q3.locator('[data-action=toggle-bank-review]')).to_have_attribute('aria-pressed','true')
  a.goto(origin+'/#/choose/random');a.select_option('[name=questionCount]','3');a.click('#start-practice');expect(a.locator('.qid')).to_be_visible()
  pid=a.url.rsplit('/',1)[1];r=s.data(pid);sid=r['session_id'];assert r['config']['questionCount']==3 and r['question']['question_id']!='Q002'
  fill(a,'合成初答');submit(a);expect(a.locator('.followup')).to_be_visible();fill(a,'合成重答');submit(a);expect(a.get_by_role('heading',name='练习复盘')).to_be_visible()
  other=context();fresh=other.new_page();fresh.goto(origin+'/#/group-review/'+sid);expect(fresh.get_by_text('随机练习 · 已完成 1/3 题')).to_be_visible();fresh.get_by_role('button',name='继续本场').click();expect(fresh.locator('.qid')).to_be_visible()
  pid2=fresh.url.rsplit('/',1)[1];assert s.data(pid2)['session_id']==sid and s.data(pid2)['question']['question_id']!='Q002'
  fresh.reload();expect(fresh.locator('.group-progress')).to_contain_text('2 / 3');print('server-native filtered group survives fresh browser and refresh',sid,flush=True)
  other.close()
  # Reload same browser/port but new independent data directory.
  srv.shutdown();srv.server_close();srv.close_current()
  s,srv=init('two',port)
  a.goto(origin+'/#/growth/question-bank');a.reload();q=a.locator('[data-bank-question=Q002]');expect(q.locator('[data-action=toggle-mastery]')).to_have_attribute('aria-pressed','false')
  q3=a.locator('[data-bank-question=Q003]');expect(q3.locator('[data-action=toggle-bank-review]')).to_have_attribute('aria-pressed','false')
  print('independent DB same origin isolates mastery/review',flush=True)
  b.close()
 srv.shutdown();srv.server_close();srv.close_current()
print('PASS: dual-tab drafts, group in new browser, independent profile',flush=True)
