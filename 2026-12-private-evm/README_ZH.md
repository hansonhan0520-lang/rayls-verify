# 什么是私有 EVM 区块链，谁在提供？

[English](README.md) · [币安广场版](https://www.binance.com/zh-CN/square/post/394796709084775) · [X 速览](https://x.com/Hanson0520/status/2128367860657631391)

私有 EVM 区块链是一种兼容以太坊的账本：只有获准的机构才能运行节点、发送交易和读取数据，所以 Solidity 合约和常用工具照样能用，但公众什么也看不到。Hyperledger Besu、Avalanche L1、ZKsync Prividium 和 Rayls Sovereign 都提供这类链，它们的差别在于一个大多数对比都没讲的问题：链上的其他成员能不能读到你的付款。

*hansonhan 写于 2026 年 12 月 3 日。下面的测试跑在一次性的测试网络上，用的是测试密钥，不涉及真实资金。本文不构成投资建议。*

![私有 EVM 是什么，谁在提供？](images/cover-zh.png)

## 两种"私有"

"私有"可能指两件不同的事，银行需要知道自己买的是哪一种。

- **对外部保密。** 只有白名单里的节点能加入，只有白名单里的账户能发交易，公网上什么也看不到。
- **对其他成员保密。** B 银行读不到 A 银行的付款，即使两家在同一个网络里。

一条共享的许可链只能做到第一种。每个验证者都必须执行每一笔交易，才能对下一个区块达成一致，所以在同一个共享账本上，每个成员的节点都存着所有成员的数据。要做到第二种，需要不同的设计：分开的账本，或者在上面再加一层隐私。

## 谁在提供私有 EVM

| 方案 | 怎么做到"私有" | 其他成员能读到你的交易吗？ | 状态（2026 年 12 月 3 日） |
|---|---|---|---|
| [Hyperledger Besu](https://docs.besu-eth.org/private-networks/concepts/permissioning)（开源，LF Decentralized Trust） | 许可链上的节点白名单和账户白名单 | 共享链上能，见下文实测。内置的私有交易功能（Tessera）已在 [25.6.0 版](https://github.com/besu-eth/besu/releases/tag/25.6.0)删除，应用层隐私现在由 [Paladin](https://www.lfdecentralizedtrust.org/projects/paladin) 提供 | 在用；文档更新于 2026 年 11 月 23 日 |
| [Avalanche L1](https://build.avax.network/docs/avalanche-l1s/evm-configuration/permissions)（Ava Labs） | 交易白名单和部署白名单，决定谁能发交易、谁能部署合约 | 白名单管的是谁能操作；权限文档没有写对验证者隐藏数据 | 在用 |
| [ZKsync Prividium](https://docs.zksync.io/zk-stack/prividium)（Matter Labs） | 运行在机构自己的基础设施里，代理 RPC 按用户角色授权 | "完整的 RPC 和浏览器访问只限链的运营方"；其他用户只能看角色允许的内容。"只把状态根和零知识证明发到以太坊" | 在用；银行部署情况为厂商自述 |
| [Rayls Sovereign](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) | "由单一机构运营的主权 EVM 兼容链"，部署在机构自己的防火墙之后 | 自己账本内的交易读不到，因为每家机构一条自己的账本。跨机构消息是加密的：同行能看到元数据，网络运营方能读到内容（详见下文） | 在用；2026 年 7 月切换到 Axyl 共识，分阶段进行，机构运行未中断 |
| GoQuorum（Consensys） | 许可制以太坊客户端 | 不适用 | "已不再积极维护"；[Kaleido](https://www.kaleido.io/blockchain-blog/migrating-from-quorum-to-hyperledger-besu) 建议迁移到 Besu（2024 年 1 月） |

Canton Network 也常出现在这类名单里，但它的合约用 Daml 编写，[文档称之为"Canton 的智能合约语言"](https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs)，不是 EVM 上的 Solidity，所以不在本题范围内。

## 我测试了什么：谁能读到一笔 1,250.00 的付款

我用 Hyperledger Besu 把两种设计并排搭起来，对每种都问同一个问题：A 银行用代币化存款给客户付 1,250.00 之后，其他人在自己的节点上用普通的 JSON-RPC 调用能读到什么？

**搭建方式。** 8 个 Besu 节点跑在 GitHub Actions 的 Docker 里，每次运行都重新生成密钥和账户（[`gen_network.py`](gen_network.py)）：

- **一条共享链**（链 7001）：4 个 QBFT 验证者，分别由 A 银行、B 银行、C 银行和一个运营方运行，有节点白名单和账户白名单。
- **每家银行一条账本**（链 7101 和 7102）：A 银行和 B 银行各自运行一条单验证者的链。A 银行的 RPC 需要登录。
- **两个后加入的节点**：在付款之后加入共享链，创世文件和设置完全相同，唯一的区别是成员的节点白名单里有观察节点（observer），没有外部节点（outsider）。这是实验里唯一改变的变量。
- **公链对照组**：Rayls 测试网上一笔固定的、早已公开的转账，[一笔 0.01 USDr 的取出交易](https://testnet-explorer.rayls.com/tx/0x74ea2ef5269beb130229d087b91a2f517815e2b0dd97d0bcf3901da377d12338?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)，不用任何账户、不登录直接读取。

代币是一个 39 行的 Vyper 合约，两位小数（[`contracts/DepositToken.vy`](contracts/DepositToken.vy)），所以 1,250.00 在链上存为 125000。每次运行前，工作流都会重新编译合约，并核对和仓库里的编译结果一致。

**运行记录。** 2026 年 12 月 3 日完整测试运行 3 次，结果完全一致：

| 运行 | 机器 | Besu | 日志 |
|---|---|---|---|
| [`run-2026-12-03T052733Z-x86_64`](data/run-2026-12-03T052733Z-x86_64.json) | x64 | 26.11.3 | [Actions 记录](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/47042623191) |
| [`run-2026-12-03T0523Z`](data/run-2026-12-03T0523Z.json) | ARM64 | 26.11.3 | [Actions 记录](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/47042200791) |
| [`run-2026-12-03T0524Z`](data/run-2026-12-03T0524Z.json) | x64 | 26.10.2 | [Actions 记录](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/47042212250) |

同一天在加入"后加入节点"之前还跑过 4 次，其余各行的结果都和上面一致：[`0345Z`](data/run-2026-12-03T0345Z.json)、[`0348Z`](data/run-2026-12-03T0348Z.json)、[`0351Z`](data/run-2026-12-03T0351Z.json) 和 [`0516Z`](data/run-2026-12-03T0516Z.json)，最后一次是在 Actions 页面上手动触发的。

![谁能读到 A 银行这笔付款？](images/matrix-zh.png)

| 观察者 | 设置 | 付款存在 | 付款人 | 收款人 | 金额 | 客户余额 |
|---|---|---|---|---|---|---|
| 任何人 | Rayls 公共测试网（对照组） | 能 | 能 | 能 | 能 | 未检查 |
| 外部节点，不在白名单 | 一条共享链 | 不能 | 不能 | 不能 | 不能 | 不能 |
| 后加入的节点，在白名单 | 一条共享链 | 能 | 能 | 能 | 能 | 能 |
| B 银行自己的节点 | 一条共享链 | 能 | 能 | 能 | 能 | 能 |
| C 银行自己的节点 | 一条共享链 | 能 | 能 | 能 | 能 | 能 |
| 运营方的节点 | 一条共享链 | 能 | 能 | 能 | 能 | 能 |
| B 银行自己的节点 | 每家银行一条账本 | 不能 | 不能 | 不能 | 不能 | 不能 |
| A 银行，登录后 | 每家银行一条账本 | 能 | 能 | 能 | 能 | 能 |

### 每项测试显示了什么

**在一条共享链上，每个成员都能读到全部内容。** B 银行、C 银行和运营方各自在自己的节点上用 `eth_getTransactionByHash` 找到了这笔付款，从交易输入和 `Transfer` 事件里解出了付款人、收款人和 125000，并用 `balanceOf` 读到客户余额 125000。它们还在没有代币 ABI 的情况下，用 `eth_getStorageAt` 直接从合约存储里读到了同样的 125000。每次运行中，4 个节点对这笔付款所在区块报出的区块哈希都相同：同一本账，每个成员都完整持有。

**节点白名单决定谁能进来，而进来就意味着拿到全部历史。** 两个后加入的节点都是在付款之后才启动的。45 秒后，外部节点没有任何连接、停在第 0 个区块、找不到这笔付款，4 个成员的连接列表里也都没有它。观察节点设置完全相同，只是在白名单里：它连上了 4 个节点，追到了链的最新高度（视运行不同为第 33 到 35 个区块），并完整读到了第 6 或第 7 个区块里的这笔付款，而那时它还不存在。既然两者唯一不同的设置是在不在白名单里，挡住外部节点的就是白名单；而一旦被放进来，就拿到了整本历史账本。一个有余额、但不在账户白名单里的账户，在 A 银行和 B 银行的节点上都被拒绝，错误码 -32007，"Sender account not authorized to send transactions"；而一个在白名单里的账户，通过 C 银行的节点发同类交易被接受了，说明拒绝来自白名单，而不是交易本身有问题。

**每家银行一条账本，B 银行就进不来。** 在分开账本的设置里，A 银行做了同样一笔付款。B 银行的节点对这个交易哈希返回 `null`，代币地址上的合约代码是 0 字节。不登录调用 A 银行的 RPC，返回 HTTP 401。B 银行的节点接受了连接 A 银行节点的 `admin_addPeer` 请求，但 20 秒后两边都没有连接。挡在中间的有两样东西：A 银行节点的白名单里只有它自己，两条账本的创世文件也不同。这个测试没有把两者分开验证。A 银行登录后能完整读到付款和余额。

有一个看起来奇怪但正常的细节：同一次运行里，代币在共享链和 A 银行账本上的地址相同，因为部署它的是同一个账户、用的是同一个 nonce。它们是两条不同链上的两个不同合约。

![工作流打印出的运行过程](images/run.gif)

## 选型时这意味着什么

共享的许可制 EVM 是对公众保密，不对成员保密，也包括后来加入的成员，他们会拿到全部历史。如果成员本来就应该看到彼此的活动，比如同一集团下的子公司，或者参与者之间本就完全透明的市场，这没问题。但如果是互相竞争的银行共用一本账，这就是问题。Besu 自己的文档说得很直接："本地许可只影响你的节点，不影响网络的其他部分"；如果某个成员不守规则，其他节点"无法阻止这个作恶者向别人开放链的访问"。

分开的账本让数据留在主人手里，但两家银行之间还是需要结算。各家方案的做法不同：

- **Besu** 交给应用层处理，开源项目 Paladin 做的就是这件事。
- **ZKsync Prividium** 把数据留在运营方，按角色控制谁能读，并把证明发到以太坊。
- **Rayls** 让每家机构一条 Sovereign 账本，再连到一个共享的私有网络枢纽（Private Network Hub）。账本"保存明文的余额、交易对手和合约状态"；传出去的是"一个加密载荷，附带一个默克尔证明"（[架构文档](https://docs.rayls.com/docs/rayls-sovereign-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)）。

Rayls 的[隐私文档](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)自己写明了其中的取舍：

- 任何能读取枢纽的人，包括其他参与方，都能看到一些元数据，比如每批消息由哪个参与方提交、何时提交，但看不到内容、收款方，以及 Enygma 转账的金额。铸造和销毁在枢纽上是公开的。
- 每个参与方注册时，它的查看密钥会加密交给私有网络运营方，所以运营方能读取跨枢纽的消息、Enygma 转账和 DvP 条款。运营方"看不到参与方链内从未经过枢纽的活动"。查看密钥只能读："不能签名，也不能动用资金"。
- 机构之间的 Enygma 转账，收款方隐藏在最多 6 个参与方之中；付款方不隐藏。
- 指定的私有网络审计方（通常是金融监管机构）可以通过解密密钥查看枢纽上的数据，但不能动用资金（[简介](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)）。跨机构的活动对公众保密，但不对审计方保密。

所以在 Rayls 上，"其他成员能读到我的付款吗"这个问题的答案是：自己账本内的活动，读不到；跨机构转账，部分能读到：同行能看到元数据，运营方（通常是央行、清算所或银行集团母公司，见[谁能看到什么](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)）能读到内容。我的分账本测试复现的是这套设计的前一半，即每家银行一条账本，用的是 Besu 而不是 Rayls 自己的软件。枢纽和 Enygma 不在测试范围内。

## 选择私有 EVM 前要问的 5 个问题

1. **每个成员的节点都存着我的交易吗？新成员会拿到我的历史吗？** 请一个同行在他自己的节点上查你的某个交易哈希。在共享链上，他能查到，之后被放进来的任何节点也能查到。
2. **访问控制是由整个网络执行，还是由每个节点自己的设置执行？** 本地白名单只约束设置它的那个节点。
3. **谁持有查看或解密密钥，他们能动用资金吗？** 要找只能读、不能签名的密钥。
4. **和其他机构结算时，什么会离开我的账本？** 内容、元数据、证明，还是什么都没有。
5. **我能自己复现厂商的隐私说法吗？** 这个文件夹里的测试，在 GitHub Actions 上每次运行大约 3 分钟。

## 自己运行一遍

- **在 GitHub 上：** Actions → `private-evm` → Run workflow。可以选 Besu 版本和 x64 或 ARM64 机器。数据和日志会自动提交回这个文件夹。
- **在自己电脑上**（需要 Docker 和 Python 3.12）：`pip install web3==7.16.0 vyper==0.4.3`，然后运行 `MODE=docker ./run.sh`。

| 文件 | 作用 |
|---|---|
| [`gen_network.py`](gen_network.py) | 生成三条链、新密钥、白名单，以及 A 银行账本的登录 |
| [`run.sh`](run.sh)、[`docker-compose.yml`](docker-compose.yml) | 启动 8 个节点、运行测试、保留每个节点日志的最后 200 行 |
| [`experiment.py`](experiment.py) | 测试 T0 到 T4（T2 包含后加入节点）；结果表的每一格都来自每次运行保存在 `data/` 里的数值（JSON-RPC 返回值；公链对照组来自浏览器 API） |
| [`contracts/`](contracts) | 代币源码、编译脚本和编译结果 |
| [`data/`](data)、[`runs/`](runs) | 每次运行的一个 JSON 文件和一份日志，以及节点日志 |

## 局限

- 这是 CI 机器上的测试网络，不是生产部署。它显示的是协议本身让什么可见；真实网络还会加上自己的访问控制、监控和合约。
- Besu 在这里代表"共享的许可制 EVM"。Avalanche L1 和 Prividium 没有实际运行。
- 我没有运行 Rayls Sovereign。关于 Rayls 的说法来自上面链接的官方文档。
- 前 4 次运行没有后加入节点；它是我后来为外部节点测试加上的正向对照。
- 每次运行只测了一个代币上的一笔付款。这个结果来自共享账本的工作方式，我预期其他交易类型也一样，但只测了这一种。

## 来源

- Rayls 文档，Rayls Sovereign 简介：https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls 文档，Rayls Sovereign 架构与组件：https://docs.rayls.com/docs/rayls-sovereign-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls 文档，私有网络中的隐私：https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls 文档，谁能看到什么：隐私与监督（Enygma Sovereign）：https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls 测试网浏览器，对照组交易：https://testnet-explorer.rayls.com/tx/0x74ea2ef5269beb130229d087b91a2f517815e2b0dd97d0bcf3901da377d12338?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Besu 文档，许可机制（2026 年 11 月 23 日更新）：https://docs.besu-eth.org/private-networks/concepts/permissioning
- Besu 25.6.0 版发布说明，"Remove Tessera Privacy feature #8369"：https://github.com/besu-eth/besu/releases/tag/25.6.0
- LF Decentralized Trust，Sunsetting Tessera and Simplifying Besu（2024 年 9 月 24 日）：https://www.lfdecentralizedtrust.org/blog/sunsetting-tessera-and-simplifying-hyperledger-besu
- LF Decentralized Trust，Paladin：https://www.lfdecentralizedtrust.org/projects/paladin
- Avalanche 文档，EVM L1 的权限设置：https://build.avax.network/docs/avalanche-l1s/evm-configuration/permissions
- ZKsync 文档，Prividium：https://docs.zksync.io/zk-stack/prividium
- Kaleido，Migrating from Quorum to Hyperledger Besu（2024 年 1 月 31 日）：https://www.kaleido.io/blockchain-blog/migrating-from-quorum-to-hyperledger-besu
- Canton 文档，Canton for Ethereum developers：https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs
- 测试代码、数据和日志：本文件夹
