# ashare_margin_lockup_billboard_failureprove

**限售解禁、两融、龙虎榜的 7 个规则（定增解禁、首发大额解禁、融资占比、融资盘平仓、机构净买入、游资净买入、新纳入两融）：A股第十五轮，全部失败。** 属于 [A股量化失败合集 ashare-failure-archive](https://github.com/runningshark/ashare-failure-archive)。

| # | 编号 | 规则 | 结论 | 关键数字 | 档案 |
|---|---|---|---|---|---|
| 114 | O01 | 定增解禁后接：定增股解禁占总股本 ≥ 5%，解禁后第 5 个交易日收盘买，持有 20 天 | 确认失败（为负） | 每笔超出随手进场 −0.17%（t = −0.88）；训练段 / 验证段 t −0.94 / −0.24 | [详情](reports/O01_private_placement_unlock.md) |
| 115 | O02 | 首发原股东大额解禁后接：解禁占总股本 ≥ 20%，解禁后第 5 个交易日收盘买，持有 20 天 | 确认失败（为负） | 每笔超出随手进场 −0.36%（t = −1.43）；训练段 / 验证段 t −1.98 / −0.22 | [详情](reports/O02_ipo_holder_unlock.md) |
| 116 | O03 | 融资占比最低：每周买两融标的里融资余额 ÷ 流通市值最低的 10% | 确认失败（为负） | 扣成本后超出等权全市场 −4.85%/年（t = −1.06）；训练段 / 验证段 t −0.77 / −0.76 | [详情](reports/O03_low_margin_ratio.md) |
| 117 | O04 | 融资盘刚被平掉：每周买过去 4 周融资余额降得最多（÷ 流通市值）的 10% | 确认失败（显著为负） | 扣成本后超出等权全市场 −8.19%/年（t = −2.85）；训练段 / 验证段 t −2.31 / −1.70 | [详情](reports/O04_margin_deleveraged.md) |
| 118 | O05 | 龙虎榜机构净买入：机构专用席位当天合计净买入，次日开盘买，持有 5 天 | 确认失败（显著为负） | 每笔超出随手进场 −1.37%（t = −12.74）；训练段 / 验证段 t −8.18 / −9.91 | [详情](reports/O05_billboard_institution_buy.md) |
| 119 | O06 | 龙虎榜大额净买入（游资跟风）：龙虎榜席位净买入占当天成交 ≥ 10%，次日开盘买，持有 5 天 | 确认失败（显著为负） | 每笔超出随手进场 −2.12%（t = −20.53）；训练段 / 验证段 t −16.64 / −13.82 | [详情](reports/O06_billboard_big_net_buy.md) |
| 120 | O07 | 新纳入两融标的：股票第一次出现在每周两融数据里，那周最后一个交易日收盘出信号，次日开盘买，持有 20 天 | 确认失败（为负） | 每笔超出随手进场 −1.97%（t = −1.45）；训练段 / 验证段 t −2.36 / 0.02 | [详情](reports/O07_new_margin_eligible.md) |

- 总览：[FAILURE_REPORT.md](FAILURE_REPORT.md)；档案：[reports/](reports/)；登记和代码在 `r15/`（引擎沿用前几轮）
- 日线约 570 MB，不随仓库转发；解禁、龙虎榜、两融从东方财富数据中心下载（akshare 用的同一个接口）。`py verify.py` 第一次运行时自动下载

```bash
git clone https://github.com/runningshark/ashare_margin_lockup_billboard_failureprove
cd ashare_margin_lockup_billboard_failureprove
pip install numpy pandas
py verify.py
```

不构成任何投资建议。
