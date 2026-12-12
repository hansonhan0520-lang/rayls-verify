# 公司怎样让审计方看到链上付款，同时不让竞争对手看到？

[English](README.md) · [币安广场版本](https://www.binance.com/zh-CN/square/post/398017174848777) · [X 上的 Quick Take](https://x.com/Hanson0520/status/2131667212801077613)

一家在链上给供应商付款的公司，要让审计方读到这些付款、又不让竞争对手看到，办法是：别把付款放在任何竞争对手节点会存储的账本上，再单独给审计方一个查看入口，比如公司自有账本上的只读登录或一个节点、每笔付款上的查看方角色（Canton），或者一把能解密隐私付款的审计密钥（Rayls Enygma Public，测试网试点）。共享链上的白名单做不到这一点：我在 2026 年 12 月 8 日的测试中，一条共享 Hyperledger Besu 链上竞争对手的节点完整读到了公司的两笔付款。

*2026 年 12 月 8 日，hansonhan；引文于 2026 年 12 月 11 日再次核对。下面所有测试都在一次性的测试网络上运行，用测试密钥，不涉及真实资金，不构成投资建议。*

![让审计方看到付款，竞争对手看不到](images/cover-zh.png)

上周我测了[私有 EVM 上的"私有"到底指什么](../2026-12-private-evm/README_ZH.md)：在一条共享的许可链上，每个成员的节点都存着所有成员的付款。财务团队接下来一定会问：如果不能让竞争对手看到，审计方又怎么看？审计方会不会看到超出审计范围的东西？

## 场景，以及要核对的四件事

公司给两家供应商付款：给供应商 1 付 1,250.00，这笔在审计范围内；给供应商 2 付 800.00，这笔不在审计范围内。每种方案我都问同样四个问题：

1. 竞争对手的节点会不会收到这笔付款？
2. 审计方能不能看到被审计的那笔，并且只看到那一笔？
3. 审计方能不能改动任何东西，还是只能读？
4. 审计结束后，公司能不能收回权限？审计方会不会留着副本？

## 几种方案，以及我的测试结果

| 方案 | 谁提供 | 竞争对手 | 审计方读到被审计的付款 | 审计方也读到另一笔付款 | 审计方能否改动 | 收回权限之后 |
|---|---|---|---|---|---|---|
| 一条共享许可链，竞争对手和审计方都是成员 | [Hyperledger Besu](https://docs.besu-eth.org/private-networks/concepts/permissioning) | 两笔都读到（实测） | 能（实测） | 能（实测） | 未测：这条链上审计方运行一个验证者 | 无从收回：每个成员的节点早已有副本 |
| 公司自有账本，审计方拿到只读登录 | Besu [RPC 登录鉴权](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate) | 没有登录，HTTP 401（实测） | 能（实测） | 能：登录打开的是整本账（实测） | 不能：发交易返回 HTTP 401，`-40100 Unauthorized`（实测） | 登录被拒，几秒前签发的令牌也被拒（实测） |
| 公司自有账本，审计方运行一个节点 | Besu 节点白名单 | 它的节点 0 个连接，停在第 0 个区块（实测） | 能（实测） | 能：节点收到全部历史（实测） | 未测 | 新付款不再到达，但旧付款的副本留在它那里（实测） |
| 每笔被审计的付款都把审计方列为查看方 | [Canton](https://docs.canton.network/appdev/deep-dives/privacy-model)（Daml 合约） | 它的节点持有 0 个合约；用这笔付款的合约 ID 去操作，返回 `CONTRACT_NOT_FOUND`（实测） | 能（实测） | 不能（实测） | 不能：转移和归档都返回 `DAML_AUTHORIZATION_ERROR`（实测） | 未测 |
| 对公众屏蔽、不对审计方屏蔽（shielded from the public, not from the auditor）：公链加一把审计密钥 | [Rayls Enygma Public](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)，测试网试点 | 只看到发生了一笔付款，看不到谁付给谁、付了多少（对一笔公开付款实测） | 能，设计如此：文档把"每一笔隐私交易，已解密"列为审计方能看到的内容 | 能，设计如此（文档；确切范围见 docs.rayls.com） | 不能：审计方"不能动用或转移任何人的资金"（文档） | 未测 |

第一行就是陷阱。节点白名单决定谁能加入网络，Besu 文档说得很直接：["本地许可只影响你的节点，不影响网络的其他部分"](https://docs.besu-eth.org/private-networks/concepts/permissioning)。竞争对手一旦成为成员，它的节点就会执行并存储每一笔付款，公司这边无论怎么设置都藏不住。

其余几行的差别在于审计方能看到的范围。Besu 按方法和按节点控制访问，所以有读取权限的审计方能读整本账。Canton 按合约控制，所以审计方只看到列了它名字的付款。Enygma Public 给每个部署设一个审计方，它能看到这个部署里的每一笔隐私付款。

![谁能读到公司的付款？](images/matrix-zh.png)

## 每项测试的结果

下面的数字都来自 x64、Besu 26.11.3 那次运行（[数据](data/run-2026-12-08T150722Z-x86_64.json)、[日志](runs/2026-12-08T150722Z-x86_64.log)）。ARM64 那次和 Besu 26.10.2 那次得到了相同的结果表。

### 共享链：竞争对手什么都能读到

在一条由公司、竞争对手、审计方和运营方各运行一个验证者的 QBFT 链上，公司给两家供应商付了款。竞争对手的节点返回了每笔付款的付款人、收款人和金额，以及供应商余额 125000（两位小数，即 1,250.00），既能通过代币的 `balanceOf` 读到，也能用 `eth_getStorageAt` 直接从合约存储里读到。审计方的节点读到的完全一样，包括审计范围外的那笔。

### 自有账本、只读登录：审计方什么都能读，什么都写不了

公司单独运行自己的账本，打开 JSON-RPC 登录。Besu 的凭证文件["定义用户信息以及他们能调用的 JSON-RPC 方法"](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate)，所以审计方账号只开了 12 个读取方法，比如 `eth_getTransactionByHash`、`eth_getLogs` 和 `eth_call`，别的都没有。没有登录或用猜的密码，节点返回 HTTP 401。用审计方的登录，节点返回了两笔付款，`eth_getLogs` 返回了全部 3 次代币转账（铸造加两笔付款）。发交易、加对等节点、往白名单里加节点、列出对等节点，全部返回 HTTP 401 和 `-40100 Unauthorized`。权限是按方法给的，不是按付款给的：没有哪个设置能让审计方只看一笔、看不到另一笔。

### 自有账本、审计方节点：副本会留下来

付款之后有两个节点加入公司的账本，设置完全相同，唯一的区别是只有审计方的节点在公司的节点白名单里。审计方的节点连上了，RPC 启动 2 秒后已经同步过了两笔付款，并读到了这两笔。竞争对手的节点一直是 0 个连接、停在第 0 个区块。随后公司对审计方节点调用 `perm_removeNodesFromAllowlist`：15 秒内公司节点的连接数降到 0，审计方节点停在第 34 个区块，而账本继续走到第 53 个区块，第三笔 300.00 的付款 20 秒后仍没有到达它。前两笔付款仍然能在审计方自己的节点上读到。

### 收回登录

公司把审计方从凭证文件里删掉，重启节点。审计方在重启前 8.5 秒拿到、刚刚还能用的令牌，重启后返回 HTTP 401，重新登录也被拒绝。Besu 的令牌本来也会["在生成五分钟后过期"](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate)，所以靠登录查看的审计方必须反复登录，收回权限正是在这一步生效。和节点不同，登录方式不会留下副本，除非审计方在有权限时自己保存了数据。

### Canton：审计方只看到列了它名字的付款

我运行了一个 Canton 3.6.3 网络：一个同步器，四个参与方节点，公司、审计方、竞争对手和供应商各一个，用的是 Canton 自带的 `Iou` 合约（`signatory payer`、`observer owner`、`observer viewers`）。公司创建了两笔付款，只在第一笔上把审计方列为查看方。之后审计方的节点持有 1 个合约，就是供应商 1 的 1,250.00；公司的节点持有 2 个；竞争对手的节点持有 0 个。审计方试图转移或归档这笔付款时，Canton 返回 `DAML_AUTHORIZATION_ERROR`，并指出缺少哪一方的授权。竞争对手用这笔付款的合约 ID 提交命令时，它自己的节点返回 `CONTRACT_NOT_FOUND`：这笔付款根本没有到过它那里。Canton 文档把这叫作"审计方作为观察方"模式，其中["审计方能看到合约及其生命周期，但不能对它采取行动"](https://docs.canton.network/appdev/deep-dives/privacy-model)。

### Enygma Public：任何人能读到什么

我不用任何账户，读了 Rayls 测试网上一笔固定的、早已公开的隐私 USDr 付款（[0x5a84…f450](https://testnet-explorer.rayls.com/tx/0x5a84068136fbc126a59cea8b0dc008ccf95c05de78d906395c3ed1db2190f450?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)，由另一位测试者在 11 月 24 日发起）。它涉及 4 个地址：Enygma 中继、Multicall3 和两个 Enygma 金库；产生 2 个作废标记（nullifier）、4 个承诺（commitment）和 4 条加密记录，明文代币转账为 0。付款双方和金额都没有出现。审计方那一侧我打不开，因为测试网上的审计方是 Rayls 自己。

## Rayls 在哪里

Rayls 提供其中两种方案，分别对应不同场景。

### Rayls Sovereign 是面向机构的"自有账本"方案

Rayls Sovereign 是["由单一机构运营的主权 EVM 兼容链"](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)，所以只在链内发生的付款，只有机构允许的人能看到，就像我测试的登录和节点方案。跨机构的付款经过私有网络枢纽（Private Network Hub）。对这部分付款，介绍页写道：["指定的私有网络审计方，通常是金融监管机构，持有解密密钥，可以查看私有网络枢纽的数据，但没有任何动用价值的能力"](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)。[隐私文档](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)提醒成员："假定其他成员能看到你何时发送、多久发送一次，但看不到内容和收款方"。同一页还说，私有网络运营方能读取跨链活动，所以建议据此选择运营方。机构之间的隐私转账用的是 Enygma Sovereign，也就是 Rayls 隐私协议面向机构的版本，文档说描述的是它["如今在生产环境中运行"](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)的样子。它"不能在 Rayls 公链上使用"，网络运营方和监管方"能读取每一笔 Enygma 转账，并能为某个参与方冻结某个代币"。

### Enygma Public 是公链上的"隐私付款 + 审计密钥"方案

Enygma Public 是面向公链的版本，目前是测试网试点，和 Enygma Sovereign 是两个不同的产品。Rayls 自己的概括是["Enygma Public 对公众屏蔽付款，不对审计方屏蔽"](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)。审计方能看到每一笔已解密的隐私交易，但不能动用、转移或冻结资金。审计范围按部署划定，文档写的是："每个部署一个审计方。审计方只能读取自己的部署，比如本国的部署。"值得知道哪些内容仍然公开：已注册账户的地址、公钥和用户名，以及资金进出隐私池时的地址、代币和金额。所以盯着链上的竞争对手能看到资金进出隐私池，但看不到公司在池内付给了谁。

按文档描述，这两款产品都不像 Canton 的查看方列表那样逐笔决定审计方能看什么。作为交换，Enygma Public 运行在任何人都能加入的链上，Sovereign 则让链内付款留在机构自己的防火墙之后。

## 我没有运行的其他方案

[ZKsync Prividium](https://docs.zksync.io/zk-stack/prividium) 是一条运行在机构自己的基础设施或云上的私有许可链。"完整的 RPC 和浏览器访问仅限链运营方和内部系统"，访问要经过代理 RPC，运营方可以"创建 Trader、Auditor 或 Admin 这样的角色"，访问"在合约函数级别控制，还可以按函数参数进一步限制"。这比 Besu 按方法的登录更细。这部分来自文档，我没有实测。

在 Besu 上，[Paladin](https://www.lfdecentralizedtrust.org/projects/paladin) 项目在应用层提供隐私。我同样没有实测。

## 选择之前要问的 5 个问题

1. 有没有竞争对手在存储我们付款的账本上运行节点？如果有，白名单藏不住。
2. 审计方的权限是按方法、按合约还是按部署给的？这决定它看到一笔还是全部。
3. 审计方拿到的是副本（一个节点），还是一个查看入口（登录、角色、密钥）？只有查看入口能完全收回。
4. 审计方能不能签名、发交易或改动任何东西？像上面这样实测，而不是只看角色名称。
5. 还有谁能读？Prividium 链的运营方、Canton 的同步器（它能看到["加密数据块、路由元数据（发给哪些验证者）和确认结果"](https://docs.canton.network/appdev/deep-dives/privacy-model)）、Rayls 私有网络运营方、Enygma 中继，各自能看到的都不一样。

## 自己重跑

整个实验在 GitHub Actions 上大约 4 分钟。打开 **Actions → auditor-access → Run workflow**，选择运行机器（x64 或 ARM64）和 Besu 版本。它会从 [GitHub 发布页](https://github.com/digital-asset/canton/releases/tag/v3.6.3)下载 Canton 3.6.3，先启动 Canton 网络，再在 Docker 里用新生成的密钥启动 7 个 Besu 节点，最后把数据文件和日志提交回这个文件夹。

| 运行 | 机器 | Besu | Canton | Actions 运行 |
|---|---|---|---|---|
| 2026-12-08 15:07:22 UTC | x64 | 26.11.3 | 3.6.3 | [48089272086](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/48089272086) |
| 2026-12-08 15:07:34 UTC | ARM64 | 26.11.3 | 3.6.3 | [48089287299](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/48089287299) |
| 2026-12-08 15:07:39 UTC | x64 | 26.10.2 | 3.6.3 | [48089301615](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/48089301615) |

三次运行得到相同的结果表。下面的动图是第一次运行日志的渲染，不是屏幕录制。

![x64 那次运行，逐行显示](images/run.gif)

更早的三次第一版运行（48087379711、48087400294、48087417526）每项测试结果都相同，但收回登录那一项测得不够干净；由于提交步骤的一个错误，它们的数据文件没有提交，这个错误已在提交 3c08f8b 中修复。

| 文件 | 作用 |
|---|---|
| [`gen_network.py`](gen_network.py) | 生成两条 Besu 链、登录账号（公司：全部方法；审计方：12 个读取方法）和两个后加入的节点 |
| [`experiment.py`](experiment.py) | 运行 T0 到 T6，写出 `data/run-<time>.json` 和 `runs/<time>.log` |
| [`canton/audit.canton`](canton/audit.canton)、[`canton/topology.conf`](canton/topology.conf) | Canton 网络和查看方测试 |
| [`run.sh`](run.sh)、[`docker-compose.yml`](docker-compose.yml) | 启动全部节点，把节点日志收进 `runs/<time>-nodes/` |
| [`contracts/DepositToken.vy`](contracts/DepositToken.vy) | Besu 上用的 39 行 Vyper 代币（两位小数） |
| [`images/make_images.py`](images/make_images.py)、[`images/make_gif.py`](images/make_gif.py) | 从数据文件画图，从运行日志生成动图 |

## 局限

这些是 CI 机器上的测试网络，不是生产部署。每次运行每种方案只做一组付款。Canton 网络在一台机器的一个进程里运行；每个参与方节点有自己独立的存储，但我没有测试跨物理主机的隔离。Besu 在这里代表"带登录的 EVM 账本"，其他客户端有各自的访问控制。我没有运行 Prividium 或 Rayls Sovereign，也打不开 Enygma 的审计方视图，关于它们的说法来自各自的文档。收回权限的测试展示的是公司这一侧发生了什么，不涉及审计方在有权限时可能保存的数据。

## 来源

- Besu：[JSON-RPC 鉴权与授权](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate)、[许可机制](https://docs.besu-eth.org/private-networks/concepts/permissioning)，2026 年 12 月 8 日查阅
- Canton：[隐私模型](https://docs.canton.network/appdev/deep-dives/privacy-model)、[合规](https://docs.canton.network/appdev/modules/m7-compliance)，2026 年 12 月 8 日查阅；[Canton 3.6.3 发布](https://github.com/digital-asset/canton/releases/tag/v3.6.3)（2026 年 10 月 20 日），其中 `daml/CantonExamples/Iou.daml` 定义了所用的合约
- ZKsync：[Prividium](https://docs.zksync.io/zk-stack/prividium)，2026 年 12 月 8 日查阅
- LF Decentralized Trust：[Paladin](https://www.lfdecentralizedtrust.org/projects/paladin)
- Rayls：[Enygma Public 谁能看到什么](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Rayls Sovereign 介绍](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[私有网络中的隐私](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)、[Enygma Sovereign](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)，2026 年 12 月 8 日查阅
- Rayls 测试网浏览器：[T0 用到的隐私付款](https://testnet-explorer.rayls.com/tx/0x5a84068136fbc126a59cea8b0dc008ccf95c05de78d906395c3ed1db2190f450?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- 我之前的测试：[私有 EVM，共享链对比每家银行一条账本](../2026-12-private-evm/README_ZH.md)（2026 年 12 月 3 日），[Enygma Public 的审计密钥](../2026-11-private-payments/)（2026 年 11 月 26 日）
