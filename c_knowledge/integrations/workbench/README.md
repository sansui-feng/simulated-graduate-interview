# 独立工作台的新闻证据与题后答疑接入

[news-and-supplements.patch](news-and-supplements.patch) 包含新闻面试页、接口、两道消费贷贴息演示题和联调测试的改动。补丁以含有 `workbench/` 的独立项目为目标，已核对可应用到该项目的 `c11a304`。

在独立工作台所属仓库的根目录运行下面两条命令，把 <补丁路径> 换成实际路径。

```sh
git apply --check "<补丁路径>/news-and-supplements.patch"
git apply "<补丁路径>/news-and-supplements.patch"
```

在工作台本地配置中，将 `INTERVIEW_KNOWLEDGE_ROOT` 设为小组仓库中包含 `c_knowledge/` 的目录。重启工作台并打开 `/interview.html`。切换两道贴息题可看到两条不同的推荐，完成重答后可回看已核对的新闻段落。
