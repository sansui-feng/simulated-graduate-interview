# 视频采集与研读素材

## B 站和抖音

采集需要 Python、yt-dlp、requests、ffmpeg 和 ffprobe。抖音的公开播放备用路径还需要 playwright 以及浏览器。`$skillDir` 是当前技能目录的绝对路径。在实际交付项目目录运行命令。

~~~powershell
python "$skillDir/scripts/import_bilibili.py" "BV1S3411g7Gh" --output-dir "video_imports"
python "$skillDir/scripts/import_bilibili.py" "https://www.bilibili.com/video/BV1bK411W797/?p=2" --output-dir "video_imports"
python "$skillDir/scripts/import_douyin.py" "https://www.douyin.com/video/7677435837969157428" --output-dir "video_imports"
~~~

- B 站用 yt-dlp 获取最佳可用音频并转成 MP3。原视频按分 P 保留标题和编号，网页可提供时保存 BV、AV、CID、简介、标签、封面、发布时刻、时长、格式和字幕语言。传入带 `?p=N` 的作品页或使用 `--part N` 可指定分 P。带 `--cookies-file` 或 `--cookies-from-browser` 时只使用已获准的凭据。
- 抖音接受作品页、分享短链或含短链的分享文案。普通抖音链接先走 yt-dlp，必要时使用隔离匿名浏览器读取公开播放器。抖音精选作品链接使用公开移动网页版，读取作者信息和作品时长，再打开对应播放器。支持 HTTP 分段下载的较大媒体会逐段核对字节区间，再合并和校验时长。拿到画面时一并保留供抽帧的 MP4。遇到作品需登录或仍无法播放时记录实际状态，可用用户提供的原视频或字幕继续。
- 用 ffprobe 实测 MP3 秒数。与同一分 P 或作品的标称时长比较，误差为 `abs(实测 - 标称) / 标称`。超过 5% 时优先换一个可取得的音轨重试，仍超限或缺少标称时长时标记待核，在引用前核验。

## 转写和片尾复核

- 中文用 Whisper Turbo，语言设为 `zh`。英文用 `small.en` 转写原语音，再逐段翻译成中文，原文和译文共用同一时间轴。检查模型和运行环境，保存实际用到的版本、语言与后端。
- 交付带起止秒数的转写 JSON 和 SRT。最后一个有效人声时间与 ffprobe 实测时长要对比。尾部差值大于预计时，单独复转片尾或查原片尾。保存实测音频时长、最后人声位置、尾差及复核结果。自动转写中的专有名词、数字和引用需要抽查。
- Turbo 权重遇到内存或磁盘不足时，可在获准的可写目录用 Whisper.cpp 和量化的 `large-v3-turbo-q5_0`，或按小段转写后换算回原时间轴。示例曾用 D 盘暂存并转写完成。依据当前环境选择位置，保留已下载的音频。

~~~powershell
whisper "part-1.mp3" --model turbo --language zh --task transcribe --output_format all --output_dir "transcript"
ffmpeg -nostdin -i "part-1.mp3" -ac 1 -ar 16000 -c:a pcm_s16le "part-1.wav"
& $whisperCpp -m $turboWeights -f "part-1.wav" -l zh -ng -oj -osrt -of "part-1"
~~~

前一条是 OpenAI Whisper 的命令。后两条是同一模型的 Whisper.cpp 量化备用路径，使用已准备好的可执行文件和权重。标准化转写记录可用 `start_seconds`、`end_seconds`、`text` 三个字段，保留原始字幕文件。

## 分章、图解和帧证据

1. 用视频实际话题或角色操作切换分章。用白话写清问题、相关误区、过程、结论，并为要点、简短引用和视觉锚点保存源视频时间戳。正文结构随每章内容变化。
2. 每章绘一张基于实际内容的 SVG。步骤用路径，概念用关系或分层，时间变化用时间线，对比用矩阵，风险误区用检查表或决策树，数据用带尺度的小图，因果用链路。用标签、箭头和分组明确关系，并验证每张图可读。
3. 界面或操作演示每章在相应时间范围内选一张清楚、信息量足的真实帧。长视频可按段并行取候选帧。用 `ffmpeg -i video.mp4 -ss 00:04:32.500 -frames:v 1 -q:v 1 章节名_0272.500s.jpg` 精确导出，保持原比例。
4. 展示顺序为正文、标注「图解」的 SVG、标注「视频时间戳」的真实帧。B 站链接带分 P 与秒数，例如 `?p=2&t=272`。抖音链接如不能直跳，使用项目播放器与已保存视频定位，只有原链接时在旁边标明秒数。图解和截图用相对路径交付。

保存 `metadata.json`、MP3、转写与章节文件，以及适用的图解和真实帧。章节数据包含分 P、开始和结束秒数、回跳链接、要点、引用、视觉锚点和素材相对路径。交付时写明实际使用的抓取方式、时长误差、尾差、章节数、帧数和异常。工作台直接使用这些文件，默认交付 Markdown 和素材，独立页面按任务要求提供。
