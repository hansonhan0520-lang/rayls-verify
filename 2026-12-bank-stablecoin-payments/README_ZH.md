[English](README.md)

# Which blockchains are best for stablecoin payments between banks?（银行之间用稳定币付款，哪些区块链最合适？）

如果银行想用一种由银行发行、别家机构也已经能持有的稳定币，比如 EURCV 或 EURqi，以太坊最合适；如果想要公开付款、一进区块就算最终确认、手续费又用美元稳定币支付，可以看 Arc、Tempo 和 Rayls 公链。如果金额必须保密，就该看 Canton 或 Rayls 私有网络，并且先问清楚网络怎么设置，因为谁能读到付款取决于设置：在我的本地测试里，Canton 上能读到金额的局外银行只有稳定币的发行方；Rayls 私有网络上没有一家局外银行能读到，只有网络运营方可以。

*本文为 Rayls 社区计划 The Rail 而写，成员的作品可以获得积分。测试方法、代码和原始日志都在这个文件夹里。*

![三个本地网络，四家银行之间 12 笔付款：局外银行在共享 EVM 账本上读到 24 次中的 24 次，在 Canton 上读到 6 次（都来自发行银行），在 Rayls 私有网络上读到 0 次](images/cover-zh.png)

很多对比只写到“公开”或“私有”就停了，我想要一个能数出来的结果。2026 年 12 月 28 日，我让四家测试银行在三个本地网络上互相付款 12 次，然后逐家去问：*别家*银行之间的付款，你能读到哪些？每笔付款都有两家局外银行，所以一共有 24 次查看机会：

- 共享的 EVM 账本：24 次里读到 24 次。
- Canton：24 次里读到 6 次，都来自发行稳定币的那家银行。
- Rayls 私有网络：24 次里读到 0 次。网络运营方按设计可以读到全部 12 笔。

## 哪种网络适合哪种需求

