[English](README.md) · [币安广场版](https://www.binance.com/zh-CN/square/post/401829851803260) · [X 上的 Quick Take](https://x.com/Hanson0520/status/2135570029324415067)

# How can two banks settle tokenized assets on-chain without revealing their balances to each other?（两家银行怎么在链上结算代币化资产，又不让对方看到自己的余额？）

每家银行先单独拆出这笔交易要用的准确金额，再用一次原子的券款对付（DvP）把两边拆出来的部分互换，而且账本只把与自己有关的数据给每家银行。2026 年 12 月 22 日我在本地网络上做了测试：这样做之后，在 Canton、Rayls 私有网络和 Rayls 开源的 Enygma DvP 代码上，双方剩下的余额都没有被对方读到。在一条共享的 Besu 链上用普通 ERC-20 代币，双方仍然能读到对方的余额。

![同一笔交易、同一个账本：拆分与不拆分，对方银行读到什么](images/cover-zh.png)

光有私有账本并不够。在 Canton 上，用我为测试写的一个小合约，直接从 5,000,000.00 的整笔持仓里付款，B 行就看到了 A 行剩下的 4,901,500.00。A 行先拆出 98,500.00 再交易，B 行的节点就没有收到任何显示其余部分的合约。

## 为什么光有私有账本还不够

有些账本把价值存成一张一张的"凭证"，付款就像用钞票。拿一张 5,000,000.00 的大钞去付 98,500.00 的账，找零会从同一个柜台递回来，对方银行就在旁边看着。Canton 的合约是这样，Rayls 的 Enygma DvP 代码里的票据（note）也是这样：一笔持仓会整张用掉，剩下的部分变成一张新的凭证。

如果找零发生在交易里面，对方就是这笔交易的参与方，自然看得到。如果银行在交易之前先把零钱换好，摆上桌的就只有准确金额。普通 ERC-20 代币根本没有"一张一张"的概念，每个账户就是一个公开的数字，所以拆出来也藏不住。

## 每家银行读到了什么

四个环境里的交易完全一样。A 行有 5,000,000.00 现金代币，付 98,500.00，换 B 行 2,000.00 债券里的 100.00。交易完成后，问每家银行：对方还剩多少？正确答案是 A 行剩 4,901,500.00 现金，B 行剩 1,900.00 债券。我站在对方银行的位置上去找答案，只用这家银行自己的节点、密钥和本地数据库，再加上所有成员共享的账本。

| 本地测试网络，2026 年 12 月 22 日 | 用整笔持仓交易 | 先拆出准确金额 |
|---|---|---|
| **共享的 Besu 链**，四个验证节点，ERC-20 代币 | 双方调用一次 `balanceOf` 就读到对方余额 | 仍然读得到：从新开的交易账户往回走一步，就是给它转钱的账户 |
| **Canton 3.6.3**，每家机构一个节点，用我自己的测试合约 | 双方的节点都收到了对方的"找零"：4,901,500.00 和 1,900.00 | 双方的节点都没有收到 |
| **Rayls 私有网络**，四个成员，用 Rayls CLI 启动 | 现金：B 行读不到，因为 Rayls 的存入步骤本身就是拆分。债券：A 行在共享的 Hub 上读到 1,900.00，因为 B 行把整笔持仓都登记到了 Hub 上 | 双方都读不到对方的 |
| **Rayls 的 Enygma DvP 代码**，本地链，两种资产都屏蔽 | 做不到：证明电路拒绝用 5,000,000.00 的票据去付 98,500.00 | 双方都读不到对方的。但如果银行是用公开存入来充值屏蔽余额，那笔存入一直可读 |

*跑过的：各项目的开源或演示软件，在 GitHub Actions 的 x64 和 ARM64 机器上运行，每次答案都一样：第 1、2、4 行各三次，第 3 行 八 次。第 3 行里有 三次还以网络运营方的身份读了这笔交易，按设计它能看到更多（见下文）。没有跑的：任何生产环境。*

![各个环境里，对方银行能读到哪些剩余余额](images/matrix-zh.png)

### 共享的 Besu 链：拆分没有用

四家机构各运行一个验证节点，节点白名单上只有这四家。白名单是用来挡外人的，在成员之间不起作用：每家银行自己的节点都保存完整状态，读对方余额只要一次调用。先把准确金额转到新账户，在这条链上没有用：`Transfer` 事件写着钱从哪个账户来，而那个账户的余额对每个成员都是公开的。

### Canton：拆不拆分，决定对方银行收到什么

我写了一个很小的 [Daml 合约](daml/daml/Settle.daml)，带一个 `Split` 选项，两种做法各跑一遍。在交易里面拆分时，B 行的节点收到 A 行的两笔现金数字：98,500.00 和 4,901,500.00。提前拆好时，B 行的节点没有收到任何显示 A 行其他现金的合约，A 行的节点也只看到 100.00 债券。两种做法的最终余额一模一样，变的只是谁知道了什么。同一网络上没有参与交易的另一家银行，收到 0 笔交易。

这符合 Canton 的规则：["Contract data is visible only to signatories and observers."](https://docs.canton.network/appdev/modules/m2-privacy-differences)（合约数据只有签署方和观察方看得到。）参与交易的银行就是其中一方。两家发行方也是：在我的合约里，现金发行方仍然看到 A 行剩余的现金，登记机构仍然看到 B 行剩余的债券。Canton 的代币标准有专门用来"先留出来"的合约：["An `Allocation` contract represents a reservation of assets to a specific leg of a settlement, backed by locked holdings."](https://docs.canton.network/overview/reference/cip-0056)（Allocation 合约表示为结算的某一腿预留资产，由锁定的持仓支持。）我用的是自己写的最小合约，不是这个标准。

### Rayls 私有网络：现金一侧自带拆分

[Rayls](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) 给每家机构一条自己的 EVM 链，再用一个共享的 Hub 连起来。关于两家机构之间的交易，文档说：["Rayls does this with Enygma DvP, which settles both legs in a single transaction on the Hub."](https://docs.rayls.com/docs/delivery-vs-payment-on-rayls-private-networks?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（Rayls 用 Enygma DvP，在 Hub 上一笔交易里结算两腿。）我用 [Rayls CLI](https://docs.rayls.com/docs/running-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) 启动了一个四成员网络，用项目自己的合约和命令完成了这笔交易。

现金这一侧，拆分是内置的。互换之前，A 行调用 `depositToDvp`，只存入 98,500.00，金额由零知识证明隐藏。之后我读了 Hub 上的每一笔交易和日志（运行 51058100704 里是 506 笔和 8,462 条）。现金发行方铸造的 50,000,000.00 明文写在上面，[文档也说会这样](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)。A 行收到的 5,000,000.00、剩下的 4,901,500.00 和 98,500.00 的价款，都不在上面。B 行自己的链和数据库里有它收到的 98,500.00，没有 A 行的其他金额；第四个成员那里，这笔交易的金额一个都没有。

Hub 上确实有 A 行余额的记录，不过是一个"承诺"（commitment），像一个封好的信封。用 A 行自己数据库里的秘密值，它打开后正是 4,901,500.00。我把正确的数字给 B 行，配上 B 行自己的秘密值，打不开。所以 B 行就算猜对了，也没法用这种方式确认。

债券这一侧，要靠银行自己拆分。这个债券是 ERC-1155 代币，文档写着：["Issuers report changes in supply in clear, for Enygma tokens and other registered tokens alike."](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（发行方以明文报告供应量变化，Enygma 代币和其他已登记代币都一样。）B 行把 2,000.00 全部放进已登记的代币时，A 行读到了剩下的 1,900.00。B 行把持仓留在只存在于自己链上的代币里，只把 100.00 放进已登记的代币时，Hub 上只显示 100.00，看不到其余部分。这些读取都来自 CLI 的演示网络，不是银行的生产部署。

### B 行读不到的，Rayls 网络运营方能读到

合规人员会问相反的问题：谁还能核查这笔交易？在 Rayls 私有网络上，这个角色是运营方，Rayls 文档这样说它的查看密钥：["It can read but can't spend."](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（能读，不能花。）我在同一个演示网络上启动了运营方自己的服务，让它读同一个 Hub。

| 这笔交易留下的信息 | B 行 | 网络运营方 |
|---|---|---|
| A 行从现金发行方收到 5,000,000.00 | 没找到 | 发送方、接收方和金额 |
| A 行付 98,500.00，B 行交 100.00 债券 | 自己的交易 | 两腿都有，用同一个互换编号连在一起 |
| A 行还剩 4,901,500.00 | 没找到 | 列为 A 行的余额 |
| B 行留在自己链上的 1,900.00 债券 | 自己的持仓 | 没找到，只有经过 Hub 的 100.00 |

*演示网络，2026 年 12 月 22 日，三次运行，读自运营方服务的数据库。最后一行是"先拆分"的那种做法。*

所以，这笔交易对其他成员隐藏，对运营方公开；而从没离开过银行自己那条链的东西，运营方也看不到。真实部署里查看密钥的具体范围，请查 docs.rayls.com。

### Rayls 的 Enygma DvP 代码：电路要求先拆分

Rayls 公开仓库里的 [Enygma DvP](https://github.com/raylsnetwork/enygma/tree/a2f3930b574609e384463b1510ef6755fcc4de03/enygma_dvp) 把债券和现金都屏蔽。电路只接受金额正好等于交易金额的票据，我直接用整张票据付款，报错 "constraint #5146 is not satisfied"。私下拆分之后，交易完成了，B 行的密钥能解开 98,500.00，其他加密票据都解不开，4,901,500.00 没有出现在任何一笔交易里。

有一点要提前安排：代码的 README 写着 ["Moving assets into or out of a vault is public"](https://github.com/raylsnetwork/enygma/blob/a2f3930b574609e384463b1510ef6755fcc4de03/enygma_dvp/README.md)（资产进出金库是公开的）。如果 A 行在交易前公开存入 5,000,000.00，B 行做个减法就知道了。所以我又跑了第二种做法，让 A 行的现金以屏蔽付款的方式到账，就没有任何公开存入指向它。

## 两家银行可以照着做的清单

1. 把持仓私下转进账本，或者远早于交易转进去。公开铸造或公开存入全额，等于把起始数字告诉别人。
2. 在对方参与之前，单独一步拆出准确金额。
3. 只把这一部分拿去报价、锁定或共享，两腿原子结算。
4. 事先约定谁可以看到更多，比如发行方或网络运营方。
5. 上线前站在对方银行的位置找一遍你的剩余余额，再确认运营方仍然看得到它需要看的。这个文件夹里的脚本在演示网络上把这两件事都做了。

## 对方银行仍然会知道什么

双方都知道价格、数量和跟谁做的交易，这是必须的。B 行还知道 A 行至少有 98,500.00。

有些第三方按设计能看到更多：我的 Canton 测试里是两家代币发行方，Rayls 私有网络上是运营方。Rayls 文档还给了一条规模建议：["If participants must not learn each other's activity, plan for at least four participants in the network."](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（如果成员之间不能知道彼此的活动，网络至少要有四个成员。）关于公链版本，Rayls 文档的说法是：["Enygma Public shields payments from the public, not from the auditor"](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（Enygma Public 对公众屏蔽，不对审计方屏蔽）。

## 哪个适合哪种银行

能接受 Daml、希望数据默认只给有关方的机构，适合 Canton。想继续用 Solidity 和 EVM 工具的银行，适合 Rayls：内部余额留在银行自己的链上，DvP 的付款一侧对其他成员隐藏。Rayls 这样介绍自己的 DvP：["It already settles trades between institutions on Rayls Private Networks."](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（它已经在 Rayls 私有网络上为机构结算交易。）用于 Rayls 公链的 Enygma Public 目前是测试网试点。

还要问每一家供应商：你们的零知识证明用的是哪条曲线。BN254 是常用的一条，2026 年 12 月 6 日，以太坊基金会的两位研究员写道：["BN254 should now be treated as insecure, including against classical, non-quantum attackers."](https://blog.ethereum.org/2026/12/06/bn254-security-warning)（BN254 现在应视为不安全，即使面对没有量子计算机的攻击者。）Rayls 第二天就公开回应：Enygma 的证明目前运行在 BN254 上，正在迁出，[2027 年初](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)会公布进展。我的测试说明的是谁能读到哪个数字，不说明证明有多强。

其他项目我只看了文档，没有跑。EVM 上的 [Paladin 原子互换教程](https://lf-decentralized-trust-labs.github.io/paladin/head/tutorials/atomic-swap)，让投资者先从 1,000 个资产代币里锁定 100 个，再互换。ERC-7984 代币的余额是加密的，[Dfns 演示了两方互换](https://docs.dfns.co/solutions/confidential-swap)，跑在 Sepolia 测试网上。Solana 文档比较了三种隐私方案，结论是：["None of the three settles through the DvP program with hidden amounts."](https://solana.com/developers/docs/defi/confidential-settlement)（三种都还不能在隐藏金额的情况下通过 DvP 程序结算。）

## 局限

- 这些都是单台 CI 机器上的测试网络。Rayls 那一套是 CLI 的演示网络，所有成员的代币钱包用同一把公开的开发密钥，所以区分各家银行靠的是各自的链、各自中继器的密钥和各自的数据库。Canton 的五个节点跑在同一个进程里。
- "读不到"的意思是：这家银行的节点里没有，用它的密钥解不出来，它的数据库里没有，共享数据里也没有明文数字。在 Rayls 私有网络上，"用它的密钥"指的是 B 行自己的中继器解密并存下来的内容，再加上那次承诺检查。我没有尝试破解任何密码学，也没有研究时间和流量规律。
- 只跑了一类债券、一类现金代币、一个交易金额。Besu 代币和 Daml 合约都是最小的测试合约，没有经过审计。
- 在 Rayls 私有网络上，只跑了 Enygma 现金代币配 ERC-1155 债券这一种组合。

## 自己跑一遍

![本文件夹运行日志的渲染图（真实输出，有删减，不是屏幕录像）](images/run.gif)

整个测试由两个工作流组成：[`settle-without-balances.yml`](../.github/workflows/settle-without-balances.yml)（Besu、Canton、Enygma DvP 代码，约 10 分钟）和 [`settle-without-balances-rayls.yml`](../.github/workflows/settle-without-balances-rayls.yml)（Rayls 私有网络，约 25 分钟）。Fork 仓库后在 Actions 页面启动，或者在装了 Docker 的 Linux 机器上运行 [`run.sh`](run.sh) 和 [`rayls/run_private_network.sh`](rayls/run_private_network.sh)。不想重跑也能核对：`python3 recheck.py` 几秒钟就能从保存的 Canton 日志和 Hub 交易里重新数一遍，不使用实验自己写的汇总；运营方那部分核对的是保存下来的数据库记录（[`recheck.py`](recheck.py)）。

| 运行 | 机器 | 内容 | 结果，或谁在看 |
|---|---|---|---|
| [51049750701](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51049750701) | x64 | Besu 26.12.1、Canton 3.6.3、Enygma DvP | [数据](data/run-2026-12-22T115628Z-x86_64.json)、[日志](runs/2026-12-22T115628Z-x86_64.log) |
| [51059852753](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51059852753) | ARM64 | 同样的版本 | [数据](data/run-2026-12-22T124738Z-aarch64.json)、[日志](runs/2026-12-22T124738Z-aarch64.log) |
| [51059876059](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51059876059) | x64 | Besu 26.11.3 | [数据](data/run-2026-12-22T124941Z-x86_64.json)、[日志](runs/2026-12-22T124941Z-x86_64.log) |
| [51058100704](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51058100704) ([读取结果](runs/20261222T125323Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261222T125323Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz)), [51075609351](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51075609351) ([读取结果](runs/20261222T143408Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261222T143408Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz)) | ARM64 | Rayls 私有网络 | 两家银行和第四个成员 |
| [51065657427](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51065657427) ([读取结果](runs/20261222T133401Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T133401Z-X64-rayls-private-network/hub-transactions.jsonl.gz)), [51065819548](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51065819548) ([读取结果](runs/20261222T133407Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T133407Z-X64-rayls-private-network/hub-transactions.jsonl.gz)), [51075501582](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51075501582) ([读取结果](runs/20261222T142151Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T142151Z-X64-rayls-private-network/hub-transactions.jsonl.gz)) | x64 | Rayls 私有网络 | 两家银行和第四个成员 |
| [51083974284](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51083974284) ([读取结果](runs/20261222T150406Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T150406Z-X64-rayls-private-network/hub-transactions.jsonl.gz)), [51090552008](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51090552008) ([读取结果](runs/20261222T153046Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T153046Z-X64-rayls-private-network/hub-transactions.jsonl.gz)) | x64 | Rayls 私有网络 | 再加网络运营方 |
| [51084133496](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51084133496) ([读取结果](runs/20261222T150200Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261222T150200Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz)) | ARM64 | Rayls 私有网络 | 再加网络运营方 |

Enygma 代码用的是 2026 年 12 月 5 日的提交 [a2f3930](https://github.com/raylsnetwork/enygma/commit/a2f3930b574609e384463b1510ef6755fcc4de03)。Rayls 容器镜像的摘要保存在每次读取结果旁边。密钥要么每次运行新生成，要么是公开的开发密钥，整个测试不接触任何公链。Rayls 脚本会先等四个成员两两协商好密钥；我有几次启动在交易完成前就停了，比如碰到镜像下载限额，或者密钥还没协商好。那几次没有读取结果，在 Actions 历史里都看得到。

## 来源

2026 年 12 月 21 日和 22 日读取。

- Rayls 文档：[私有网络上的 DvP](https://docs.rayls.com/docs/delivery-vs-payment-on-rayls-private-networks?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Enygma 私密 DvP](https://docs.rayls.com/docs/enygma-private-dvp?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Enygma 隐私与审计](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[私有网络里的隐私](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- Rayls 博客：[测试网上的 Enygma DvP](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（2026 年 11 月 27 日，12 月 7 日加编者注）、[量子与 BN254 的 AMA 回顾](https://www.rayls.com/blog/quantum-ai-privacy-ama-recap?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)（2026 年 12 月 11 日）
- Rayls 代码：[enygma](https://github.com/raylsnetwork/enygma)、[rayls-sovereign-contracts](https://github.com/raylsnetwork/rayls-sovereign-contracts)、[rayls-sovereign-cli](https://github.com/raylsnetwork/rayls-sovereign-cli)
- Canton 文档：[隐私差异](https://docs.canton.network/appdev/modules/m2-privacy-differences)、[CIP-0056 代币标准](https://docs.canton.network/overview/reference/cip-0056)
- 以太坊基金会博客，[A security warning about the BN254 curve](https://blog.ethereum.org/2026/12/06/bn254-security-warning)，Justin Drake 和 Antonio Sanso，2026 年 12 月 6 日
- [Paladin 原子互换](https://lf-decentralized-trust-labs.github.io/paladin/head/tutorials/atomic-swap)、[Dfns 保密互换](https://docs.dfns.co/solutions/confidential-swap)、[Solana 保密结算](https://solana.com/developers/docs/defi/confidential-settlement)
- 我之前的测试：[Canton 对比以太坊](../2026-12-canton-vs-ethereum/)（2026 年 12 月 15 日）、[审计方访问](../2026-12-auditor-access/)（2026 年 12 月 8 日）

*不构成投资建议。作者 hansonhan，Rayls The Rail 社区贡献者。*
