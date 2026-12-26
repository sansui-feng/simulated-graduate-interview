# 财经视频白名单增量交接

## 基线与边界
基线 bba8357：最新主干PR14与v13已整合。本分支只移植严格白名单最终代码和测试，不包含先前非白名单教学视频试验、原始影音或泛搜索。原 feat/integration 的PR #16未改，旧C工作区与测试版也未修改。仅本地候选，未推送；如PR16未合并，增量PR以 feat/integration 为base，PR16合并后再以main为base，避免重复展示整套v13。

## 实际覆盖
真实最新基线全300题扫描：49明确匹配、251完全隐藏；23个不同BV视频、24个可回查观看链接。45条候选来自原名单中的5位B站账号，22条未绑定不展示；抖音候选未稳定核验原作者身份，不纳入。实际匹配题数按作者：小Lin说 37题、巫师财经 2题、IC实验室 9题、硬核的半佛仙人 1题。
匹配题号：Q009、Q011、Q012、Q013、Q016、Q024、Q026、Q027、Q031、Q033、Q034、Q037、Q038、Q040、Q045、Q046、Q049、Q050、Q051、Q058、Q059、Q062、Q069、Q081、Q083、Q086、Q087、Q088、Q090、Q106、Q108、Q115、Q122、Q123、Q124、Q139、Q154、Q155、Q159、Q173、Q175、Q189、Q193、Q198、Q226、Q237、Q241、Q283、Q287。

仅核真实作者UID、官方作品元数据、原站链接和明确题目关联，不声称逐段审阅或视频全部可播。Q011/Q040/Q058/Q139保留原C位置11:05。点击前不创建外部iframe；不复制储存或代理视频音频。视频独立于C来源和参考答案。

## 回归
C 19/19、D 68/68、E Node 14/14（共101项），在线及离线重建成功。D全300实扫严格49/251，拒绝错误作者/视频、弱匹配、文章与旧课程。原主干PR14/v13的B结构、C章节/片段、300题1200阶段、模型mock、旧记录、重试、周目标等测试照常通过。
- 真实本地Edge白名单流程：题面先出现，延迟查询不阻塞草稿；切题取消旧请求；Q001无卡/无目录、故障同样隐藏；Q011/Q058真实目录及11:05；仅点击后创建官方iframe，autoplay=0，关闭移除；复盘原文来源照常，0 JS错误。拦截外部媒体请求，只验证官方参数，未播放真实媒体。
- 双轨真实Edge全9项通过，0 JS错误：两方向同题同答、设置刷新、失败重试、可回查来源、独立方向练习与provider标签。
- 实际start.py/Windows launcher smoke通过：默认规则不读取付费环境变量，配置显式可选、分库、自定义数据库、无资料/ASR如实提示、300题目录及Windows --help。

## 复跑与启动
在根目录 npm --prefix e_frontend ci 与 npm --prefix e_frontend run build。指定本机授权C根，运行：
    python -B -X utf8 -m unittest discover -s c_knowledge/tests
    python -B -X utf8 -m unittest discover -s d_backend/tests
    node --test e_frontend/tests/learning-extension.test.mjs e_frontend/tests/interview-tracks.test.mjs e_frontend/tests/weekly-progress.test.mjs e_frontend/tests/coach-provenance.test.mjs e_frontend/tests/review-feedback.test.mjs
    python -B -X utf8 e_frontend/tests/browser_learning.py --knowledge-root <本机授权C数据根>
    python -B -X utf8 e_frontend/tests/browser_tracks.py
    python -B -X utf8 -m d_backend.tests.launcher_smoke

启动（默认规则免费）：python -B -X utf8 start.py --port 8778 --profile .local-studio/finance-test --knowledge-root <本机授权C数据根>。若端口被旧服务占用另选空闲端口。不提交私有资料、索引、日志、截图、数据库、密钥、影音、dist/node_modules。离线practice.js/css仅沿用仓库原跟踪产物，按合并后源码重建。
