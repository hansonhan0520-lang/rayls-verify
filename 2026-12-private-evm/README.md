# What is a private EVM blockchain, and who offers one?

[中文版](README_ZH.md) · [Binance Square copy (Chinese)](https://www.binance.com/zh-CN/square/post/394796709084775) · [Quick Take on X](https://x.com/Hanson0520/status/2128367860657631391)

A private EVM blockchain is an Ethereum-compatible ledger where only approved organisations can run nodes, send transactions and read data, so Solidity contracts and standard tools work but the public sees nothing. Hyperledger Besu, Avalanche L1s, ZKsync Prividium and Rayls Sovereign all offer one, and they differ on a question most comparisons skip: whether the other members of the network can read your payments.

*Written 3 December 2026 by hansonhan. The test below ran on a throwaway network with test keys and no real money. Nothing here is investment advice.*

![What is a private EVM, and who offers one?](images/cover-en.png)

## Two kinds of "private"

"Private" can mean two different things, and a bank needs to know which one it is buying.

- **Private from outsiders.** Only allowlisted nodes can join and only allowlisted accounts can send transactions. The public internet sees nothing.
- **Private from the other members.** Bank B cannot read bank A's payments even though both are on the same network.

A shared permissioned chain gives the first. Every validator has to execute every transaction to agree on the next block, so on one shared ledger each member's node holds every member's data. The second needs a different design: separate ledgers, or a privacy layer on top.

## Who offers a private EVM

| Offering | How it is private | Can other members read your transactions? | Status (3 Dec 2026) |
|---|---|---|---|
| [Hyperledger Besu](https://docs.besu-eth.org/private-networks/concepts/permissioning) (open source, LF Decentralized Trust) | Node and account allowlists on a permissioned chain | Yes on a shared chain, measured below. Built-in private transactions (Tessera) were removed in [release 25.6.0](https://github.com/besu-eth/besu/releases/tag/25.6.0); app-layer privacy now comes from [Paladin](https://www.lfdecentralizedtrust.org/projects/paladin) | Live; docs updated 23 Nov 2026 |
| [Avalanche L1](https://build.avax.network/docs/avalanche-l1s/evm-configuration/permissions) (Ava Labs) | Transaction AllowList and Deployer AllowList decide who can send and who can deploy | The allowlists control who can act; the permissions docs do not describe hiding data from validators | Live |
| [ZKsync Prividium](https://docs.zksync.io/zk-stack/prividium) (Matter Labs) | Runs inside the institution's own infrastructure; a proxy RPC checks each user's role | "Full RPC and explorer access remain restricted to chain operators and internal systems"; other users see what their role allows. "Only the state roots and zero-knowledge proofs are posted to Ethereum" | Live; bank deployments are vendor-reported |
| [Rayls Sovereign](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) | "A sovereign EVM-compatible chain operated by a single institution", behind its own firewalls | Not inside your own ledger, since each institution has its own. Cross-institution messages are encrypted: peers see metadata, the network operator can read them (details below) | Live; moved to the Axyl consensus in July 2026, phased so institutions kept running |
| GoQuorum (Consensys) | Permissioned Ethereum client | n/a | "No longer actively maintained"; [Kaleido](https://www.kaleido.io/blockchain-blog/migrating-from-quorum-to-hyperledger-besu) recommends moving to Besu (Jan 2024) |

Canton Network often appears in the same lists, but its contracts are written in Daml, ["Canton's smart contract language"](https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs), not Solidity on the EVM, so it is outside this question.

## What I tested: who can read one 1,250.00 payment

I built the two designs side by side with Hyperledger Besu and asked the same question of each: after bank A pays its client 1,250.00 in a tokenized deposit, what can everyone else read with ordinary JSON-RPC calls on their own node?

**Setup.** Eight Besu nodes in Docker on a GitHub Actions runner, with new keys and accounts generated on every run ([`gen_network.py`](gen_network.py)):

- **One shared chain** (chain 7001): four QBFT validators run by bank A, bank B, bank C and an operator, with a node allowlist and an account allowlist.
- **A ledger per bank** (chains 7101 and 7102): bank A and bank B each run their own one-validator chain. Bank A's RPC needs a login.
- **Two late nodes** that join the shared chain after the payment, with the same genesis file and the same settings. The only difference is that the members' node allowlist includes the observer and not the outsider. That is the controlled variable.
- **A public-chain control**: one fixed, already-public transfer on the Rayls testnet, [an unshield of 0.01 USDr](https://testnet-explorer.rayls.com/tx/0x74ea2ef5269beb130229d087b91a2f517815e2b0dd97d0bcf3901da377d12338?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), read with no account and no login.

The token is a 39-line Vyper contract with two decimals ([`contracts/DepositToken.vy`](contracts/DepositToken.vy)), so 1,250.00 is stored as 125000. The workflow recompiles it and checks it matches the committed artifact before every run.

**Runs.** Three runs of the full test on 3 December 2026, all with identical results:

| Run | Machine | Besu | Log |
|---|---|---|---|
| [`run-2026-12-03T052733Z-x86_64`](data/run-2026-12-03T052733Z-x86_64.json) | x64 | 26.11.3 | [Actions run](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/47042623191) |
| [`run-2026-12-03T0523Z`](data/run-2026-12-03T0523Z.json) | ARM64 | 26.11.3 | [Actions run](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/47042200791) |
| [`run-2026-12-03T0524Z`](data/run-2026-12-03T0524Z.json) | x64 | 26.10.2 | [Actions run](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/47042212250) |

Four earlier runs the same day, before I added the late joiner, match these on every other row: [`0345Z`](data/run-2026-12-03T0345Z.json), [`0348Z`](data/run-2026-12-03T0348Z.json), [`0351Z`](data/run-2026-12-03T0351Z.json) and [`0516Z`](data/run-2026-12-03T0516Z.json), the last one started by hand from the Actions page.

![Who can read bank A's payment?](images/matrix-en.png)

| Observer | Setup | Payment exists | Sender | Recipient | Amount | Client's balance |
|---|---|---|---|---|---|---|
| Anyone | Rayls public testnet (control) | yes | yes | yes | yes | not checked |
| Outsider node, not allowlisted | One shared chain | no | no | no | no | no |
| Late joiner on the allowlist | One shared chain | yes | yes | yes | yes | yes |
| Bank B's own node | One shared chain | yes | yes | yes | yes | yes |
| Bank C's own node | One shared chain | yes | yes | yes | yes | yes |
| Operator's node | One shared chain | yes | yes | yes | yes | yes |
| Bank B's own node | A ledger per bank | no | no | no | no | no |
| Bank A, logged in | A ledger per bank | yes | yes | yes | yes | yes |

### What each test showed

**On one shared chain, every member reads everything.** Bank B, bank C and the operator each found the payment on their own node with `eth_getTransactionByHash`, decoded the sender, recipient and 125000 from the transaction input and the `Transfer` event, and read the client's balance of 125000 with `balanceOf`. They also read the same 125000 straight from contract storage with `eth_getStorageAt`, without the token's ABI. All four nodes reported the same block hash for the payment's block in every run: one ledger, held in full by every member.

**The node allowlist decides who gets in, and getting in means getting the history.** Both late nodes started after the payment. After 45 seconds the outsider had 0 peers, was still at block 0 and could not find the payment, and none of the four members listed it as a peer. The observer, set up the same way but on the allowlist, had 4 peers, had caught up to the chain's head (block 33 to 35 depending on the run) and read the whole payment from block 6 or 7, which was mined before it existed. Since allowlist membership is the only setting that differs between the two, it is what kept the outsider out, and admission came with the full past ledger. A funded account that is not on the account allowlist was refused by bank A's node and by bank B's node with error -32007, "Sender account not authorized to send transactions"; an allowlisted account sending the same kind of transaction through bank C's node was accepted, so the refusal comes from the allowlist and not from a broken transaction.

**A ledger per bank keeps bank B out.** On the separate-ledger setup bank A made the same payment. Bank B's node returned `null` for the transaction hash and 0 bytes of code at the token's address. Calling bank A's RPC without a login returned HTTP 401. Bank B's node accepted an `admin_addPeer` request for bank A's node, but neither node had a peer 20 seconds later. Two things stand in the way: bank A's node allowlists only itself, and the two ledgers have different genesis files. This test does not separate the two. Bank A, logged in, read the payment and the balance in full.

One detail that looks odd but is expected: the token has the same address on the shared chain and on bank A's ledger within a run, because the same deployer account deployed it with the same nonce. They are different contracts on different chains.

![The run, as the workflow printed it](images/run.gif)

## What this means when choosing one

A shared permissioned EVM is private from the public, not from its members, and that includes members admitted later, who receive the full history. That is fine when members are meant to see each other's activity, such as one group's subsidiaries or a market where full transparency between participants is the rule. It is a problem when competing banks share the ledger. Besu's own documentation is direct about this: "Local permissioning affects your node but not the rest of the network", and if one member decides not to follow the rules, the other nodes "cannot prevent the bad actor from allowing access to the chain".

Separate ledgers keep data with its owner, but two banks still need to settle with each other. Each offering answers that differently:

- **Besu** leaves it to the application layer, with Paladin as the open-source project for that.
- **ZKsync Prividium** keeps data with the operator, controls reading by role, and posts proofs to Ethereum.
- **Rayls** pairs a Sovereign ledger per institution with a shared Private Network Hub. The ledger "holds plaintext balances, counterparties and contract state"; what leaves is "an encrypted payload accompanied by a Merkle proof" ([architecture](https://docs.rayls.com/docs/rayls-sovereign-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)).

Rayls's [privacy page](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) states the trade-offs itself:

- Anyone who can read the Hub, including other participants, sees metadata such as which participant submitted each batch and when, but not the content, the receiver or, for Enygma transfers, the amounts. Mints and burns are public on the Hub.
- Each participant's view key is encrypted to the Private Network operator when it registers, so the operator can read cross-Hub messages, Enygma transfers and DvP terms. It "doesn't see activity inside a participant's chain that never crosses the Hub". A view key can only read: "it can't sign or spend".
- For Enygma transfers between institutions, the receiver is hidden among up to six participants; the sender is not hidden.
- A designated Private Network Auditor, usually a financial regulator, can view Hub data through decryption keys but cannot move value ([introduction](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)). Cross-institution activity is shielded from the public, not from the auditor.

So on Rayls the answer to "can other members read my payments?" is no for activity inside your own ledger, and partly for cross-institution transfers: peers see metadata, and the operator, usually a central bank, a clearing house or the parent of a banking group ([who sees what](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)), can read the contents. My separate-ledger test reproduces the first half of that design, one ledger per bank, with Besu rather than Rayls's own software. The Hub and Enygma were not part of the test.

## Five questions to ask before choosing a private EVM

1. **Does every member's node hold my transactions, and does a new member get my history?** Ask a peer to look up one of your transaction hashes on its own node. On a shared chain it will find it, and so will any node admitted later.
2. **Is access enforced by the network or by each node's settings?** Local allowlists bind only the node that sets them.
3. **Who holds view or decryption keys, and can they move money?** Look for keys that can read but not sign.
4. **What leaves my ledger when I settle with another institution?** Content, metadata, proofs, or nothing.
5. **Can I reproduce the vendor's privacy claim myself?** The test in this folder took about three minutes per run on GitHub Actions.

## Run it yourself

- **On GitHub:** Actions → `private-evm` → Run workflow. Pick a Besu version and an x64 or ARM64 runner. The data and logs are committed back to this folder.
- **On your own machine** (Docker and Python 3.12): `pip install web3==7.16.0 vyper==0.4.3`, then `MODE=docker ./run.sh`.

| File | What it does |
|---|---|
| [`gen_network.py`](gen_network.py) | Makes the three chains, new keys, allowlists and the login for bank A's ledger |
| [`run.sh`](run.sh), [`docker-compose.yml`](docker-compose.yml) | Start the eight nodes, run the test, keep the last 200 lines of each node's log |
| [`experiment.py`](experiment.py) | Tests T0 to T4 (T2 includes the late joiner); every cell of the result table comes from values saved per run in `data/` (JSON-RPC answers, and the explorer API for the public control) |
| [`contracts/`](contracts) | The token source, its build script and the compiled artifact |
| [`data/`](data), [`runs/`](runs) | One JSON file and one log per run, plus node logs |

## Limits

- A test network on a CI runner, not a production deployment. It shows what the protocol makes visible; real networks add their own access controls, monitoring and contracts.
- Besu stands in for a shared permissioned EVM. Avalanche L1s and Prividium were not run.
- I did not run Rayls Sovereign. Statements about Rayls come from its documentation, linked above.
- The first four runs did not include the late joiner; I added it as a positive control for the outsider test.
- Each run used one payment on one token. The result is a property of how a shared ledger works, so I would expect the same for other transaction types, but I tested only this one.

## Sources

- Rayls docs, A warm introduction to Rayls Sovereign: https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls docs, Rayls Sovereign architecture and components: https://docs.rayls.com/docs/rayls-sovereign-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls docs, Privacy in a Private Network: https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls docs, Who sees what: privacy and oversight (Enygma Sovereign): https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Rayls testnet explorer, control transaction: https://testnet-explorer.rayls.com/tx/0x74ea2ef5269beb130229d087b91a2f517815e2b0dd97d0bcf3901da377d12338?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan
- Besu docs, Permissioning (updated 23 Nov 2026): https://docs.besu-eth.org/private-networks/concepts/permissioning
- Besu release 25.6.0, "Remove Tessera Privacy feature #8369": https://github.com/besu-eth/besu/releases/tag/25.6.0
- LF Decentralized Trust, Sunsetting Tessera and Simplifying Besu (24 Sep 2024): https://www.lfdecentralizedtrust.org/blog/sunsetting-tessera-and-simplifying-hyperledger-besu
- LF Decentralized Trust, Paladin: https://www.lfdecentralizedtrust.org/projects/paladin
- Avalanche docs, permissions for EVM L1s: https://build.avax.network/docs/avalanche-l1s/evm-configuration/permissions
- ZKsync docs, Prividium: https://docs.zksync.io/zk-stack/prividium
- Kaleido, Migrating from Quorum to Hyperledger Besu (31 Jan 2024): https://www.kaleido.io/blockchain-blog/migrating-from-quorum-to-hyperledger-besu
- Canton docs, Canton for Ethereum developers: https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs
- Test code, data and logs: this folder
