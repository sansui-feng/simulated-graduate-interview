"""Isolated same-origin HTTP server for the experimental E interface."""
import shutil
import argparse, json, mimetypes, os, re, threading, time
from pathlib import Path
from urllib.parse import urlsplit, unquote, parse_qs
from .server import ApiServer,Handler
from .service import Problem
from .studio import Studio,bad,FILTERS
from .knowledge import KnowledgeAdapter,KnowledgeDemoProvider
from .coach_api import CompatibleCoach, CoachKnowledge, read_config
ID=r'[0-9a-f]{32}'
ROOT=(Path(__file__).resolve().parents[1]/'e_frontend/dist').resolve()
class StudioHandler(Handler):
    def dispatch(self,method):
        path=urlsplit(self.path).path
        if path.startswith('/api/practice'): return super().dispatch(method)
        try:
            self.reject_untrusted()
            if path.startswith('/x/'): return self.extra(method,path)
            if method not in ('GET','HEAD'): bad("不支持的方法","method_not_allowed",405)
            rel=unquote(path).lstrip('/') or 'index.html'; f=(ROOT/rel).resolve()
            if not f.is_relative_to(ROOT) or not f.is_file(): bad("没有这个网页资源","not_found",404)
            data=f.read_bytes()
            if f == ROOT/'index.html':
                # Vite and static/file demos keep E's offline service by default.
                data=data.replace(b'<html ',b'<html data-de-studio ',1)
            self.send_response(200); self.send_header('Content-Type',mimetypes.guess_type(f.name)[0] or 'application/octet-stream'); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers()
            if method=='GET':self.wfile.write(data)
        except Problem as e: self.send_json(e.status,{'error':{'code':e.code,'message':e.message}})
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception: self.send_json(500,{'error':{'code':'internal_error','message':'本地服务无法完成请求。'}})
    def extra(self,method,path):
        s=self.server.service
        if method=='GET' and path=='/x/catalog':
            return self.send_json(200,{**s.catalog,'questions':s.questions,'coach':s.coach_info,'asr_configured':bool(s.asr_model and s.asr_model.is_file() and all(shutil.which(x) for x in ('ffmpeg','whisper-cli')))})
        if method=='GET' and path=='/x/count':
            pairs=parse_qs(urlsplit(self.path).query)
            if set(pairs)-set(FILTERS): bad("筛选字段尚未支持","unsupported_filter")
            return self.send_json(200,{'count':len(s.match({k:v[0] for k,v in pairs.items()})),'mapping_status':s.catalog['status']})
        if method=='GET' and path=='/x/state': return self.send_json(200,s.overview())
        if method=='POST' and path=='/x/sessions':
            code,pid=s.start_session(self.body()); return self.send_json(code,s.data(pid))
        m=re.fullmatch(r'/x/sessions/('+ID+')/(next|end)',path)
        if method=='POST' and m:
            self.body()
            if m[2]=='next': return self.send_json(200,s.data(s.next_item(m[1])))
            s.finish_group(m[1]); return self.send_json(200,{'ended':True})
        m=re.fullmatch(r'/x/items/('+ID+')',path)
        if method=='GET' and m:return self.send_json(200,s.data(m[1]))
        m=re.fullmatch(r'/x/items/('+ID+')/(initial|revision)/(think|answer|recording|retry-asr)',path)
        if method=='POST' and m:
            pid,phase,act=m.groups()
            if act in ('think','answer'): self.body(); return self.send_json(200,{'deadline':s.timer(pid,phase,act)})
            if act=='retry-asr':
                self.body(); s.retry_clip(pid,phase); return self.send_json(202,{'status':'queued'})
            try:size=int(self.headers.get('Content-Length','0'))
            except ValueError:bad("无法读取长度")
            if not 0<size<=6*1024*1024:bad("录音为空或超过6 MiB","audio_size",413)
            self.connection.settimeout(15)
            raw=self.rfile.read(size)
            if len(raw)!=size:bad("录音上传不完整","incomplete_upload",400)
            return self.send_json(202,{'status':s.upload(pid,phase,self.headers.get('X-Recording-ID',''),self.headers.get_content_type(),raw)})
        bad("不存在的实验接口","not_found",404)
class StudioServer(ApiServer):
    def __init__(self,port,service):
        from http.server import ThreadingHTTPServer
        self.service=service; self.origins=frozenset()
        ThreadingHTTPServer.__init__(self,('127.0.0.1',port),StudioHandler)
def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8775);p.add_argument('--db',required=True)
    p.add_argument('--asr-model');p.add_argument('--demo-fail-once',choices=['initial','revision'])
    p.add_argument('--wait-seconds',type=float,default=8);p.add_argument('--demo-delay',type=float,default=0)
    args=p.parse_args(); os.umask(0o077)
    if not (ROOT/'index.html').is_file():p.error('请在 e_frontend 安装锁定依赖并 npm run build')
    class Provider(KnowledgeDemoProvider):
        def generate(self,ctx):
            if args.demo_delay:time.sleep(min(15,max(0,args.demo_delay)))
            return super().generate(ctx)
    try:
        config=read_config()
        if config["MODEL_MODE"]=="compatible":
            if args.demo_fail_once or args.demo_delay:p.error("真实模型模式不接受演示故障参数")
            provider=CompatibleCoach(config); retrieval=CoachKnowledge()
        else: provider=Provider(args.demo_fail_once); retrieval=KnowledgeAdapter()
    except ValueError as exc:p.error(str(exc))
    s=Studio(args.db,provider=provider,retrieve=retrieval,timeout=args.wait_seconds,asr_model=args.asr_model)
    stop=threading.Event()
    def cleanup():
        while not stop.wait(60):
            with s.connect(immediate=True) as c:s.purge(c)
    threading.Thread(target=cleanup,daemon=True).start()
    try:
        with StudioServer(args.port,s) as srv:
            print(f'本机 E/D 实验 http://127.0.0.1:{srv.server_port} · 教练生成模式：{s.provider_mode}',flush=True);srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:stop.set();s.close()
if __name__=='__main__':main()
