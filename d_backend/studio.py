"""Local single-user E/D experiment; existing legacy records and API remain valid."""
import wave
import hashlib
import json, os, random, re, sqlite3, tempfile, subprocess, shutil, time, uuid, threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from .catalog import checked_index, topic_matches
from .service import PracticeService, Problem, PUBLIC_FIELDS
P=Path(__file__).resolve().parent
def bad(msg,code="invalid_request",status=400): raise Problem(status,code,msg)
def now(): return int(time.time()*1000)
def new_id(): return uuid.uuid4().hex
def j(x): return json.dumps(x,ensure_ascii=False)
def obj(x): return json.loads(x)
def integer(o,k,default,lo,hi):
    v=o.get(k,default)
    if type(v) is not int or not lo<=v<=hi: bad("时限或题数超出范围："+k)
    return v
FILTERS=("language","type","topic","subjectId","chapterId","questionId","excludeId")

ASR_MESSAGES = {
    "asr_not_configured": "本机尚未配置语音转写。",
    "asr_model_missing": "找不到配置的本机语音模型文件。",
    "asr_tools_missing": "本机缺少语音转写工具，或转码工具无法运行。",
    "asr_model_unusable": "本机语音转写引擎无法加载配置的模型。",
    "asr_probe_timeout": "本机语音转写模型的启动检查超时。",
}


