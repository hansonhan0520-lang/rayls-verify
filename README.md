# rayls-verify

[English](#english) · [中文](#中文)

---

## English

Reproducible on-chain checks behind my articles about Rayls.

Each article gets its own folder named `YYYY-MM-topic`. A folder contains the script that produced the numbers, the data file the article and its images were built from, and timestamped supporting evidence such as run logs, public responses or explorer screenshots. Articles link to a specific commit of this repository, so what you see at that link is exactly what was run.

Every script here is read-only. It only sends `eth_call` and log queries to public RPC endpoints and explorer APIs. It needs no wallet, no private key and no API key.

The December 2026 articles are also [web pages](https://hansonhan0520-lang.github.io/rayls-verify/), in English and Chinese. The files are in [`docs/`](docs/). [`tools/build_pages.py`](tools/build_pages.py) makes them from each folder's README and changes no wording in the articles.

### Index

| Date | Question | Folder | Article |
|---|---|---|---|
| 2026-12-28 | Which blockchains are best for stablecoin payments between banks? Four banks, 12 payments, run on a shared Besu ledger, Canton and a Rayls Private Network; each bank is then asked which payments between the others it can read: 24, 6 and 0 of 24. Plus one week of EURCV on mainnet and finality readings on six public chains | [`2026-12-bank-stablecoin-payments`](2026-12-bank-stablecoin-payments/) | to be published |
| 2026-12-22 | How can two banks settle tokenized assets on-chain without revealing their balances to each other? One bond-for-cash trade on four local test setups (shared Besu chain, Canton, a Rayls Private Network, Rayls' Enygma DvP code), read from the other bank's side: splitting off the exact amount first kept both remaining balances unread on all but the shared chain | [`2026-12-settle-without-balances`](2026-12-settle-without-balances/) | [Binance Square](https://www.binance.com/zh-CN/square/post/401829851803260) · [X](https://x.com/Hanson0520/status/2135570029324415067) |
| 2026-12-15 | Canton vs Ethereum for banks: which is better? One bond-for-cash DvP trade run on both with five institutions: on Canton another bank's node got nothing and each issuer saw only its own leg; on Ethereum any node read both legs and the failed attempt. Mainnet checks: all 650 EURCV transfers of 14 Dec readable; Ethereum finality 12.6 to 19.0 min over 25 minutes, Rayls 0 blocks | [`2026-12-canton-vs-ethereum`](2026-12-canton-vs-ethereum/) | [Binance Square](https://www.binance.com/zh-CN/square/post/399885180137329) · [X](https://x.com/hanson0520/status/2133578755327348789) |
| 2026-12-08 | How can a company let auditors see its on-chain payments but hide them from competitors? Besu logins and nodes vs Canton viewers, tested: a competitor on a shared chain reads everything; a read-only login shows the auditor the whole ledger; a Canton viewer role shows it one payment | [`2026-12-auditor-access`](2026-12-auditor-access/) | [Binance Square](https://www.binance.com/zh-CN/square/post/398017174848777) · [X](https://x.com/Hanson0520/status/2131667212801077613) |
| 2026-12-03 | What is a private EVM blockchain, and who offers one? A repeatable Besu test: on one shared private chain every member's node reads the whole payment; with a ledger per bank, bank B reads nothing | [`2026-12-private-evm`](2026-12-private-evm/) | [Binance Square](https://www.binance.com/zh-CN/square/post/394796709084775) · [X](https://x.com/Hanson0520/status/2128367860657631391) |
| 2026-11-26 | How can I make private stablecoin payments that regulators can still audit? Enygma Public on the Rayls testnet: what the public sees of a shielded USDr payment, and a check that all 319 registered accounts escrowed a view key to the auditor | [`2026-11-private-payments`](2026-11-private-payments/) | [Binance Square](https://www.binance.com/zh-CN/square/post/392455600646586) |
| 2026-11-20 | Where does a deposit in the TokenOne pilot vault go, when does it become shares, and what sets the price? One real deposit followed through the Lagoon vault and the TokenOne fund behind it, with predictions checked after settlement | [`2026-11-vault-walkthrough`](2026-11-vault-walkthrough/) | [Binance Square](https://www.binance.com/zh-CN/square/post/390577304412497) · [X](https://x.com/hanson0520/status/2124048911828660235) |
| 2026-11-14 | When a project says tokens are locked, how do you check, and can the lock open early? Parfin's 1.07 billion RLS: lock contract, the token it holds, the bridge behind it; simulated claims and role powers, checks every 6 hours | [`2026-11-rls-vesting`](2026-11-rls-vesting/) | [Binance Square](https://www.binance.com/zh-CN/square/post/388046191329779) · [X thread](https://x.com/hanson0520/status/2121457730221437332) |
| 2026-11-06 | Is one snapshot enough to trust a bridged stablecoin's "1:1"? Every transfer paired by LayerZero GUID, a merged timeline, recovered DVN signers, checks every 6 hours (BRL1.p follow-up) | [`2026-11-brl1p-monitor`](2026-11-brl1p-monitor/) | [Binance Square](https://www.binance.com/zh-CN/square/post/385259846549504) · [X thread](https://x.com/Hanson0520/status/2118602982061478082) |
| 2026-10-17 | How can an ordinary user verify a bridged stablecoin's "1:1 backing"? (BRL1.p on Rayls) | [`2026-10-brl1p-backing`](2026-10-brl1p-backing/) | [Binance Square](https://www.binance.com/zh-CN/square/post/378201716555838) · [X thread](https://x.com/hanson0520/status/2111378823787016491) |
| 2026-10-08 | How much compute does one zero-knowledge private transfer need? (Rayls Enygma prover) | separate repo: [`enygma-bench`](https://github.com/hansonhan0520-lang/enygma-bench) | Binance Square |

### Ground rules

- Numbers in an article come from one recorded run, with UTC-timestamped logs and normalised data saved in that article's folder. Live values move after that.
- What was read on-chain and what is my inference are labelled separately in each folder's README.
- Nothing here is investment advice.

---

## 中文

这里存放我写 Rayls 相关文章时用到的链上核查工具和证据，任何人都可以复现。

每篇文章一个文件夹，按 `年-月-主题` 命名。文件夹里有三类东西：产出文章数字的脚本；文章和配图共用的数据文件；带时间戳的支撑证据，例如运行日志、公开响应或区块浏览器截图。文章引用的是本仓库某一次提交（commit）的固定链接，所以你打开链接看到的，就是我当时实际运行的那一版。

这里所有脚本都是只读的，只向公共 RPC 节点和浏览器接口发送 `eth_call` 和日志查询，不需要钱包、私钥或 API 密钥。

2026 年 12 月的文章另有[网页版](https://hansonhan0520-lang.github.io/rayls-verify/zh/)，中英文都有，文件在 [`docs/`](docs/)。网页由 [`tools/build_pages.py`](tools/build_pages.py) 从各文件夹的 README 生成，文章正文一字不改。

### 目录

| 日期 | 问题 | 文件夹 | 文章 |
|---|---|---|---|
| 2026-12-28 | 银行之间用稳定币付款，哪些区块链最合适？四家银行、12 笔付款，在共享 Besu 账本、Canton 和 Rayls 私有网络上各跑一遍，再问每家银行能读到多少别家之间的付款：24 次里分别是 24、6 和 0 次；另有一周 EURCV 主网记录和六条公链的最终确认读数 | [`2026-12-bank-stablecoin-payments`](2026-12-bank-stablecoin-payments/) | 待发布 |
| 2026-12-22 | 两家银行怎么在链上结算代币化资产，又不让对方看到自己的余额？同一笔债券换现金的交易放进四个本地测试环境（共享 Besu 链、Canton、Rayls 私有网络、Rayls 的 Enygma DvP 代码），再站到对方银行的位置去读：先拆出准确金额，除共享链外，双方都读不到对方的剩余余额 | [`2026-12-settle-without-balances`](2026-12-settle-without-balances/) | [币安广场](https://www.binance.com/zh-CN/square/post/401829851803260) · [X](https://x.com/Hanson0520/status/2135570029324415067) |
| 2026-12-15 | 银行选 Canton 还是以太坊？同一笔债券换现金的 DvP 交易、五家机构，两边各跑一遍：Canton 上另一家银行的节点什么都没收到，发行方只看到自己那一腿；以太坊上任何节点都能读到两腿和失败的尝试。主网核查：12 月 14 日 650 笔 EURCV 转账全部可读；连续 25 分钟读取，以太坊终局 12.6 到 19.0 分钟，Rayls 落后 0 个区块 | [`2026-12-canton-vs-ethereum`](2026-12-canton-vs-ethereum/) | [币安广场](https://www.binance.com/zh-CN/square/post/399885180137329) · [X](https://x.com/hanson0520/status/2133578755327348789) |
| 2026-12-08 | 公司怎样让审计方看到链上付款，同时不让竞争对手看到？实测 Besu 登录和节点、Canton 查看方：共享链上竞争对手什么都读到；只读登录让审计方看到整本账；Canton 查看方只看到一笔 | [`2026-12-auditor-access`](2026-12-auditor-access/)（[中文版](2026-12-auditor-access/README_ZH.md)） | [币安广场](https://www.binance.com/zh-CN/square/post/398017174848777) · [X](https://x.com/Hanson0520/status/2131667212801077613) |
| 2026-12-03 | 什么是私有 EVM 区块链，谁在提供？可重复的 Besu 实验：一条共享私有链上每个成员的节点都能读到整笔付款；每家银行一条账本时，B 银行什么都读不到 | [`2026-12-private-evm`](2026-12-private-evm/)（[中文版](2026-12-private-evm/README_ZH.md)） | [币安广场](https://www.binance.com/zh-CN/square/post/394796709084775) · [X](https://x.com/Hanson0520/status/2128367860657631391) |
| 2026-11-26 | 隐私稳定币支付，怎样做到监管仍能审计？Rayls 测试网上的 Enygma Public：公众能看到一笔隐私 USDr 付款的什么，以及 319 个注册账户是否都把查看密钥托管给审计方 | [`2026-11-private-payments`](2026-11-private-payments/) | [币安广场](https://www.binance.com/zh-CN/square/post/392455600646586) |
| 2026-11-20 | 存进 TokenOne 试点金库的钱去了哪、什么时候变成份额、价格由什么决定？跟着一笔真实存款走过 Lagoon 金库和背后的 TokenOne 基金，结算后核对预测 | [`2026-11-vault-walkthrough`](2026-11-vault-walkthrough/) | [币安广场](https://www.binance.com/zh-CN/square/post/390577304412497) · [X](https://x.com/hanson0520/status/2124048911828660235) |
| 2026-11-14 | 项目方说币锁住了，怎么自己查？能被提前打开吗？Parfin 的 10.7 亿枚 RLS：锁仓合约、被锁的代币、背后的跨链桥，模拟领取与权限，每 6 小时自动复查 | [`2026-11-rls-vesting`](2026-11-rls-vesting/) | [币安广场](https://www.binance.com/zh-CN/square/post/388046191329779) · [X 线程](https://x.com/hanson0520/status/2121457730221437332) |
| 2026-11-06 | 跨链稳定币的"1:1"，查一次够吗？用 LayerZero 消息编号逐笔对账、两链合并时间线、还原验证方签名人，每 6 小时自动复查（BRL1.p 后续） | [`2026-11-brl1p-monitor`](2026-11-brl1p-monitor/) | [币安广场](https://www.binance.com/zh-CN/square/post/385259846549504) · [X 线程](https://x.com/hanson0520/status/2118602982061478082) |
| 2026-10-17 | 跨链桥稳定币说"1:1 背书"，普通人怎么自己验证？（以 Rayls 上的 BRL1.p 为例） | [`2026-10-brl1p-backing`](2026-10-brl1p-backing/) | [币安广场](https://www.binance.com/zh-CN/square/post/378201716555838) · [X 线程](https://x.com/hanson0520/status/2111378823787016491) |
| 2026-10-08 | 一笔零知识隐私转账需要多少算力？（Rayls Enygma 证明器） | 独立仓库：[`enygma-bench`](https://github.com/hansonhan0520-lang/enygma-bench) | 币安广场 |

### 约定

- 文章里的数字都来自一次有记录的运行，对应文件夹保存标注 UTC 时间的日志和规范化数据。链上数值之后会变化。
- 每个文件夹的 README 会分开写明：哪些是链上直接读出的，哪些是我的推断。
- 本仓库内容不构成投资建议。