| 网络 | 适合什么情况 | 银行现在怎么用 | 谁能读到付款 | 最新区块是否已经最终确认（我的读数） | 手续费用什么付 |
|---|---|---|---|---|---|
| **以太坊** | 想要银行发行、接受面广的稳定币 | 法国兴业银行旗下 SG-FORGE 的 [EURCV](https://www.sgforge.com/product/coinvertible/)；37 家银行共有的 [EURqi](https://qivalis.eu/press/news/qivalis-begins-phased-rollout-of-its-euro-denominated-e-money-token)，12 月 8 日起先向选定伙伴发行 | 任何人 | 0 / 202；落后 15.8 分钟（中位数） | ETH |
| **Solana** | 用 USDC 和 Visa 结算 | [Cross River Bank 和 Lead Bank](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-launches-stablecoin-settlement-in-the-united-states.html) 从 2025 年 12 月起这样和 Visa 结算 | 任何人 | 1 / 202；落后 0.2 秒（中位数） | SOL |
| **Arc** | 付款和手续费都想用 USDC | [4 月起加入 Visa 的结算试点](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html)；主网 [9 月 16 日上线](https://www.circle.com/pressroom/circle-launches-arc-mainnet-an-economic-operating-system-for-the-internet) | 任何人；隐私选项[还在开发者网络](https://docs.arc.io/arc/concepts/opt-in-privacy) | 196 / 202；其余最多落后 2 个区块 | [USDC](https://docs.arc.io/arc/concepts/stablecoin-native-model) |
| **Tempo** | 想自己选用哪种稳定币付手续费 | [在同一个 Visa 试点里](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html) | 任何人；私有的 [Zones](https://tempo.com/docs/zones) 是测试版 | 202 / 202 | [一种美元稳定币](https://tempo.com/docs/concepts/fees) |
| **Canton** | 金额必须保密，团队能用 Daml | [Lloyds](https://www.lloydsbankinggroup.com/media/press-releases/2026/lloyds-banking-group/lloyds-and-visa-test-round-the-clock-cross-border-settlement-using-stablecoins.html) 用自己的 Canton 节点和 Visa 做过真实结算测试 | 付款双方和发行方（我的测试；网络运营方没有测试） | 没有测量 | 没有比较 |
| **Rayls 私有网络** | 金额必须保密，团队用 Solidity | Rayls 文档写道，Enygma Sovereign [已在生产环境运行](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)；我测的是演示网络 | 付款双方和网络运营方（我的测试） | 没有测量 | 没有比较 |
| **Rayls 公链** | 想要公开的 EVM 链，手续费用美元计 | 跨链的巴西雷亚尔稳定币 [BRL1.p](https://docs.rayls.com/docs/get-brl1p?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) 已在上面流通；这是公开使用，不是银行之间的付款 | 任何人；屏蔽付款（Enygma Public）是测试网试点 | 202 / 202 | [USDr](https://docs.rayls.com/docs/public-chain-tokenomics?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) |

*截至 2026 年 12 月 28 日。“任何人”指普通转账；公链上的隐私选项我没有测试。把 Solana、Arc、Tempo 和 Canton 列进来，是因为有银行或 Visa 在用，我没有在它们的公开网络上付过款。和 Visa 结算、或者在同一集团内部转账，都接近银行之间的付款，但不是一回事。比如 U.S. Bank 在 [Stellar 上的 USBDC 试点](https://www.usbank.com/about-us-bank/news-and-stories/article-library/us-bank-launches-usbdc-stablecoin.html)，资金是在它自己的实体之间移动。*

## 四家银行之间的一个付款日

D 行发行测试美元，先给每家银行一笔期初余额。然后每家银行向其他每家各付一次：12 笔付款，总额 29,391,335.60。每个金额都不一样，所以找到一个金额就能认出是哪一笔（[`plan.json`](plan.json)）。付完以后，我坐到每家银行的位置上，把它手里的东西全部搜一遍：它自己的节点、自己的数据库，以及所有成员共享的数据。

看表之前，先分清三种角色。*其他银行*指没有参与某笔付款的 A、B、C 行。*发行方*是 D 行，稳定币由它创建。*网络运营方*运行所有成员共用的那部分网络。

| 本地测试网络，2026 年 12 月 28 日 | 共享的 Besu 账本 | Canton 3.6.3 | Rayls 私有网络 |
|---|---|---|---|
| 设置 | 一条链，四个验证节点，ERC-20 稳定币 | 每家银行一个节点，我自己写的小型 Daml 合约 | 用 Rayls CLI 启动的四个成员，Enygma 代币 |
| A、B、C 行读到别家之间的付款 | 18 / 18 | 0 / 18 | 0 / 18 |
| 发行方 D 行读到别家之间的付款 | 6 / 6 | 6 / 6 | 0 / 6 |
| 别家银行的期末余额 | 各调用一次 `balanceOf` 就能读到 | 只有 D 行能读到 | 没找到 |
| 网络运营方能读到的付款 | 没有这个角色 | 没有测试 | 12 / 12，含付款方、收款方和金额 |
| 对照：银行能找到自己的付款 | 24 / 24 | 24 / 24 | 24 / 24 |
| 运行次数，每次结果相同 | 3 | 3 | 3 |

*运行的是：各项目的开源或演示软件，在 GitHub Actions 的 x64 和 ARM64 机器上。没有运行的是：任何银行的生产系统。Rayls 这一列测的是私有网络，它通过共用的 Hub 连接多家机构，不是单独的 Rayls Sovereign。*

![两家银行之间的付款还有谁能读到：三种设置下的其他银行、发行银行和网络运营方](images/matrix-zh.png)

### 在我的共享 Besu 账本上，能加入就能读

这条 Besu 链只允许四家银行加入。这能挡住外人，但成员之间没有任何变化，因为每家银行的节点都保存着整本账。付款日结束后，C 行可以列出 A 和 B 之间的每一笔付款，也能读到两家各剩多少：9,350,420.60 和 11,759,744.60。这等于竞争对手的流动性头寸，每出一个区块就更新一次。

### 在 Canton 上，发行方能看到别人看不到的

Canton 文档写明了规则：["Transaction content is only visible to authorized parties (signatories, observers, controllers)."](https://docs.canton.network/overview/learn/privacy-model)（交易内容只对获授权的各方可见，也就是签署方、观察方和控制方。）A、B、C 行的节点收到了自己的付款，其余的什么也没收到。D 行的节点收到了全部，因为在我的合约里，每一笔持仓都由发行方签署。按上面的规则，换一组签署方，能看到付款的人也会跟着变，所以这一行是我这份合约的结果，不代表 Canton 上的每一种稳定币。如果发行方是一家独立的电子货币机构，这可能正合适。如果发行方本身就是互相竞争的银行之一，其他银行应该在签约前就知道这一点。

### 在 Rayls 私有网络上，运营方能看到银行看不到的

这里每家银行有自己的 EVM 链，付款以 Enygma 转账的形式经过共用的 Hub。我把 Hub 上的每一笔交易和日志都读了一遍（第一次运行有 552 笔交易、10,013 条日志）。12 个付款金额一个都没有出现。D 行发行的 40,000,000.00 是明文，文档也这样写：["Mints and burns are public."](https://docs.rayls.com/docs/how-enygma-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（铸造和销毁是公开的。）发行之后，代币怎么流动，发行方就看不到了，这是它和我的 Canton 设置最大的不同。

仍有一些信息是可见的。每一笔隐私转账，我都能看出是哪家银行发出的、什么时候发出的。收款方并不显眼，因为每笔转账都给四个成员各带了一条加密消息。[Rayls 的隐私说明页](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)给出的建议也是如此：规划时要当作网络内部知道你付款的时间和次数，但不知道内容和收款方。

合规人员会问：那还有谁能检查？运营方可以。它的服务列出了全部 12 笔付款的付款方、收款方和金额。对它使用的那把密钥，文档写道：["It can read but can't spend."](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（它能读，但不能花。）

## 真实的银行稳定币，同样公开

我的 Besu 链只是实验环境，所以我又看了以太坊主网上的 EURCV，也就是法国兴业银行旗下 SG-FORGE 发行的欧元稳定币。2026 年 12 月 21 日到 27 日这一周，公开记录里有 3,849 笔持有人之间的转账，合计 1.293 亿 EURCV。我把动过 EURCV 的 377 个地址逐个加总，算出收进多少、付出多少，再和代币自己的余额记录在一周首尾两个时点做比对。377 个全部吻合（[脚本](eurcv_positions.py)、[数据](data/eurcv-positions-2026-12-21_2026-12-28.json)）。

地址不等于名字，我也没有去对应任何名字。但只要你给一家银行付过一次款，它就知道你的地址；只要你继续用这个地址，它就能把你的头寸跟踪到分。对一种打算广泛流通的稳定币来说，这种公开也有好处：任何人都能核对供应量。

## 收款银行什么时候可以把钱当作最终到账？

2026 年 12 月 28 日，分 2 段、每段 25 分钟（03:58、04:25 UTC 开始），我每 15 秒向六条公链询问一次最新区块和最终确认的区块。Base 是以太坊的二层网络，也[在 Visa 的试点里](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html)。

| 链 | 最新区块已经最终确认 | 最终区块落后多少 |
|---|---|---|
| Rayls 公链 | 202 / 202 | 0 个区块 |
| Tempo | 202 / 202 | 0 个区块 |
| Arc | 196 / 202 | 最多 2 个区块、1 秒 |
| Solana | 1 / 202 | 0.2 秒（中位数），最多 0.4 秒 |
| 以太坊 | 0 / 202 | 15.8 分钟（中位数），12.6 到 19.0 分钟 |
| Base | 0 / 202 | 17.4 分钟（中位数），14.0 到 20.7 分钟 |

这里量的是“最新”和“最终”之间的差距，也就是银行的付款系统在平常日子里通过公共 RPC 会看到的情况。（在 Solana 上比较的是 processed 和 finalized 两个 slot。）它不能说明网络分裂或变慢时共识会怎样。以太坊的数字和 ethereum.org 的说法相符：["It takes about 15 minutes for an Ethereum block to finalize."](https://ethereum.org/en/roadmap/single-slot-finality/)（以太坊的一个区块大约要 15 分钟才能最终确认。）按 [Arc 的文档](https://docs.arc.io/arc/concepts/deterministic-finality)，未确认和最终确认之间没有别的状态。所以我把它少数几次落后理解为公共节点还没跟上，这是我的推断。另外，账本上的最终确认不等于法律上的最终结算，以哪个事件为准，要由两家银行的合同写明。

## Rayls 适合放在哪里

[Rayls](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) 用不同的产品覆盖了答案的两半，最好分开来看。

- **Rayls Sovereign** 是一家机构自己的 EVM 链。XP 在 2026 年 3 月[在 Rayls Sovereign 上推出了美元稳定币 USDXP](https://www.rayls.com/blog/xp-launches-usdxp-stablecoin-on-rayls-infrastructure?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)。它面向 XP 自己的客户，所以能说明这套账本有人在用，不能说明银行之间的付款。
- **Rayls 私有网络**通过一个 Hub 把多家机构的链连起来。机构之间的付款使用 Enygma Sovereign，也就是我上面测试的部分。
- **Rayls 公链**适合要公开流通的稳定币。它的手续费代币是美元稳定币 USDr，银行不必为了付手续费去持有价格波动的币。那里的屏蔽付款选项 Enygma Public 是测试网试点，Rayls 这样概括它：["Enygma Public shields payments from the public, not from the auditor."](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（Enygma Public 对公众屏蔽付款，但不对审计方屏蔽。）

有一点应该写进任何一次供应商评估。2026 年 12 月 6 日，以太坊基金会的两位研究人员写道：["BN254 should now be treated as insecure, including against classical, non-quantum attackers."](https://blog.ethereum.org/2026/12/06/bn254-security-warning)（现在应当把 BN254 视为不安全，包括面对传统的非量子攻击者时。）许多零知识系统都用这条曲线。Rayls [第二天公开回应](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)：Enygma 的证明目前运行在这条曲线上，正在迁出，2027 年初会有更新。我的测试说明的是谁能读到金额，不衡量证明有多强。

## 选链之前先定下来的问题

**这是谁发行的币，收款方能不能按面值换回钱？** 比如 [Qivalis](https://qivalis.eu/trust-center/redemption-policy) 说明，EURqi 持有人依法可以随时按面值赎回。没有这样的权利，选哪条链意义不大。

**谁可以读到付款？** 把其他银行、发行方、运营方和监管方都列出来，逐个写上“能”或“不能”。然后像上面那样，在真钱进来之前，从每个位置都测一遍。

**要准备多少现金？** 我的 12 笔付款如果一笔接一笔地付，四家银行合计要准备 11,361,226.35 的现金。如果当天结束时只付轧差后的净额，只要 5,344,334.70。金额是编的，道理是通用的：更快的链缩短等待，不会减少第一个数字。能减少它的是轧差，而轧差首先需要银行之间的协议，其次才是区块链。

## 局限

- 都是单台 CI 机器上的小型测试网络。四个 Canton 节点运行在同一个进程里，用的是私有同步器。Rayls 用的是 CLI 的演示网络，所有成员的钱包共用一把公开的开发密钥，所以区分各家银行靠的是各自的链、中继器密钥和数据库。
- “读不到”的意思是：金额不在这家银行的节点、数据库或共享数据里，既没有明文，也不在它自己的中继器解密过的内容里。我没有尝试破解密码，也没有研究一个有耐心的观察者能从时间规律里推断出什么。
- 我的 Daml 合约和 ERC-20 都是最小化的，没有经过审计。换一种 Canton 代币设计，发行方看到的可能更多，也可能更少。
- 我没有比较手续费和吞吐量。最终确认的读数只覆盖一天；12 月 15 日的[一次更早的读数](../2026-12-canton-vs-ethereum/README_ZH.md)对以太坊和 Rayls 公链得到了同样的结论。

## 自己运行

![根据本文件夹的运行日志渲染（真实输出，有删减，不是屏幕录像）](images/run.gif)

复刻这个仓库，在 Actions 页面启动三个工作流：[`bank-stablecoin-payments.yml`](../.github/workflows/bank-stablecoin-payments.yml)（Besu 和 Canton，约 5 分钟）、[`bank-stablecoin-payments-rayls.yml`](../.github/workflows/bank-stablecoin-payments-rayls.yml)（Rayls 私有网络，约 30 分钟）和 [`bank-stablecoin-payments-public.yml`](../.github/workflows/bank-stablecoin-payments-public.yml)（公链上的只读检查）。`python3 recheck.py` 会用保存的原始文件重新数一遍本文的每个数字。

| 运行 | 机器 | 内容 | 数据和日志 |
| --- | --- | --- | --- |
| [52220624895](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52220624895) | x64 | Besu 26.12.1, Canton 3.6.3 | [数据](data/run-2026-12-28T040013Z-x86_64.json), [日志](runs/2026-12-28T040013Z-x86_64.log) |
| [52221212459](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52221212459) | ARM64 | Besu 26.12.1, Canton 3.6.3 | [数据](data/run-2026-12-28T040513Z-aarch64.json), [日志](runs/2026-12-28T040513Z-aarch64.log) |
| [52221215820](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52221215820) | x64 | Besu 26.11.3, Canton 3.6.3 | [数据](data/run-2026-12-28T040526Z-x86_64.json), [日志](runs/2026-12-28T040526Z-x86_64.log) |
| [52219764119](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52219764119) | ARM64 | Rayls 私有网络，含运营方视角 | [读取结果](runs/20261228T041738Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261228T041738Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz) |
| [52224587706](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52224587706) | ARM64 | Rayls 私有网络，含运营方视角 | [读取结果](runs/20261228T045431Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261228T045431Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz) |
| [52224591085](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52224591085) | x64 | Rayls 私有网络，含运营方视角 | [读取结果](runs/20261228T045533Z-X64-rayls-private-network/look.log), [Hub](runs/20261228T045533Z-X64-rayls-private-network/hub-transactions.jsonl.gz) |
| [52223838582](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52223838582) | x64 | EURCV，以太坊主网 | [数据](data/eurcv-positions-2026-12-21_2026-12-28.json) |
| [52220626830](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52220626830) | x64 | 最终确认读数，六条公链 | [数据](data/finality-2026-12-28T035800Z-x86_64.json), [日志](runs/finality-2026-12-28T035800Z-x86_64.log) |
| [52223986109](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52223986109) | x64 | 最终确认读数，六条公链 | [数据](data/finality-2026-12-28T042517Z-x86_64.json), [日志](runs/finality-2026-12-28T042517Z-x86_64.log) |

Rayls 容器镜像的摘要保存在每次读取结果旁边。密钥每次运行重新生成，或者是公开的开发密钥，这里没有任何东西会写入公链。Rayls 脚本会等到每两个成员之间都商定好密钥；我有的启动没有走完这一步，重新启动就好了。

## 来源

阅读日期：2026 年 12 月 28 日。

- 银行和发行方页面：[SG-FORGE，CoinVertible](https://www.sgforge.com/product/coinvertible/)；[Qivalis，EURqi 分阶段发行](https://qivalis.eu/press/news/qivalis-begins-phased-rollout-of-its-euro-denominated-e-money-token)（2026 年 12 月 8 日）；[Lloyds 和 Visa 的测试](https://www.lloydsbankinggroup.com/media/press-releases/2026/lloyds-banking-group/lloyds-and-visa-test-round-the-clock-cross-border-settlement-using-stablecoins.html)（2026 年 9 月 30 日）；[U.S. Bank，USBDC](https://www.usbank.com/about-us-bank/news-and-stories/article-library/us-bank-launches-usbdc-stablecoin.html)（2026 年 9 月 9 日）
- Visa：[美国的 USDC 结算](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-launches-stablecoin-settlement-in-the-united-states.html)（2025 年 12 月）；[新增五条区块链](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html)（2026 年 4 月 29 日）
- Rayls 文档：[私有网络中的隐私](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Enygma 的工作原理](https://docs.rayls.com/docs/how-enygma-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[谁能看到什么](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Enygma Sovereign](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[公链代币经济](https://docs.rayls.com/docs/public-chain-tokenomics?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- Canton 文档：[隐私模型](https://docs.canton.network/overview/learn/privacy-model)。Arc 文档：[最终确认](https://docs.arc.io/arc/concepts/deterministic-finality)、[Privacy Sector](https://docs.arc.io/arc/concepts/opt-in-privacy)。Tempo 文档：[最终确认](https://tempo.com/docs/concepts/blockspace/finality)、[手续费](https://tempo.com/docs/concepts/fees)、[Zones](https://tempo.com/docs/zones)。Circle：[Arc 主网](https://www.circle.com/pressroom/circle-launches-arc-mainnet-an-economic-operating-system-for-the-internet)
- 以太坊：[单时隙最终确认](https://ethereum.org/en/roadmap/single-slot-finality/)；以太坊基金会博客，[关于 BN254 曲线的安全警告](https://blog.ethereum.org/2026/12/06/bn254-security-warning)（2026 年 12 月 6 日）
- 我之前的测试：[不暴露余额的结算](../2026-12-settle-without-balances/README_ZH.md)、[Canton 对比以太坊](../2026-12-canton-vs-ethereum/README_ZH.md)、[审计方访问](../2026-12-auditor-access/README_ZH.md)

*不构成投资建议。作者 hansonhan，Rayls The Rail 社区贡献者。*