def check_asr_model(model):
    """Probe the local engine once per service with silence, never user audio."""
    if model is None:
        return "asr_not_configured"
    if not model.is_file():
        return "asr_model_missing"
    ffmpeg, whisper = shutil.which("ffmpeg"), shutil.which("whisper-cli")
    if not ffmpeg or not whisper:
        return "asr_tools_missing"
    try:
        subprocess.run([ffmpeg, "-version"], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return "asr_tools_missing"
    try:
        with tempfile.TemporaryDirectory(prefix="local-de-asr-check-") as directory:
            sample = Path(directory) / "silence.wav"
            with wave.open(str(sample), "wb") as audio:
                audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                audio.writeframes(bytes(32000))
            subprocess.run([whisper, "-m", str(model.resolve()), "-f", str(sample),
                            "-l", "auto", "-dl", "-ng", "-t", "4"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True, timeout=30)
    except subprocess.TimeoutExpired:
        return "asr_probe_timeout"
    except (OSError, subprocess.SubprocessError, wave.Error):
        return "asr_model_unusable"
    return None


class Studio(PracticeService):
    def __init__(self,*a,asr_model=None,**kw):
        super().__init__(*a,**kw)
        self.catalog=obj((P/'e_catalog.json').read_text(encoding='utf-8'))
        try:
            self.index=checked_index(self.catalog,self.questions)
        except ValueError:
            super().close()
            raise
        self.by_id={q['question_id']:q for q in self.questions}
        self.asr_model=Path(asr_model) if asr_model else None
        self.asr_error = check_asr_model(self.asr_model)
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix="offline-asr")
        self.audio_lock=threading.RLock()
        with self.connect(immediate=True) as c:
            c.executescript("""CREATE TABLE IF NOT EXISTS de_session(id TEXT PRIMARY KEY, token TEXT UNIQUE, options TEXT NOT NULL, snapshots TEXT NOT NULL, ended INTEGER, created INTEGER);
            CREATE TABLE IF NOT EXISTS de_item(pid TEXT PRIMARY KEY, sid TEXT NOT NULL, pos INTEGER NOT NULL, timers TEXT DEFAULT '{}', abandoned INTEGER DEFAULT 0, UNIQUE(sid,pos));
            CREATE TABLE IF NOT EXISTS de_clip(pid TEXT, phase TEXT, id TEXT UNIQUE, mime TEXT, data BLOB, status TEXT, transcript TEXT, error TEXT, duration REAL, created INTEGER, PRIMARY KEY(pid,phase));""")
            c.execute("CREATE TABLE IF NOT EXISTS de_profile (slot INTEGER PRIMARY KEY CHECK(slot=1), id TEXT NOT NULL)")
            c.execute("INSERT OR IGNORE INTO de_profile VALUES(1,?)",(new_id(),))
            identity=c.execute("SELECT id FROM de_profile WHERE slot=1").fetchone()[0]
            self.profile_id=hashlib.sha256((identity+str(self.db.resolve())).encode()).hexdigest()
            c.execute("UPDATE de_clip SET status='failed', error='asr_interrupted' WHERE status IN ('queued','transcribing')")
            self.purge(c)
    def close(self):
        self.executor.shutdown(wait=True)
        super().close()

    @property
    def asr_available(self):
        return self.asr_error is None

    @property
    def asr_message(self):
        return ASR_MESSAGES.get(self.asr_error)

    def require_asr(self):
        if not self.asr_available:
            bad(self.asr_message, "asr_unavailable", 503)
    @staticmethod
    def purge(c):
        c.execute("UPDATE de_clip SET data=NULL,status='expired',error='recording_expired' WHERE data IS NOT NULL AND created < ? AND status NOT IN ('transcribing','queued')",(now()-3600000,))
    def match(self,o):
        if any(not isinstance(o.get(k,''),str) for k in FILTERS): bad("筛选值须为文本")
        return [q for q in self.questions if all(not o.get(k) or q.get(k)==o[k] for k in ('language','type')) and
                (not o.get('topic') or topic_matches(q['topic'],o['topic'])) and
                (not o.get('subjectId') or self.index.get(q['question_id'],(None,None))[0]==o['subjectId']) and
                (not o.get('chapterId') or self.index.get(q['question_id'],(None,None))[1]==o['chapterId']) and
                (not o.get('questionId') or q['question_id']==o['questionId']) and q['question_id']!=o.get('excludeId')]
    def put_item(self,c,sid,pos,q):
        pid=new_id(); t=time.time()
        c.execute("INSERT INTO practice(id,question,stage,created_at,updated_at) VALUES (?,?,'awaiting_initial',?,?)",(pid,j(q),t,t))
        cfg=obj(c.execute("SELECT options FROM de_session WHERE id=?",(sid,)).fetchone()[0])
        c.execute("UPDATE practice SET creation_provider=?,interview_track=? WHERE id=?",(j(self.coach_info),cfg.get('interview_track'),pid))
        c.execute("INSERT INTO de_item(pid,sid,pos) VALUES (?,?,?)",(pid,sid,pos))
        return pid
    def start_session(self,o):
        o=dict(o)
        if 'question_id' in o:
            alias=o.pop('question_id')
            if 'questionId' in o and o['questionId']!=alias: bad("题号不一致")
            o['questionId']=alias
        track=o.get('interview_track','professional')
        if track not in ('professional','academic'): bad("面试方向只接受 professional 或 academic","invalid_interview_track")
        allowed=set(FILTERS)|{'interview_track','practice_mode','client_request_id','questionCount','initialThinking','revisionThinking','initialSeconds','revisionSeconds','excludeIds'}
        if set(o)-allowed: bad("不支持的筛选或创建字段；没有院校、年份归属数据时不做推断。","unsupported_field")
        mode=o.get('practice_mode','random')
        if mode not in ('random','topic','mock'): bad("未知练习模式")
        count=integer(o,'questionCount',1,1,5)
        if mode=='mock' and count!=1: bad("模拟面试首版为单题")
        opts={**{k:o[k] for k in FILTERS if o.get(k)},'practice_mode':mode,'questionCount':count,'interview_track':track}
        for phase,default in [('initial',90),('revision',60)]:
            opts[phase+'Seconds']=integer(o,phase+'Seconds',default,5,300)
            opts[phase+'Thinking']=integer(o,phase+'Thinking',30 if phase=='initial' else 15,0,90)
        key=o.get('client_request_id')
        if key is not None and (not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,128}',key)): bad("无效请求键")
        exclude=o.get('excludeIds',[])
        if not isinstance(exclude,list) or len(exclude)>len(self.questions) or any(not isinstance(i,str) or not re.fullmatch(r'Q[0-9]{3}',i) for i in exclude):
            bad("排除题号列表格式不符","invalid_exclusions")
        if exclude: opts['excludeIds']=sorted(set(exclude))
        pool=[q for q in self.match(o) if q['question_id'] not in exclude]
        with self.connect(immediate=True) as c:
            existing=c.execute("SELECT * FROM de_session WHERE token=?",(key,)).fetchone() if key else None
            if existing:
                saved=obj(existing['options'])
                if 'interview_track' not in saved and 'interview_track' not in o:
                    opts.pop('interview_track',None)
                if saved!=opts: bad("相同请求键不能更换配置","request_conflict",409)
                return 200,c.execute('SELECT pid FROM de_item WHERE sid=? AND pos=0',(existing['id'],)).fetchone()[0]
            if len(pool)<count: bad(f"符合条件 {len(pool)} 题，不足本场 {count} 题","empty_or_short_pool",422)
            qs=[{k:q[k] for k in PUBLIC_FIELDS} for q in random.sample(pool,count)]
            sid=new_id(); c.execute("INSERT INTO de_session VALUES (?,?,?,?,NULL,?)",(sid,key,j(opts),j(qs),now()))
            return 201,self.put_item(c,sid,0,qs[0])
    def next_item(self,sid):
        with self.connect(immediate=True) as c:
            s=c.execute("SELECT * FROM de_session WHERE id=?",(sid,)).fetchone()
            if not s: bad("没有该场次","not_found",404)
            if s['ended']: bad("本场已经结束","ended",409)
            row=c.execute("SELECT i.*,p.stage FROM de_item i JOIN practice p ON p.id=i.pid WHERE sid=? ORDER BY pos DESC LIMIT 1",(sid,)).fetchone()
            if row['stage']!='complete': return row['pid']
            pos=row['pos']+1; qs=obj(s['snapshots'])
            if pos>=len(qs): bad("本场已完成","ended",409)
            return self.put_item(c,sid,pos,qs[pos])
    def finish_group(self,sid):
        with self.connect(immediate=True) as c:
            if not c.execute('SELECT 1 FROM de_session WHERE id=?',(sid,)).fetchone(): bad("没有该场次","not_found",404)
            rows=c.execute('SELECT i.pid,p.stage FROM de_item i JOIN practice p ON p.id=i.pid WHERE sid=?',(sid,)).fetchall()
            if any(r['stage'].endswith('_running') for r in rows): bad("请等待生成结束","busy",409)
            c.execute('UPDATE de_session SET ended=COALESCE(ended,?) WHERE id=?',(now(),sid))
            for r in rows:
                if r['stage']!='complete':
                    c.execute('UPDATE de_item SET abandoned=1 WHERE pid=?',(r['pid'],))
                    c.execute("UPDATE de_clip SET data=NULL, status='expired',error='abandoned' WHERE pid=? AND data IS NOT NULL",(r['pid'],))
    def _meta(self,c,pid):
        return c.execute("SELECT i.*,s.options,s.ended FROM de_item i JOIN de_session s ON s.id=i.sid WHERE i.pid=?",(pid,)).fetchone()
    def timer(self,pid,phase,kind):
        with self.connect(immediate=True) as c:
            m=self._meta(c,pid); row=self.read(c,pid)
            if not m or m['abandoned'] or row['stage']!='awaiting_'+phase: bad("阶段不匹配","stage_conflict",409)
            cfg=obj(m['options']); times=obj(m['timers'])
            if cfg['practice_mode']!='mock': bad("非模拟轮次无计时","mode_conflict",409)
            key=phase+'_'+kind
            if key not in times:
                times[key]=now()+1000*cfg[phase+('Thinking' if kind=='think' else 'Seconds')]
                c.execute('UPDATE de_item SET timers=? WHERE pid=?',(j(times),pid))
            return times[key]
    def _item_view(self,row,meta,cfg,clips):
        base=self.view(row)
        return {**base,'practice_mode':cfg['practice_mode'],'provider_mode':base['mode'],'config':cfg,
                'session_id':meta['sid'],'position':meta['pos']+1,'abandoned':bool(meta['abandoned']),
                'created_at':round(row['created_at']*1000),
                'completed_at':round(row['updated_at']*1000) if row['stage']=='complete' else None,
                'deadlines':obj(meta['timers']),'recordings':clips}

    def data(self,pid):
        with self.connect(immediate=True) as c:
            row=self.expire(c,self.read(c,pid))
            self.purge(c)
            meta=self._meta(c,pid)
            if not meta: return self.view(row)
            clips={r['phase']:dict(r) for r in c.execute(
                'SELECT phase,id,status,transcript,error,duration FROM de_clip WHERE pid=?',(pid,))}
        return self._item_view(row,meta,obj(meta['options']),clips)

    def has_open_sessions(self):
        # Configuration checks do not need answers, evidence, audio or decoded record views.
        # A group may be complete even though its implicit end was never written to SQLite.
        with self.connect() as c:
            rows=c.execute("""SELECT s.snapshots, (SELECT count(*) FROM de_item i
                                                      JOIN practice p ON p.id=i.pid
                                                      WHERE i.sid=s.id AND p.stage='complete') AS done
                              FROM de_session s WHERE s.ended IS NULL""")
            return any(r['done']!=len(obj(r['snapshots'])) for r in rows)

    def overview(self,sid=None):
        # One snapshot across records, groups and clips. Only genuinely expired generation
        # leases trigger individual repairs; do not load the recording BLOBs to list history.
        with self.connect(immediate=True) as c:
            self.purge(c)
            args=() if sid is None else (sid,)
            group_filter='' if sid is None else ' WHERE id=?'
            item_filter='' if sid is None else ' WHERE i.sid=?'
            clip_filter='' if sid is None else ' WHERE pid IN (SELECT pid FROM de_item WHERE sid=?)'
            sessions=[dict(r) for r in c.execute(
                'SELECT id,options,created,ended,snapshots FROM de_session'+group_filter+' ORDER BY created DESC',args)]
            if sid is not None and not sessions: bad('没有该场次','not_found',404)
            items=c.execute("""SELECT p.*,i.sid,i.pos,i.timers,i.abandoned
                               FROM de_item i JOIN practice p ON p.id=i.pid"""+item_filter+' ORDER BY i.rowid DESC',args).fetchall()
            rows=[(self.expire(c,item),item) for item in items]
            clip_rows=c.execute('SELECT pid,phase,id,status,transcript,error,duration FROM de_clip'+clip_filter,args).fetchall()

        from collections import defaultdict
        from .coach_contract import summarize
        configs={}
        for s in sessions:
            s['size']=len(obj(s.pop('snapshots')))
            configs[s['id']]=s['options']=obj(s['options'])
            s['interview_track']=s['options'].get('interview_track')
        clips=defaultdict(dict)
        for row in clip_rows:
            clip=dict(row)
            clips[clip.pop('pid')][clip['phase']]=clip
        records=[]
        done_by_session=defaultdict(list)
        for row,meta in rows:
            record=self._item_view(row,meta,dict(configs[meta['sid']]),clips.get(row['id'],{}))
            records.append(record)
            if record['stage']=='complete':
                done_by_session[meta['sid']].append(record)
        for s in sessions:
            done=done_by_session.get(s['id'],[])
            if any((r['evidence']['revision'] or {}).get('coach') for r in done):
                s['summary']={**summarize(done),'session_id':s['id']}
            if not s['ended'] and done and len(done)==s['size']:
                s['ended']=max(r['completed_at'] for r in done)
        return {'records':records,'sessions':sessions}
    def submit(self,pid,stage,answer=None,retry=False):
        with self.connect() as c:
            m=self._meta(c,pid)
            if m:
                if m['abandoned']: bad("本轮已结束","abandoned",409)
                if obj(m['options'])['practice_mode']=='mock' and not retry:
                    clip=c.execute('SELECT status,transcript FROM de_clip WHERE pid=? AND phase=?',(pid,stage)).fetchone()
                    if not clip or clip['status']!='ready' or answer!=clip['transcript']: bad("本阶段须使用锁定录音的真实转写","voice_required",409)
        return super().submit(pid,stage,answer,retry)
    def upload(self,pid,phase,token,mime,data):
        if not re.fullmatch(r'[0-9a-f]{32}',token): bad("录音标识格式不符")
        if mime not in {'audio/webm','audio/mp4','audio/ogg','audio/wav','audio/x-wav'}: bad("不支持的音频容器","unsupported_audio",415)
        if not data or len(data)>6*1024*1024: bad("录音为空或超过6 MiB","audio_size",413)
        with self.audio_lock,self.connect(immediate=True) as c:
            self.purge(c); m=self._meta(c,pid); row=self.read(c,pid)
            old=c.execute('SELECT id,status FROM de_clip WHERE pid=? AND phase=?',(pid,phase)).fetchone()
            if old:
                if old['id']==token: return old['status']
                if obj(m['options'])['practice_mode']=='mock': bad("本段已有锁定录音","recording_locked",409)
            if not m or m['abandoned'] or row['stage']!='awaiting_'+phase: bad("阶段不匹配","stage_conflict",409)
            if obj(m['options'])['practice_mode']=='mock' and phase+'_answer' not in obj(m['timers']): bad("请先开始作答","timer_not_started",409)
            if obj(m['options'])['practice_mode']=='mock' and now()>obj(m['timers'])[phase+'_answer']+15000: bad("本段录音已过上传宽限，请结束本轮重开","upload_window_closed",409)
            other=c.execute('SELECT pid,phase FROM de_clip WHERE id=?',(token,)).fetchone()
            if other and (other['pid']!=pid or other['phase']!=phase): bad("录音不属于该练习阶段","recording_owner",409)
            if old and old['status'] in ('queued','transcribing'): bad("已在转写","busy",409)
            self.require_asr()
            active,total=c.execute("SELECT COUNT(*),COALESCE(SUM(length(data)),0) FROM de_clip WHERE data IS NOT NULL").fetchone()
            if active>=8 or total+len(data)>48*1024*1024: bad("本地录音队列已满","audio_quota",429)
            if old: c.execute('DELETE FROM de_clip WHERE pid=? AND phase=?',(pid,phase))
            c.execute("INSERT INTO de_clip VALUES (?,?,?,?,?,'queued',NULL,NULL,NULL,?)",(pid,phase,token,mime,data,now()))
        self.executor.submit(self.recognize,pid,phase,token); return 'queued'
    def retry_clip(self,pid,phase):
        with self.audio_lock,self.connect(immediate=True) as c:
            self.purge(c); m=self._meta(c,pid)
            if not m or m['abandoned']: bad("本轮不存在或已结束","ended",409)
            r=c.execute("SELECT id,status,length(data) n FROM de_clip WHERE pid=? AND phase=?",(pid,phase)).fetchone()
            if not r: bad("没有该录音","missing_recording",404)
            if r['status']!='failed' or not r['n']: bad("当前录音不可重试","not_retryable",409)
            self.require_asr()
            c.execute("UPDATE de_clip SET status='queued',error=NULL WHERE id=?",(r['id'],))
        self.executor.submit(self.recognize,pid,phase,r['id'])
    def recognize(self,pid,phase,token):
        with self.connect(immediate=True) as c:
            r=c.execute("SELECT * FROM de_clip WHERE id=? AND status='queued'",(token,)).fetchone()
            if not r:return
            m=self._meta(c,pid); cfg=obj(m['options'])
            c.execute("UPDATE de_clip SET status='transcribing' WHERE id=?",(token,))
        code='asr_unavailable'; text=None; duration=None
        try:
            if not self.asr_model or not self.asr_model.is_file() or not all(shutil.which(x) for x in ('ffmpeg','whisper-cli')): raise RuntimeError
            with tempfile.TemporaryDirectory(prefix='local-de-voice-') as d:
                raw=Path(d)/'clip'; raw.write_bytes(r['data']); wav=Path(d)/'speech.wav'; limit=cfg[phase+'Seconds'] if cfg['practice_mode']=='mock' else 300
                code='invalid_audio'
                # Explicit media container, file-only protocols, one bounded audio stream; no remote sources.
                fmt={'audio/webm':'matroska','audio/mp4':'mov','audio/ogg':'ogg','audio/wav':'wav','audio/x-wav':'wav'}[r['mime']]
                subprocess.run(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file','-f',fmt,'-i',str(raw),'-vn','-map','0:a:0','-t',str(limit+2),'-ac','1','-ar','16000','-c:a','pcm_s16le',str(wav)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=35)
                import math, array
                with wave.open(str(wav)) as w:
                    duration=w.getnframes()/w.getframerate(); signal=array.array('h',w.readframes(w.getnframes()))[::16]
                if not .15<=duration<=limit+1: code='audio_duration'; raise ValueError
                if not signal or math.sqrt(sum(v*v for v in signal)/len(signal))<25: code='no_speech'; raise ValueError
                code='asr_failed'; out=str(Path(d)/'words')
                # Preserve the spoken answer, even when the prompt is in another language.
                subprocess.run(['whisper-cli','-m',str(self.asr_model),'-f',str(wav),'-l','auto','-otxt','-of',out,'-nt','-ng','-t','4'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=360)
                words=Path(out+'.txt').read_text().strip()
                if not words or len(words)>8000 or words in ('[BLANK_AUDIO]','(silence)'): code='no_speech'; raise ValueError
                text=words
        except (OSError,RuntimeError,ValueError,subprocess.SubprocessError,EOFError,wave.Error): pass
        with self.connect(immediate=True) as c:
            if text is None:
                c.execute("UPDATE de_clip SET status='failed',error=?,duration=? WHERE id=? AND status='transcribing'",(code,duration,token))
            else:
                saved=c.execute("UPDATE de_clip SET status='ready',transcript=?,data=NULL,error=NULL,duration=? WHERE id=? AND status='transcribing'",(text,duration,token)).rowcount
        # A closed browser should not stop a recorded simulation. The D endpoint
        # treats concurrent/repeated submissions of identical text as idempotent.
        if text and saved and cfg['practice_mode']=='mock':
            try: self.submit(pid,phase,text)
            except Problem: pass
