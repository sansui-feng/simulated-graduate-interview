"""Isolated same-origin HTTP server for the experimental E interface."""
import argparse, json, mimetypes, os, re, secrets, threading, time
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
        # The optional learning endpoint must not hold the practice lock during lookup.
        path=urlsplit(self.path).path
        m=re.fullmatch(r'/x/items/('+ID+r')/supplement',path)
        if m:
            return self.supplement(method,m[1])
        # Serialize the dependency swap with every request (including old /api endpoints).
        # Background model/audio workers remain concurrent; active jobs block swapping.
        with self.server.service_lock:
            return self._dispatch_locked(method)
    def supplement(self,method,pid):
        try:
            self.reject_untrusted()
            if method!='GET':bad("不支持的方法","method_not_allowed",405)
            # Snapshot the persisted question while holding the lock. No user-supplied path/topic/answer.
            with self.server.service_lock:
                if self.server._closed:bad("本机服务已结束","closed",503)
                q=dict(self.server.service.data(pid)["question"])
            from .supplement import public_recommendation
            self.send_json(200,public_recommendation(q))
        except Problem as e:self.send_json(e.status,{'error':{'code':e.code,'message':e.message}})
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        except Exception:
            self.send_json(200,{'status':'search_incomplete','stage':'finance_whitelist','material':None})
    def _dispatch_locked(self,method):
        if self.server._closed:return self.send_json(503,{'error':{'code':'closed','message':'本机服务已结束。'}})
        path=urlsplit(self.path).path
        try:
            self.reject_untrusted()
            # Compare the browser's displayed generation, and enqueue the operation,
            # while holding the SAME lock as configure(). No old/new-provider race.
            revision=self.headers.get('X-Model-Revision')
            guarded=path.startswith(('/api/practice','/x/sessions','/x/items','/x/state'))
            if guarded and (method=='POST' or revision is not None):
                if revision != self.server.model_revision:
                    bad("模型配置已更改。操作已停止，草稿仍保存在本机；请核对当前配置后再操作。",
                        "model_config_changed",409)
            if path.startswith('/api/practice'): return super().dispatch(method)
            if path.startswith('/x/'): return self.extra(method,path)
            if method not in ('GET','HEAD'): bad("不支持的方法","method_not_allowed",405)
            rel=unquote(path).lstrip('/') or 'index.html'; f=(ROOT/rel).resolve()
            if not f.is_relative_to(ROOT) or not f.is_file(): bad("没有这个网页资源","not_found",404)
            data=f.read_bytes()
            if f == ROOT/'index.html':
                # Vite and static/file demos keep E's offline service by default.
                data=data.replace(b'<html ',b'<html data-de-studio ',1)
                # A small visible status line; the E app, its routes and layout remain unchanged.
                meta=self.server.kb_counts
                line='<div style="text-align:center;background:#eef5f0;color:#284c39;font:12px/1.7 system-ui" role="status">经纬·问鼎 v13 · 本机服务已连接 · C 教材 {} 本 / {:,} 个可检索片段</div>'.format(meta['books'],meta['passages'])
                if not meta['passages']:
                    from c_knowledge.index_setup import missing_index_hint
                    from c_knowledge.kb_paths import knowledge_root
                    from html import escape
                    line += '<p style="text-align:center;margin:.4em" role="note">' + escape(missing_index_hint(knowledge_root())) + '</p>'
                data=data.replace(b'<body>',('<body>'+line).encode(),1)
            self.send_response(200); self.send_header('Content-Type',mimetypes.guess_type(f.name)[0] or 'application/octet-stream'); self.send_header('Content-Length',str(len(data))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.end_headers()
            if method=='GET':self.wfile.write(data)
        except Problem as e: self.send_json(e.status,{'error':{'code':e.code,'message':e.message}})
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError): pass
        except Exception: self.send_json(500,{'error':{'code':'internal_error','message':'本地服务无法完成请求。'}})
    def extra(self,method,path):
        s=self.server.service
        if path=='/x/v13-stop' and method=='POST':
            expected=os.environ.get('JJ_V11_CTRL','')
            if not expected or not secrets.compare_digest(self.headers.get('X-Owner-Control',''),expected):bad('不允许此操作','forbidden',403)
            self.send_json(200,{'stopping':True});threading.Thread(target=self.server.shutdown,daemon=True).start();return
        if path=='/x/v13-health' and method=='GET':
            return self.send_json(200,{'app':'jingwei-tracks-v13','knowledge':self.server.kb_counts, 'asr':s.asr_available, 'provider':s.provider_mode,'questions':len(s.questions)})
        if path=='/x/model-config':
            if not self.server.web_config:bad("此启动方式不支持网页设置","config_disabled",404)
            origin=self.headers.get('Origin')
            same_origin='http://'+self.headers.get('Host','')
            if (origin and origin!=same_origin) or self.headers.get('Sec-Fetch-Site','same-origin') not in ('same-origin','none'):
                bad("必须从本机同源页面设置","config_origin",403)
            if method=='GET':return self.send_json(200,self.server.model_state())
            if method!='POST':bad("不支持的方法","method_not_allowed",405)
            if origin!=same_origin or not secrets.compare_digest(self.headers.get('X-Config-Token',''),self.server.config_token):
                bad("设置授权已失效，请从本机页面刷新","config_origin",403)
            if self.headers.get_content_type()!='application/json':bad("设置仅接受 JSON","invalid_content_type",415)
            value=self.body()
            if value.get('action')=='reauthenticate':
                return self.send_json(200,self.server.reauthenticate(value))
            return self.send_json(200,self.server.configure(value))
        if method=='GET' and path=='/x/catalog':
            return self.send_json(200,{**s.catalog,'questions':s.questions,'coach':s.coach_info,
                                       'profile_id':s.profile_id, 'model_revision':self.server.model_revision, 'model_destination':self.server.destination(),
                                       'asr_configured':s.asr_available,'asr_message':s.asr_message})
        if method=='GET' and path=='/x/count':
            pairs=parse_qs(urlsplit(self.path).query)
            if set(pairs)-set(FILTERS): bad("筛选字段尚未支持","unsupported_filter")
            return self.send_json(200,{'count':len(s.match({k:v[0] for k,v in pairs.items()})),'mapping_status':s.catalog['status']})
        if method=='GET' and path=='/x/state': return self.send_json(200,s.overview())
        m=re.fullmatch(r'/x/sessions/('+ID+')/state',path)
        if method=='GET' and m: return self.send_json(200,s.overview(m[1]))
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
            s.require_asr()
            try:size=int(self.headers.get('Content-Length','0'))
            except ValueError:bad("无法读取长度")
            if not 0<size<=6*1024*1024:bad("录音为空或超过6 MiB","audio_size",413)
            self.connection.settimeout(15)
            raw=self.rfile.read(size)
            if len(raw)!=size:bad("录音上传不完整","incomplete_upload",400)
            return self.send_json(202,{'status':s.upload(pid,phase,self.headers.get('X-Recording-ID',''),self.headers.get_content_type(),raw)})
        bad("不存在的实验接口","not_found",404)
