# 安装与运行

代码要求 Python 3.10 或更新版本。Windows 新版复测用 Python 3.11。成员 D 的原包实测用 macOS 上的 Python 3.14。依赖范围见 [requirements.txt](../requirements.txt)。视频采集需要同一套 FFmpeg 安装提供 `ffmpeg`、`ffprobe`。公开浏览器采集需要 Edge、Chrome 或 Playwright Chromium。

## macOS

从本 Skill 目录执行。FFmpeg 已在 PATH 时可以略过 Homebrew 安装。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
brew install ffmpeg
ffmpeg -version
ffprobe -version
python -B scripts/import_news.py --help
```

已安装 Chrome 时，新闻命令的 `--browser chrome` 放在 `add` 或 `refresh` 前，抖音的 `--browser chrome` 放在视频参数后。要用 Playwright Chromium，则在同一个虚拟环境运行 `python -m playwright install chromium`，再指定 `--browser chromium`。Playwright 升级后需按当前版本安装它配套的 Chromium。

```sh
python -B scripts/import_news.py --db mac-smoke.sqlite3 --browser chrome refresh --source mof --source eastmoney --limit 1
python -B scripts/import_douyin.py 'https://www.douyin.com/video/7677435837969157428' --browser chrome --output-dir mac-video-smoke --json
```

## Windows

在本 Skill 目录的 PowerShell 中执行。FFmpeg 安装完成后，确认两个命令都能从 PATH 找到。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
ffprobe -version
.\.venv\Scripts\python.exe -X utf8 -B scripts/import_news.py --help
```

`--browser auto` 在 Windows 依次尝试 Edge、Chrome、Chromium，在 macOS 和 Linux 依次尝试 Chrome、Chromium、Edge。指定浏览器时按选择运行，启动失败会给出可识别状态。浏览器仅在需要渲染公开网页时启动。

## 联调状态

新闻 `add` 和 `refresh` 每行输出一项 JSON。失败另写入 `failures`，兼容已有档案，可运行 `import_news.py --db <档案> failures` 读取。B 站及抖音加 `--json` 后每次输出一项 JSON，带 `status`、`stage`，失败时包含 `url`、`reason_code` 与 `reason`。上层保留退出码和 JSON，便于诊断。成功视频 JSON 提供 `metadata_path`。

| 结果 | 联调处理 |
| --- | --- |
| `created`、`updated`、`unchanged` | 使用这次返回的来源、版本或媒体路径。 |
| `already_exists` | 结果目录已有元数据和媒体，复用现有文件。 |
| `needs_review` | B 站保存结果供检查，问题可能是缺标称时长或音频时长差异超过 5%。 |
| `failed` | 用 `stage` 和 `reason_code` 决定重试、补依赖或提供材料。常见有 `dependency_missing`、`browser_not_installed`、`network_error`、`access_verification`、`body_timeout`、`body_unavailable` 和 `media_incomplete`。 |

后端接入和事件导出见 [工作台交接](handoff.md)。
