"""Official E UI launcher; no secret persisted by this launcher."""
import argparse, getpass, os, shutil, sys, threading, warnings, webbrowser
from pathlib import Path

def ask(label, default=''):
    value=input(f'{label} [{default}]：').strip()
    return value or default

def main():
    if sys.version_info[:2] < (3,10):
        raise SystemExit('请安装 Python 3.10 或以上。')
    from d_backend.coach_api import CompatibleCoach, CoachKnowledge, read_config
    from d_backend.knowledge import KnowledgeDemoProvider
    from d_backend.question_bank import load_questions
    from d_backend.studio import Studio
    from d_backend.studio_server import ROOT, StudioServer
    p=argparse.ArgumentParser()
    modes=p.add_mutually_exclusive_group()
    modes.add_argument('--demo',action='store_true')
    modes.add_argument('--configured',action='store_true',help='读取用户自己的环境变量或 .env；无配置则拒绝启动')
    p.add_argument('--port',type=int)
    p.add_argument('--no-open',action='store_true')
    p.add_argument('--knowledge-root',type=Path,help='已授权的 C 岗 c_knowledge 文件夹')
    p.add_argument('--db',type=Path,help='自选本机数据库路径')
    args=p.parse_args()
    if not (ROOT/'index.html').is_file():
        raise SystemExit('缺少 E 的网页构建产物；从开发仓库运行请先 npm ci && npm run build。')
    os.umask(0o077)
    if args.knowledge_root:
        if not args.knowledge_root.is_dir():
            raise SystemExit('C 资料目录不存在。')
        os.environ['DE_C_KNOWLEDGE_ROOT']=str(args.knowledge_root.resolve())
    demo=args.demo
    if not demo and not args.configured:
        print('经金面试陪练（E 岗正式界面）')
        print('0 规则演示（不调用模型）  1 自有 API（两阶段模型调用）')
        choice=ask('选择','0')
        if choice not in ('0','1'):raise SystemExit('请选择 0 或 1。')
        demo=choice=='0'
    if demo:
        provider=KnowledgeDemoProvider()
        print('规则演示：非真实模型，不计费。')
    else:
        if args.configured:
            cfg=read_config()
            if cfg['MODEL_MODE']!='compatible':
                raise SystemExit('未配置真实模型。请填写自己的 .env 或重新选择规则演示。')
        else:
            if not sys.stdin.isatty():
                raise SystemExit('请输入到支持隐藏输入的系统终端。')
            print('在线模式会将题面、作答、必要的知识库节选发送到你选择的服务商，可能计费。不要提交私密信息。')
            base=ask('Base URL','https://nexatoken.net/v1')
            wire=ask('接口 chat / responses','responses')
            model=ask('你的模型名','gpt-5.6-sol' if base.rstrip('/').endswith('nexatoken.net/v1') else '')
            effort=ask('推理等级（Responses可选）','medium') if wire=='responses' else ''
            mode=ask('JSON 输出 prompt / format','prompt') if wire=='responses' else 'format'
            with warnings.catch_warnings():
                warnings.simplefilter('error',getpass.GetPassWarning)
                key=getpass.getpass('API Key（隐藏输入，不保存）：').strip()
            if not key and not base.startswith(('http://127.0.0.1:', 'http://localhost:')):
                return
            cfg=read_config(Path(__file__)/'no-config',{
                'MODEL_MODE':'compatible','MODEL_WIRE_API':wire,'MODEL_BASE_URL':base,
                'MODEL_NAME':model,'MODEL_REASONING_EFFORT':effort,'MODEL_VERBOSITY':'medium' if wire=='responses' else '',
                'MODEL_JSON_MODE':mode,'MODEL_TIMEOUT_SECONDS':'180','MODEL_API_KEY':key})
            del key
        provider=CompatibleCoach(cfg)
        del cfg
        print(f'在线模式：{provider.model} · {provider.wire}；服务商收费和留存政策需自行确认。')
    retrieval=CoachKnowledge()
    home=Path.home()/'.jingjin-e-studio-v7'
    home.mkdir(mode=0o700,exist_ok=True)
    port=args.port if args.port is not None else (18869 if demo else 18868)
    db=args.db or home/('demo.sqlite3' if demo else 'practice.sqlite3')
    db.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    m=os.getenv('DE_ASR_MODEL','')
    audio=m if m and Path(m).is_file() and all(shutil.which(x) for x in ('ffmpeg','whisper-cli')) else None
    with StudioServer(port,None) as srv:
        service=Studio(db,provider=provider,retrieve=retrieval,timeout=2,asr_model=audio)
        try:
            srv.service=service
            stop=threading.Event()
            def purge():
                while not stop.wait(60):
                    with service.connect(immediate=True) as con: service.purge(con)
            threading.Thread(target=purge,daemon=True).start()
            url=f'http://127.0.0.1:{srv.server_port}/'
            print(f'已就绪 {url} · {len(load_questions())}题 · Ctrl+C退出。',flush=True)
            if not args.no_open: webbrowser.open(url)
            srv.serve_forever()
        finally:
            stop.set();service.close()
if __name__=='__main__':
    try:main()
    except (KeyboardInterrupt,EOFError):pass
    except getpass.GetPassWarning:raise SystemExit('终端不支持隐藏输入，已停止。') from None
    except OSError:raise SystemExit('启动失败：检查端口占用、目录权限和解压完整性。') from None
    except ValueError as e:raise SystemExit('启动失败：请检查 API 配置、题库和文件路径。') from None