class StudioServer(ApiServer):
    def __init__(self,port,service,*,web_config=False,data_dir=None):
        from http.server import ThreadingHTTPServer
        self.service=service; self.origins=frozenset()
        import sqlite3
        from contextlib import closing
        from c_knowledge.kb_paths import knowledge_root
        db=knowledge_root()/'01-教材知识库'/'.textbook-index.sqlite3'
        books,passages=0,0
        try:
            if db.is_file():
                with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
                    books,passages=c.execute('SELECT count(DISTINCT book_id),count(*) FROM passages').fetchone()
        except (OSError,sqlite3.Error):books,passages=0,0
        self.kb_counts={'books':books,'passages':passages}
        self.service_lock=threading.RLock()
        self._closed=False
        self.web_config=web_config
        self.data_dir=Path(data_dir) if data_dir is not None else None
        if web_config and self.data_dir is None:raise ValueError("网页配置需要数据目录")
        self.config_token=secrets.token_urlsafe(32)
        self.model_revision=secrets.token_hex(16)  # public opaque generation, never the credential/config token
        self.public_config={}
        ThreadingHTTPServer.__init__(self,('127.0.0.1',port),StudioHandler)

    def purge_current(self):
        with self.service_lock:
            if not self._closed:
                with self.service.connect(immediate=True) as c:self.service.purge(c)

    def close_current(self):
        with self.service_lock:
            if not self._closed:
                self._closed=True
                self.service.close()
                if hasattr(self.service.provider, "key"):self.service.provider.key=""


    def blocked(self):
        s=self.service
        with s.active_lock:
            if s.active:return True
        # Include ASR jobs and persisted standalone legacy attempts. For Studio
        # groups check effective completion even when ended was not persisted.
        with s.connect() as c:
            if c.execute("SELECT 1 FROM de_clip WHERE status IN ('queued','transcribing') LIMIT 1").fetchone():return True
            if c.execute("SELECT 1 FROM practice p LEFT JOIN de_item i ON i.pid=p.id WHERE i.pid IS NULL AND p.stage!='complete' LIMIT 1").fetchone():return True
        return s.has_open_sessions()

    def destination(self):
        # Show the destination origin, never credentials, query strings or a possibly private path.
        u=urlsplit(getattr(self.service.provider,'url',''))
        return (u.scheme+'://'+u.netloc) if u.hostname else ''

    def recoverable_auth(self):
        if not isinstance(self.service.provider,CompatibleCoach):return False
        with self.service.connect() as c:
            return c.execute("""SELECT 1 FROM practice p JOIN de_item i ON i.pid=p.id
                WHERE p.stage IN ('initial_failed','revision_failed') AND p.error='provider_auth'
                AND i.abandoned=0 LIMIT 1""").fetchone() is not None

    def rotate_config(self):
        self.config_token=secrets.token_urlsafe(32)
        self.model_revision=secrets.token_hex(16)

    def reauthenticate(self,value):
        # Credential-only change for a saved 401/403. No job queued, no DB switch,
        # no endpoint change and no replay until the user explicitly requests it.
        if set(value)!={'action','api_key'}:bad('仅可更新本服务的密钥','invalid_config')
        key=value['api_key']
        if not isinstance(key,str) or not 1<=len(key)<=4096 or any(not 33<=ord(c)<=126 for c in key):
            bad('请检查新密钥的格式','invalid_config')
        if not self.recoverable_auth():bad('当前没有可重新认证的作答','config_busy',409)
        with self.service.active_lock:
            if self.service.active:bad('请等待当前生成结束','config_busy',409)
            self.service.provider.key=key
        self.rotate_config()
        return self.model_state()

    def model_state(self):
        return {'enabled':bool(self.web_config),'mode':self.service.provider_mode,
                'model':self.service.coach_info.get('model') or '',
                'wire':self.service.coach_info.get('wire') or '',
                'reasoning_effort':self.service.coach_info.get('reasoning_effort') or '',
                'configured':self.service.provider_mode=='compatible',
                'base_url':self.public_config.get('base_url',''),
                'model_revision':self.model_revision,'destination':self.destination(),
                'can_reauthenticate':self.recoverable_auth(),'token':self.config_token,'blocked':self.blocked()}

    def configure(self,value):
        if self.blocked():bad("请完成或结束当前练习后再切换模型","config_busy",409)
        fields={'mode','base_url','wire','model','reasoning_effort','api_key'}
        if set(value)-fields or any(not isinstance(v,str) for v in value.values()):
            bad("设置字段无效","invalid_config")
        mode=value.get('mode')
        if mode not in ('demo','compatible'):bad("请选择模型模式","invalid_config")
        if mode=='demo' and set(value)!={'mode'}:bad("演示模式不接受模型配置","invalid_config")
        if len(value.get('api_key',''))>4096 or len(value.get('base_url',''))>1024:bad("设置字段过长","invalid_config")
        old=self.service
        public={}
        try:
            if mode=='compatible':
                env={'MODEL_MODE':'compatible','MODEL_BASE_URL':value.get('base_url',''),
                     'MODEL_WIRE_API':value.get('wire',''), 'MODEL_NAME':value.get('model',''),
                     'MODEL_API_KEY':value.get('api_key',''),
                     'MODEL_REASONING_EFFORT':value.get('reasoning_effort',''),
                     'MODEL_JSON_MODE':'prompt'}
                cfg=read_config(self.data_dir,env)
                if not value.get('wire') in ('chat','responses'):bad("请选择接口类型","invalid_config")
                provider=CompatibleCoach(cfg);retrieve=CoachKnowledge()
                public={'base_url':cfg['MODEL_BASE_URL']}
                del cfg,env
            else:
                provider=KnowledgeDemoProvider();retrieve=CoachKnowledge()
            replacement=Studio(self.data_dir/('practice.sqlite3' if mode=='compatible' else 'demo.sqlite3'),
                               provider=provider,retrieve=retrieve,timeout=old.timeout,asr_model=old.asr_model)
        except Problem:
            raise
        except Exception:
            # Never include raw input, provider configuration or exception text in replies.
            bad("模型设置无效，检查地址、接口类型、模型名称、Key 格式及本地目录","invalid_config")
        self.service=replacement;self.public_config=public
        old.close()
        if hasattr(old.provider, "key"):old.provider.key=""
        self.rotate_config()
        return self.model_state()
def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8775);p.add_argument('--db',required=True)
    p.add_argument('--asr-model');p.add_argument('--demo-fail-once',choices=['initial','revision'])
    p.add_argument('--configured',action='store_true',help='Explicit: read own API config; may incur cost')
    p.add_argument('--wait-seconds',type=float,default=8);p.add_argument('--demo-delay',type=float,default=0)
    args=p.parse_args(); os.umask(0o077)
    if not (ROOT/'index.html').is_file():p.error('请在 e_frontend 安装锁定依赖并 npm run build')
    class Provider(KnowledgeDemoProvider):
        def generate(self,ctx):
            if args.demo_delay:time.sleep(min(15,max(0,args.demo_delay)))
            return super().generate(ctx)
    try:
        config=read_config() if args.configured else {"MODEL_MODE":"demo"}
        if config["MODEL_MODE"]=="compatible":
            if args.demo_fail_once or args.demo_delay:p.error("真实模型模式不接受演示故障参数")
            provider=CompatibleCoach(config); retrieval=CoachKnowledge()
        else: provider=Provider(args.demo_fail_once); retrieval=CoachKnowledge()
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
