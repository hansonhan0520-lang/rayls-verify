[English](README.md)

# Canton vs Ethereum for banks: which is better?（银行选 Canton 还是以太坊？）

如果是银行之间需要保密的交易，Canton 更合适：2026 年 12 月 15 日，我把同一笔"债券换现金"的交易在两边各跑了一遍，Canton 网络上的另一家银行什么都没收到，两家发行方也只看到各自那一腿；而在以太坊上，任何节点都能读到两腿，连买方第一次失败的尝试也能读到。如果银行想让自己的代币进入公开市场，以太坊更合适，也有银行两边都用：法国兴业银行旗下的 SG-FORGE 在 2023 年 4 月把欧元稳定币 EURCV 发在以太坊上，2026 年 5 月又宣布把它带到 Canton，用于机构之间的回购和抵押品。

![一笔券款对付交易在 Canton 和以太坊上：谁能看到，何时最终确定](images/cover-zh.png)

两边都做到了"两腿同时完成，或都不发生"。银行能直接感受到的另一个差别是终局性（finality）：我实时读取时，以太坊主网"已最终确定"的区块比最新区块落后 13.4 到 15.6 分钟；Canton 的文档写的是 ["Finality is deterministic after confirmation"](https://docs.canton.network/appdev/modules/m2-network-architecture)（确认后即确定性最终）。

## 哪种需求选哪个

| 银行的需求 | 更合适 | 原因 |
|---|---|---|
| 和其他机构交易，但不让网络上其他人看到 | Canton | 我的测试里，另一家银行的节点收到 0 笔交易。Canton 文档：["Canton default: Everything private. Visibility requires explicit declaration."](https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs)（默认全部私密，可见需要明确声明） |
| 发行任何钱包、交易所或 DeFi 应用都能持有的代币 | 以太坊 | EURCV 在 2023 年走的就是这条路（[Cointelegraph，2023 年 4 月 20 日](https://cointelegraph.com/news/societe-generale-launches-euro-pegged-stablecoin-on-ethereum)） |
| 确认后即最终结算，不用等 15 分钟 | Canton，或具有确定性终局的 EVM 链 | 以太坊需要 ["about 15 minutes"](https://ethereum.org/en/roadmap/single-slot-finality/)（ethereum.org），我实测 13.4 到 15.6 分钟 |
| 复用 Solidity 合约、EVM 工具和 EVM 开发者 | 以太坊，或许可制 EVM 网络 | Canton 的合约用 Daml 写，是另一种语言 |
| 两腿同时完成，或都不发生 | 都可以 | 我的测试里两边都通过 |

大型市场基础设施已经在混用两种模式。DTCC 于 2026 年 10 月 28 日上线代币化服务，新闻稿写道：["The service is currently integrated with the Canton Network and DTCC's private Besu network, with additional blockchain networks to be added in 2027."](https://www.tradeweb.com/newsroom/media-center/in-the-news/dtcc-tokenization-service-goes-live-marking-major-milestone-in-the-adoption-of-digital-assets/)（目前接入 Canton Network 和 DTCC 的私有 Besu 网络，2027 年再增加其他链。）Besu 是以太坊客户端，所以在这个案例里，EVM 那一侧是以私有网络运行的，不是公共以太坊。

## 我测了什么

我在两个平台上各跑了一笔券款对付（DvP）交易：100.00 份债券换 98,500.00 现金。五家机构参与：卖方、买方、发行债券的登记机构、发行现金代币的现金银行，还有一家在网络上但不参与这笔交易的银行。买方先试着只付 98,000.00，这一步必须失败，然后再付 98,500.00。

Canton 用的是开源版 3.6.3，每家机构在同一个 synchronizer 上运行自己的参与者节点（participant node），交易用 Canton 自带的 `Iou` 和 `Swap` 合约模板。以太坊用 geth 开发链，每种资产一个小型 ERC-20 代币，再加一个在同一笔交易里同时转移两种代币的 DvP 合约（[Vyper 源码](contracts/)）。之后我逐个问 Canton 节点、以及以太坊上任意一个 RPC 读取方：你看到了什么。

我在 GitHub Actions 上跑了三次：x64 和 ARM64 两种机器，geth 1.16.3 和 1.17.1 两个版本。三次结果的表格完全一样。

| 检查项（2026 年 12 月 15 日，3 次运行） | Canton 3.6.3 | 以太坊（geth 开发链） |
|---|---|---|
| 网络上的另一家银行看到这笔交易 | 否。它的节点收到 0 笔交易，持有 0 份合约 | 是。任何节点都能读到两笔代币转账和报价条款 |
| 现金银行看到债券那一腿 | 否。它看到的只有美元那笔转账 | 是 |
| 登记机构看到付款那一腿 | 否。它看到的只有债券那笔转账 | 是 |
| 其他人看到失败的尝试 | 否。它在买方自己的节点上就被拒绝（`DAML_FAILURE`），连卖方节点都没收到 | 是。一笔来自买方的失败交易，连调用的函数都看得到 |
| 两腿同时完成，或都不发生 | 是 | 是 |

![一笔券款对付交易，谁能看到：Canton vs 以太坊](images/matrix-zh.png)

在 Canton 上，卖方和买方的节点收到完整的交易：接受互换、两笔转账、买方名下的新债券、卖方名下的新现金。登记机构的节点收到的是同一个交易 ID，但只有债券转账；现金银行的节点只有现金转账。第五家银行的节点什么都没收到。失败尝试之后，两边的持仓都没有变化。

有一步是 Canton 需要、以太坊不需要的：交易之前，卖方必须先把债券分享给买方（`Iou` 上的 `Share` 操作）。我第一次没做这一步，买方节点看不到这份债券，交易报错 `CONTRACT_NOT_FOUND`。这就是 Canton 文档里"明确声明"在实际中的样子。以太坊上，一切默认可读。

![运行日志的渲染图（真实输出，不是屏幕截图）](images/run.gif)

### 终局性：实时读取

在同样的运行里，我在 UTC 15:32 到 15:34 之间，从公共 RPC 节点每次运行读取 8 次最新区块和已最终确定区块。以太坊主网上，已最终确定的区块落后最新区块 67 到 78 个区块，也就是 804 到 936 秒（13.4 到 15.6 分钟）。这和 ethereum.org 的说法一致：["It takes about 15 minutes for an Ethereum block to finalize."](https://ethereum.org/en/roadmap/single-slot-finality/) 我 10 月做过一次更长时间的测量，当时是 12.6 到 19.2 分钟（[测试工具](https://github.com/hansonhan0520-lang/enygma-bench)）。我没有在公共的 Global Synchronizer 上测 Canton 的终局时间，上面引用的是文档原话。

## Rayls 在哪里

[Rayls](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) 走的是 EVM 这条路，目标相同。Rayls Sovereign 是 ["a sovereign EVM-compatible chain operated by a single institution"](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（由单一机构运营的主权 EVM 兼容链），所以银行自己的业务留在自己的账本上，有点像 Canton 参与者节点只保存自己那几方的合约。机构之间的私密转账用 Enygma Sovereign，文档的描述是 ["as it runs in production today"](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（目前已在生产环境运行）。它"is not available on the Rayls Public Chain"（不在 Rayls 公链上提供），它的网络运营方和监管方"can read every Enygma transfer and can freeze a token for a participant"（能读取每一笔 Enygma 转账，并能冻结某个参与者的代币）。[隐私页面](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)说明了其他成员能知道什么："Assume the other members can see when you send and how often, but not what or to whom."（其他成员能看到你何时发送、多频繁，但看不到发了什么、发给谁。）

公开这一侧，Rayls 公链是一条 EVM 链。我读取的全部 24 次里（每次运行 8 次，共 3 次运行），它的已最终确定区块都等于最新区块。Enygma Public 是测试网试点，在公链上提供隐藏双方和金额的支付，Rayls 自己的总结是 ["Enygma Public shields payments from the public, not from the auditor"](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（对公众隐藏，不对审计方隐藏）。

所以和 Canton 相比，Rayls 保留了 Solidity 和 EVM 工具，而且在我的读取里，它公链上的最新区块已经是最终确定的；Canton 的长处是开箱即用地让每个发行方只看到同一笔原子交易里自己那一腿。我没有在 Rayls 上跑 DvP，所以这次测试不能说明 Rayls 上的登记机构能看到付款腿的多少内容，这一点请查 docs.rayls.com。

## 选 Canton 要付出什么

Canton 的隐私也有它自己的信任点。文档写道 ["Your hosting validator sees all your party's data"](https://docs.canton.network/appdev/modules/m2-privacy-differences)（托管你的验证者能看到你这一方的全部数据），并把这个选择比作挑选银行或托管机构。按隐私模型页面的说法，负责给交易排序的 synchronizer 按设计只看到 ["only encrypted messages"](https://docs.canton.network/overview/learn/privacy-model)（加密消息）。合约要用 Daml 写，也没有能读取整个账本的全局 RPC，这正是隐私的来源，但也意味着一套新的工具链。以太坊的代价正好相反：状态是公开的，主网上一笔待处理交易在被打包之前就 ["enters the mempool (visible to everyone)"](https://docs.canton.network/overview/understand/the-problem)（进入所有人可见的内存池）。

## 局限

- 这些是 CI 机器上的测试网络，不是银行的实际部署。五个 Canton 节点在同一个进程里运行，用的是私有 synchronizer（一个 sequencer、一个 mediator），不是 Global Synchronizer。每个节点有自己的存储，但我没有测试跨物理主机的隔离，也没有检查 synchronizer 存了什么。
- 以太坊那边是开发链，不是主网。谁能读到交易与此无关；终局性有关，所以终局性我是从主网读的。
- 一笔交易、一对模板、同一天三次运行。我的 DvP 合约只是最小化的测试合约，未经审计。银行用的代币标准（例如带白名单的代币）可以限制谁能持有，但它们产生的转账在以太坊上仍然公开。
- EVM 一侧的隐私方案，比如私有 Besu 网络或隐私层，会改变以太坊那一列的结果。我之前测过其中两种：[私有 EVM：共享链 vs 每家银行一本账](../2026-12-private-evm/README_ZH.md) 和 [审计方访问](../2026-12-auditor-access/README_ZH.md)。

## 自己跑一遍

文件夹里有全部内容：[`canton/`](canton/)（拓扑和交易脚本）、[`contracts/`](contracts/)（Vyper 代币和 DvP 合约，含编译结果）、[`eth_dvp.py`](eth_dvp.py)、[`experiment.py`](experiment.py)、[`run.sh`](run.sh)，以及工作流 [`canton-vs-ethereum.yml`](../.github/workflows/canton-vs-ethereum.yml)。需要 Java 21、装了 `web3` 和 `vyper` 的 Python 3.12、Canton 开源版和 geth。

```
CANTON_HOME=/path/to/canton-open-source-3.6.3 GETH=/path/to/geth ./run.sh
```

每次运行会写出 `data/run-<时间>-<机器>.json` 和 `runs/<时间>-<机器>.log`，以及 Canton 和 geth 的原始日志。本文用到的三次运行：

| 运行 | 机器 | geth | 数据 |
|---|---|---|---|
| [49576605949](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/49576605949) | x64 | 1.16.3 | [run-2026-12-15T153146Z-x86_64.json](data/run-2026-12-15T153146Z-x86_64.json) |
| [49576589481](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/49576589481) | ARM64 | 1.17.1 | [run-2026-12-15T153152Z-aarch64.json](data/run-2026-12-15T153152Z-aarch64.json) |
| [49576643116](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/49576643116) | x64 | 1.17.1 | [run-2026-12-15T153215Z-x86_64.json](data/run-2026-12-15T153215Z-x86_64.json) |

配图由 [`images/make_images.py`](images/make_images.py) 从这些文件生成，三次运行结果不一致时脚本会直接停止。运行不需要任何密钥或测试链以外的账户，唯一的外部读取是为终局性调用的公共 RPC。

## 来源

均于 2026 年 12 月 15 日读取。

- Canton 文档：[Canton for blockchain developers](https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs)、[network architecture](https://docs.canton.network/appdev/modules/m2-network-architecture)、[privacy differences](https://docs.canton.network/appdev/modules/m2-privacy-differences)、[privacy model](https://docs.canton.network/overview/learn/privacy-model)、[the problem](https://docs.canton.network/overview/understand/the-problem)
- Canton 3.6.3 开源版：[github.com/digital-asset/canton](https://github.com/digital-asset/canton/releases/tag/v3.6.3)
- ethereum.org，[Single slot finality](https://ethereum.org/en/roadmap/single-slot-finality/)
- DTCC 新闻稿，2026 年 10 月 28 日，[Tradeweb 转载](https://www.tradeweb.com/newsroom/media-center/in-the-news/dtcc-tokenization-service-goes-live-marking-major-milestone-in-the-adoption-of-digital-assets/)
- SG-FORGE，[CoinVertible 上 Canton](https://www.sgforge.com/sg-tokenized-finance-and-bring-coinvertible-to-canton/)（2026 年 5 月 13 日）；Cointelegraph，[EURCV 发行于以太坊](https://cointelegraph.com/news/societe-generale-launches-euro-pegged-stablecoin-on-ethereum)（2023 年 4 月 20 日）
- Rayls 文档：[Rayls Sovereign](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Enygma Sovereign](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Privacy in a Private Network](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Enygma Public: who sees what](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- 我之前的测试：[私有 EVM](../2026-12-private-evm/README_ZH.md)（2026 年 12 月 3 日）、[审计方访问](../2026-12-auditor-access/README_ZH.md)（2026 年 12 月 8 日）、[以太坊与 Rayls 终局性](https://github.com/hansonhan0520-lang/enygma-bench)（2026 年 10 月）

*不构成投资建议。作者 hansonhan，Rayls The Rail 社区贡献者。*
