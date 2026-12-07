# paper-ancestry

把一篇论文的参考文献画成「思想分支」：每条分支占多少（stakes）、
分支背后的人是谁（blame）、哪些作者横跨多条分支（merges）。
命令行版，纯 Python 标准库，零依赖。

灵感来源：Product Hunt 2026-12-05 榜单第 19 名
[Lineage](https://www.producthunt.com/products/lineage-4)
（网页版把论文引用画成 `git log --graph`）。上游仓库未附许可证，
因此本仓库是 clean-room 功能复刻：代码全部原创，不复制其源码与
品牌资产；参考文献数据来自 OpenAlex（CC0）。

## 用法

```bash
python3 -m paper_ancestry 1706.03762            # arXiv id
python3 -m paper_ancestry 10.1038/nature14539   # DOI
python3 -m paper_ancestry W2626778328           # OpenAlex work id
python3 -m paper_ancestry 1706.03762 --json     # 机器可读输出
python3 -m paper_ancestry --fixture examples/attention.json   # 离线示例
```

输出示例（离线 fixture，节选）：

```
Attention Is All You Need (2017)
  5 references · 4 branches · concentration HHI 0.28

* Machine Translation  stake 40.0% (2 refs · 2015–2015)
|  ├─ [2015] Neural Machine Translation by Jointly Learning to Align and Translate — Dzmitry Bahdanau et al. (score 4.00)
...
blame (people behind the references):
  ...
```

## 计分规则（透明、无模型猜测）

- 参考文献分数 `score = 1 + min(5, log10(1 + 被引数))`：
  无人引用的文献计 1 分，十万引用的里程碑计 6 分；
- 分支 = OpenAlex 主题（primary topic）聚类；
- stake = 分支分数占总分比例；另给出分支集中度 HHI；
- blame = 每篇参考文献的分数在其作者间均分后排名；
- merges = 出现在多条分支中的作者，即思想分支真正相交之处。

## 数据与限流

在线模式调用 OpenAlex API（CC0 数据）。匿名调用有共享限流，
遇到 HTTP 429 时工具会明确报错；可设置免费的
`OPENALEX_API_KEY` 环境变量提高限额，或用 `--fixture` 离线运行。

## 测试

```bash
python3 -m unittest discover -s tests -v
```

## 许可证

MIT（本仓库原创代码）。数据 © OpenAlex，CC0。
