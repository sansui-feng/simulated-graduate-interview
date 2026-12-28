"""Run the official E UI locally. Default free rules demo; online is opt-in."""
import argparse
import getpass
import os
import sys
import threading
import warnings
import webbrowser
from pathlib import Path


def ask(label, default=""):
    value = input(f"{label} [{default}]：").strip()
    return value or default


def interactive_config(read_config):
    """Prompt for own API config without storing or echoing its key."""
    if not sys.stdin.isatty():
        raise SystemExit("交互模式需要支持隐藏输入的系统终端；规则练习请使用 --demo。")
    print("经纬·问鼎 v13 · E 岗正式网页")
    print("0 规则演示（不调用模型）  1 自有 API（两阶段模型调用，可能计费）")
    choice = ask("选择", "0")
    if choice == "0":
        return None
    if choice != "1":
        raise SystemExit("请选择 0 或 1。")
    print("在线模式会将题面、作答和必要的知识证据发送给你选择的服务商；请勿输入私密信息。")
    base = ask("服务商 Base URL（不含接口尾缀）")
    wire = ask("协议 chat / responses", "responses")
    model = ask("模型名")
    effort = ask("推理等级（Responses 可选）", "medium") if wire == "responses" else ""
    json_mode = ask("JSON 输出 prompt / format", "prompt") if wire == "responses" else "format"
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        key = getpass.getpass("API Key（隐藏输入，不保存）：").strip()
    try:
        # Explicit values only: do not inherit unrelated .env settings in this mode.
        return read_config(Path(__file__) / "no-config", {
            "MODEL_MODE": "compatible", "MODEL_BASE_URL": base,
            "MODEL_WIRE_API": wire, "MODEL_NAME": model, "MODEL_API_KEY": key,
            "MODEL_REASONING_EFFORT": effort,
            "MODEL_VERBOSITY": "medium" if wire == "responses" else "",
            "MODEL_JSON_MODE": json_mode, "MODEL_TIMEOUT_SECONDS": "180",
        })
    finally:
        del key


def main():
    if sys.version_info[:2] < (3, 10):
        raise SystemExit("请安装 Python 3.10 或以上。")
    from c_knowledge.index_setup import build_bundled_index, missing_index_hint, offer_first_run
    from d_backend.coach_api import CompatibleCoach, CoachKnowledge, read_config
    from d_backend.knowledge import KnowledgeDemoProvider, configure_c_root
    from d_backend.studio import Studio
    from d_backend.studio_server import ROOT, StudioServer

    p = argparse.ArgumentParser(description="经纬·问鼎 v13 团队仓库本机练习")
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--demo", action="store_true", help="默认免费规则模式，不读取 API 配置")
    modes.add_argument("--interactive", action="store_true", help="终端选择规则演示或自有 API")
    modes.add_argument("--configured", action="store_true", help="明确启用本人环境变量或 .env 配置")
    modes.add_argument("--build-index", action="store_true", help="从随仓教材转录建立本机索引后退出；不启动网页或调用 API")
    p.add_argument("--port", type=int, default=8776)
    p.add_argument("--profile", type=Path,
                   default=Path(__file__).resolve().parent / ".local-studio/v13")
    p.add_argument("--db", type=Path, help="兼容旧入口的自定义数据库；此模式不切换网页模型设置")
    p.add_argument("--knowledge-root", type=Path,
                   help="已授权的被动数据目录；不加载其中的 Python 代码")
    p.add_argument("--asr-model", type=Path, help="自备本机 whisper 模型（也可使用 DE_ASR_MODEL）")
    p.add_argument("--no-open", action="store_true")
    p.add_argument("--demo-fail-once", choices=["initial", "revision"], help="只用于独立临时测试库")
    p.add_argument("--wait-seconds", type=float, default=8)
    args = p.parse_args()

    os.umask(0o077)
    if not 0 <= args.port <= 65535:
        p.error("端口需要在 0–65535 之间。")
    if args.wait_seconds <= 0:
        p.error("等待时间必须大于 0。")
    if args.knowledge_root:
        root = args.knowledge_root.expanduser().resolve()
        if not root.is_dir():
            p.error("授权知识库目录不存在；不配置外部资料也可进入规则演示。")
        os.environ["JINGWEI_KB_DIR"] = str(root)
        os.environ["DE_C_KNOWLEDGE_ROOT"] = str(root)
    knowledge_root = configure_c_root()
    if args.build_index:
        raise SystemExit(build_bundled_index(knowledge_root))
    if not (ROOT / "index.html").is_file():
        p.error("请先运行 npm --prefix e_frontend ci 和 npm --prefix e_frontend run build。")

    home = args.profile.expanduser().resolve()
    home.mkdir(parents=True, exist_ok=True)
    cfg = None
    if args.configured:
        cfg = read_config()
        if cfg.get("MODEL_MODE") != "compatible":
            p.error("未配置真实模型，请填写自己的 .env 或使用 --demo。")
    elif args.interactive:
        cfg = interactive_config(read_config)
        offer_first_run(knowledge_root, ask)
    # With neither explicit option, never read environment API credentials.
    if cfg:
        if args.demo_fail_once:
            p.error("在线模式不支持演示故障注入。")
        provider = CompatibleCoach(cfg)
        public_config = {"base_url": cfg["MODEL_BASE_URL"]}
        del cfg
        mode = "compatible"
    else:
        provider = KnowledgeDemoProvider(args.demo_fail_once)
        public_config = {}
        mode = "demo"

    db = (args.db.expanduser().resolve() if args.db
          else home / ("practice.sqlite3" if mode == "compatible" else "demo.sqlite3"))
    db.parent.mkdir(parents=True, exist_ok=True)
    m = args.asr_model or os.getenv("DE_ASR_MODEL", "")
    model = Path(m).expanduser().resolve() if m else None
    service = Studio(db, provider=provider, retrieve=CoachKnowledge(), timeout=args.wait_seconds,
                     asr_model=model)
    stop = threading.Event()
    srv = None
    try:
        # If a legacy arbitrary db path was requested, keep it fixed; profile mode
        # supports a secure same-origin switch between separate demo/online DBs.
        with StudioServer(args.port, service, web_config=not bool(args.db), data_dir=home) as srv:
            srv.public_config = public_config

            def purge():
                while not stop.wait(60):
                    srv.purge_current()

            threading.Thread(target=purge, daemon=True).start()
            url = f"http://127.0.0.1:{srv.server_port}/"
            label = "免费规则模式" if mode == "demo" else "自有 API 在线模式"
            print(f"经纬·问鼎 v13 · {len(service.questions)}题 · {label} · {url}", flush=True)
            if not srv.kb_counts["passages"]:
                print(missing_index_hint(knowledge_root), flush=True)
            if model and not service.asr_available:
                print(f"{service.asr_message} 请使用文字模式。", flush=True)
            if args.db:
                print("使用指定数据库，网页模型切换已禁用；使用 --profile 可启用隔离切换。", flush=True)
            if not args.no_open:
                webbrowser.open(url)
            try:
                srv.serve_forever()
            finally:
                stop.set()
                srv.close_current()
    finally:
        if srv is None:
            service.close()
            if hasattr(provider, "key"):
                provider.key = ""


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        pass
    except getpass.GetPassWarning:
        raise SystemExit("终端不支持隐藏输入，已停止。") from None
    except OSError:
        raise SystemExit("启动失败：请检查端口占用、目录权限和文件完整性。") from None
    except ValueError:
        raise SystemExit("启动失败：请检查 API 配置、题库和文件路径。") from None
