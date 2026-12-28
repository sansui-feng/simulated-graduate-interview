"""First-run guidance; build only the index shipped as source in this checkout."""
import subprocess
import sys
from pathlib import Path

from .kb_paths import SOURCE_ROOT


COLLECTION = "01-教材知识库"
INDEX_FILE = ".textbook-index.sqlite3"
BUILD_COMMAND = "python -X utf8 -B start.py --build-index"


def bundled(root):
    return Path(root).resolve() == SOURCE_ROOT


def missing_index_hint(root):
    if bundled(root):
        return f"教材全文索引未就绪。可继续文字练习；要启用教材引用，请在项目目录运行 {BUILD_COMMAND}，完成后重启陪练。"
    return "当前使用外部只读资料目录，教材索引未就绪。可继续练习；请选用已建索引的授权资料库并重启陪练。"


def build_bundled_index(root):
    """Use the maintained atomic builder, not a script supplied by a data root."""
    if not bundled(root):
        print("已停止：外部资料目录只读，不执行其中的代码，也不写入索引。", file=sys.stderr)
        return 2
    script = SOURCE_ROOT / COLLECTION / "scripts" / "build_textbook_index.py"
    print("正在本机从随仓教材转录建立检索索引，不联网，不调用模型。初次建立可能需要几分钟。", flush=True)
    result = subprocess.run([sys.executable, "-E", "-s", "-X", "utf8", "-B", str(script)],
                            cwd=SOURCE_ROOT.parent, check=False)
    if result.returncode == 0:
        print("教材索引已就绪。", flush=True)
    return result.returncode


def offer_first_run(root, ask):
    """Never prompt headless runs, overwrite an existing cache or touch external roots."""
    if not bundled(root) or (SOURCE_ROOT / COLLECTION / INDEX_FILE).exists():
        return
    print("首次使用：尚未建立随仓教材索引。跳过也可练习，但部分题后引用会缺失。", flush=True)
    if ask("现在在本机建索引？y 建立 / n 跳过", "n").lower() not in {"y", "yes", "是"}:
        return
    if build_bundled_index(root):
        print("未能建立索引；仍可继续练习。请检查上方提示后重试。", flush=True)
