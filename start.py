"""Repository local launcher; the default is a free rules demo, not an API call."""
import argparse, os, shutil, threading, webbrowser
from pathlib import Path
from d_backend.coach_api import CoachKnowledge
from d_backend.knowledge import KnowledgeDemoProvider, configure_c_root
from d_backend.studio import Studio
from d_backend.studio_server import ROOT, StudioServer
from c_knowledge.kb_paths import knowledge_root

def main():
    p=argparse.ArgumentParser(description="经纬·问鼎 v13 团队仓库本机练习")
    p.add_argument("--port",type=int,default=8776)
    p.add_argument("--profile",type=Path,default=Path(__file__).resolve().parent/".local-studio/v13")
    p.add_argument("--knowledge-root",type=Path,help="已授权的被动数据目录；不加载其中的Python代码")
    p.add_argument("--asr-model",type=Path)
    p.add_argument("--no-open",action="store_true")
    p.add_argument("--demo-fail-once",choices=["initial","revision"],help="只用于独立临时测试库")
    p.add_argument("--wait-seconds",type=float,default=8)
    args=p.parse_args()
    os.umask(0o077)
    if not (ROOT/"index.html").is_file():
        p.error("请先运行 npm --prefix e_frontend ci 和 npm --prefix e_frontend run build。")
    if args.knowledge_root:
        root=args.knowledge_root.expanduser().resolve()
        if not root.is_dir():p.error("知识库目录不存在；不配置外部资料也可进入规则演示。")
        os.environ["JINGWEI_KB_DIR"]=str(root)
    configure_c_root()
    home=args.profile.expanduser().resolve();home.mkdir(parents=True,exist_ok=True)
    m=args.asr_model
    asr=m if m and m.is_file() and all(shutil.which(x) for x in ("ffmpeg","whisper-cli")) else None
    # Environment API credentials are not consumed automatically by this user-facing launcher.
    provider=KnowledgeDemoProvider(args.demo_fail_once)
    service=Studio(home/"demo.sqlite3",provider=provider,retrieve=CoachKnowledge(),timeout=args.wait_seconds,asr_model=asr)
    stop=threading.Event()
    try:
        with StudioServer(args.port,service,web_config=True,data_dir=home) as srv:
            def purge():
                while not stop.wait(60):srv.purge_current()
            threading.Thread(target=purge,daemon=True).start()
            url=f"http://127.0.0.1:{srv.server_port}/"
            print(f"经纬·问鼎 v13 · {len(service.questions)}题 · 默认免费规则模式 · {url}",flush=True)
            meta=srv.kb_counts
            if not meta["passages"]:print("C 教材索引未配置；题目陪练可用，引用不足时明确提示。",flush=True)
            if not args.no_open:webbrowser.open(url)
            try:srv.serve_forever()
            finally:stop.set();srv.close_current()
    except KeyboardInterrupt:pass
    except OSError:raise SystemExit("启动失败：请确认端口未被占用、目录可写。") from None
    finally:
        if "srv" not in locals():service.close()

if __name__=="__main__":main()
