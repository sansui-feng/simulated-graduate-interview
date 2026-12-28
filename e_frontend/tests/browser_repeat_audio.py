"""Optional actual offline ASR check; set DE_ASR_MODEL and JINGWEI_ASR_FIXTURE_WAV to existing local files. Fixture audio should be ~5 seconds of clear synthesized speech. No network."""
from pathlib import Path
import os
import sys,threading,tempfile,time,json
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parents[2];sys.path.insert(0,str(root))
from d_backend.knowledge import KnowledgeDemoProvider
from d_backend.coach_api import CoachKnowledge
from d_backend.studio import Studio
from d_backend.studio_server import StudioServer
m=Path(os.environ['DE_ASR_MODEL']).resolve(); audio=Path(os.environ['JINGWEI_ASR_FIXTURE_WAV']).resolve()
assert audio.is_file() and m.is_file()
with tempfile.TemporaryDirectory() as td:
 d=Path(td);s=Studio(d/'demo.sqlite3',provider=KnowledgeDemoProvider(),retrieve=CoachKnowledge(),timeout=5,asr_model=m)
 assert s.asr_available,s.asr_message
 srv=StudioServer(0,s,web_config=True,data_dir=d);threading.Thread(target=srv.serve_forever,daemon=True).start();origin='http://127.0.0.1:'+str(srv.server_port)
 with sync_playwright() as p:
  b=p.chromium.launch(executable_path=os.environ.get('PLAYWRIGHT_CHROMIUM_EXECUTABLE'),headless=True,args=['--use-fake-ui-for-media-stream','--use-fake-device-for-media-stream','--use-file-for-fake-audio-capture='+str(audio),'--disable-background-networking'])
  ctx=b.new_context(permissions=['microphone']);ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin+'/') else r.abort())
  page=ctx.new_page();page.set_default_timeout(20000)
  page.goto(origin+'/#/choose/random');page.select_option('[name=demo_question]','Q001');page.click('#start-practice');expect(page.locator('.qid')).to_have_text('Q001')
  pid=page.url.rsplit('/',1)[1]
  page.locator('[data-action=input-voice]').click()
  tokens=[]
  for i in range(2):
   page.click('[data-action=record]');expect(page.locator('[data-action=stop-recording]')).to_be_visible()
   page.wait_for_timeout(5500);page.click('[data-action=stop-recording]')
   expect(page.locator('#answer-text')).to_be_enabled(timeout=120000)
   r=s.data(pid);clip=r['recordings']['initial'];assert clip['status']=='ready',clip
   tokens.append(clip['id']);print(i,clip['duration'],clip['transcript'],page.locator('#answer-text').input_value(),flush=True)
   assert clip['transcript'] in page.locator('#answer-text').input_value()
  assert len(set(tokens))==2
  assert s.data(pid)['initial_answer'] is None
  b.close()
 srv.shutdown();srv.server_close();srv.close_current()
print('PASS real local ASR twice, no submit',flush=True)
