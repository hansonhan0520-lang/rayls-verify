[中文版](README_ZH.md) · [Binance Square copy (Chinese)](https://www.binance.com/zh-CN/square/post/401829851803260) · [Quick Take on X](https://x.com/Hanson0520/status/2135570029324415067)

# How can two banks settle tokenized assets on-chain without revealing their balances to each other?

Each bank first splits off exactly the amount it is trading, and then the two pieces change hands in one atomic delivery-versus-payment (DvP) step on a ledger that shows each bank only its own part. In my tests on local networks on 22 December 2026, that kept both remaining balances unread on Canton, on a Rayls Private Network and in Rayls' open-source Enygma DvP code. On a shared Besu chain with ordinary ERC-20 tokens, each bank could still read the other's balance.

![Same trade, same ledger: what the other bank reads with and without the split](images/cover-en.png)

A private ledger alone did not do it. On Canton, with a small contract I wrote for the test, paying straight out of a 5,000,000.00 holding showed Bank B the 4,901,500.00 that Bank A had left. When Bank A split off the 98,500.00 first, Bank B's node received no contract showing the rest.

## Why a private ledger is not enough by itself

On ledgers that store value as separate pieces, a payment works like a banknote. Pay a 98,500.00 bill with a 5,000,000.00 note and the change comes back across the same counter, in front of the other bank. Canton contracts work this way, and so do the notes in Rayls' Enygma DvP code: a holding is used up whole, and what is left becomes a new piece.

If the change is made inside the trade, the counterparty is a party to the transaction that creates it. If the bank gets change before the trade, only the exact amount is on the table. An ordinary ERC-20 token has no pieces at all, just one public number per account, so there is nothing to split off that would stay out of sight.

## What each bank could read

The trade is the same everywhere. Bank A holds 5,000,000.00 in cash tokens and pays 98,500.00 for 100.00 of Bank B's 2,000.00 bonds. The question to each bank afterwards is what the other has left: 4,901,500.00 in cash for Bank A, 1,900.00 bonds for Bank B. I answered it from the other bank's seat, using only that bank's own node, keys and local database, plus the ledger that all members share.

| Local test network, 22 Dec 2026 | Whole holding used in the trade | Exact amount split off first |
|---|---|---|
| **Shared Besu chain**, four validators, ERC-20 tokens | Both banks read the other's balance with one `balanceOf` call | Still read: the fresh trading account leads one step back to the account that funded it |
| **Canton 3.6.3**, one node per institution, my own test contract | Both banks' nodes received the other's change: 4,901,500.00 and 1,900.00 | Neither bank's node received it |
| **Rayls Private Network**, four members, started with the Rayls CLI | Cash: Bank B could not read it, because Rayls' deposit step is the split. Bonds: Bank A read 1,900.00 on the shared Hub, because Bank B had registered its whole holding there | Neither bank could read the other's |
| **Rayls' Enygma DvP code**, local chain, both assets shielded | Not possible: the proof circuit refused to pay 98,500.00 out of a 5,000,000.00 note | Neither bank could read the other's. If a bank fills its shielded balance with a public deposit, that deposit stays readable |

*What was run: the open-source or demo software of each project on GitHub Actions machines, x64 and ARM64, with the same answers every time: three runs for rows 1, 2 and 4, eight for row 3. Three of the row 3 runs also read the trade as the network operator, who sees more by design (below). What was not run: any production deployment.*

![Which remaining balance the other bank could read, per setup](images/matrix-en.png)

### On a shared Besu chain, the split did not help

Four institutions each run a validator, and the node allowlist names only those four. A list like that is meant to keep outsiders away. Between members it changes nothing, because each bank's own node holds the whole state and reading the other bank's balance takes one call. Moving the exact amount to a new account first did not help on this chain: the `Transfer` event names the account it came from, and that account's balance is public to every member.

### On Canton, the split decided what the other bank received

I wrote a small [Daml contract](daml/daml/Settle.daml) with a `Split` choice and ran both versions of the trade. With the split inside the trade, Bank B's node received two amounts of Bank A's cash, 98,500.00 and 4,901,500.00. With the split done beforehand, Bank B's node received no contract showing Bank A's other cash, and Bank A's node saw only 100.00 bonds. Final balances were identical in both versions, so the only thing that changed was who learned what. Another bank on the same network, with no part in the trade, received 0 transactions.

This fits Canton's rule that ["Contract data is visible only to signatories and observers."](https://docs.canton.network/appdev/modules/m2-privacy-differences) The bank taking part in the trade is one of those parties. The two token issuers are too: in my contract, the cash issuer still saw Bank A's remaining cash and the registrar saw Bank B's remaining bonds. Canton's token standard has a contract type for the set-aside step: ["An `Allocation` contract represents a reservation of assets to a specific leg of a settlement, backed by locked holdings."](https://docs.canton.network/overview/reference/cip-0056) I used my own minimal contract, not that standard.

### On a Rayls Private Network, the cash side splits itself

[Rayls](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) gives each institution its own EVM chain and connects them through a shared Hub. Its docs say of trades between two institutions: ["Rayls does this with Enygma DvP, which settles both legs in a single transaction on the Hub."](https://docs.rayls.com/docs/delivery-vs-payment-on-rayls-private-networks?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) I started a four-member network with the [Rayls CLI](https://docs.rayls.com/docs/running-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) and settled the trade with the project's own contracts and commands.

The split is built in on the cash side. Before the swap, Bank A calls `depositToDvp` for exactly 98,500.00, and a zero-knowledge proof hides the amount. I then read every transaction and log on the Hub (506 and 8,462 in run 51058100704). The 50,000,000.00 that the cash issuer minted is there in plain numbers, as the [docs say it will be](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan). Bank A's 5,000,000.00, its remaining 4,901,500.00 and the 98,500.00 price are not. Bank B's own chain and database hold the 98,500.00 it was paid and none of Bank A's other amounts, and the fourth member's hold no amount from the trade.

The Hub does keep a record of Bank A's balance, as a commitment, which works like a sealed envelope. With the secret value from Bank A's own database it opens to 4,901,500.00. When I gave Bank B the right number and Bank B's own secret, it did not open, so Bank B cannot even confirm a correct guess that way.

The bond side is where the bank has to do the split itself. The bond is an ERC-1155 token, and the docs say: ["Issuers report changes in supply in clear, for Enygma tokens and other registered tokens alike."](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) When Bank B put all 2,000.00 into the registered token, Bank A could read the 1,900.00 left. When Bank B kept the holding in a token on its own chain and moved only 100.00 into the registered one, the Hub showed 100.00 and not the rest. All of these readings come from the CLI's demo network, not from a bank's production deployment.

### The Rayls network operator can read what Bank B cannot

A compliance officer asks the opposite question: who can still check this trade? On a Rayls Private Network that is the operator, and Rayls' docs say of its view keys: ["It can read but can't spend."](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) I started the operator's own services on the same demo network and let them read the same Hub.

| What the trade left behind | Bank B | Network operator |
|---|---|---|
| Bank A received 5,000,000.00 from the cash issuer | not found | sender, receiver and amount |
| Bank A pays 98,500.00, Bank B delivers 100.00 bonds | its own trade | both legs, linked by one swap ID |
| Bank A has 4,901,500.00 left | not found | listed as Bank A's balance |
| Bank B's 1,900.00 bonds, kept in a token on its own chain | its own holding | not found, only the 100.00 that crossed the Hub |

*Demo network, 22 December 2026, three runs. Read from the operator service's database. The last row is the split-first case.*

So the trade is hidden from the other members and open to the operator, and what never leaves a bank's own chain does not reach the operator either. For the exact scope of view keys in a real deployment, check docs.rayls.com.

### In Rayls' Enygma DvP code, the circuit insists on the split

[Enygma DvP](https://github.com/raylsnetwork/enygma/tree/a2f3930b574609e384463b1510ef6755fcc4de03/enygma_dvp) in Rayls' public repository shields the bond as well as the cash. The circuit accepts a note only if it equals the traded amount, and my attempt to pay from the full note failed with "constraint #5146 is not satisfied". After a private split the trade settled, Bank B's keys opened 98,500.00 and none of the other encrypted notes, and 4,901,500.00 appeared in no transaction.

One detail to plan for: the code's README says ["Moving assets into or out of a vault is public"](https://github.com/raylsnetwork/enygma/blob/a2f3930b574609e384463b1510ef6755fcc4de03/enygma_dvp/README.md). If Bank A deposits 5,000,000.00 in public just before the trade, Bank B can subtract. In a second version of this case Bank A received its cash as a shielded payment instead, and no public deposit pointed to it.

## A checklist two banks can use

1. Bring the position onto the ledger privately, or well before the trade. A public mint or deposit of the full amount gives the starting number away.
2. Split off the exact amount as a separate step, before the counterparty is involved.
3. Offer, lock or share only that piece, and settle both legs atomically.
4. Agree in advance who may see more, such as the issuer or the network operator.
5. Before going live, look for your remaining balance from the other bank's seat, and check that the operator can still see what it needs. The scripts in this folder do both for the demo network.

## What the other bank still learns

Both banks know the price, the quantity and who they traded with, as they must. Bank B also learns that Bank A had at least 98,500.00.

Some third parties see more by design: the two token issuers in my Canton test, and the operator on a Rayls Private Network. Rayls' docs also give a sizing rule: ["If participants must not learn each other's activity, plan for at least four participants in the network."](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) For the public-chain version they put it this way: ["Enygma Public shields payments from the public, not from the auditor"](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan).

## Which one fits

Canton suits institutions that accept Daml and want need-to-know data by default. Rayls suits a bank that wants to stay on Solidity and EVM tools: internal balances stay on the bank's own chain, and the payment side of a DvP is hidden from the other members. Rayls says of its DvP: ["It already settles trades between institutions on Rayls Private Networks."](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) Enygma Public, the version for the Rayls Public Chain, is a testnet pilot.

Ask every vendor which curve its zero-knowledge proofs use. BN254 is a common one, and on 6 December 2026 two Ethereum Foundation researchers wrote: ["BN254 should now be treated as insecure, including against classical, non-quantum attackers."](https://blog.ethereum.org/2026/12/06/bn254-security-warning) Rayls answered in public the next day: Enygma's proofs currently run on BN254, Rayls is moving them off it, and [an update will come in early 2027](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan). My test shows who can read which number, and not how strong a proof is.

Other projects, going by their docs only; I did not run these. [Paladin's atomic swap tutorial](https://lf-decentralized-trust-labs.github.io/paladin/head/tutorials/atomic-swap) for EVM chains has one investor lock 100 of its 1,000 asset tokens before the swap. ERC-7984 tokens keep balances encrypted, and [Dfns shows a two-party swap](https://docs.dfns.co/solutions/confidential-swap) of them on the Sepolia testnet. Solana's docs compare three privacy options and say: ["None of the three settles through the DvP program with hidden amounts."](https://solana.com/developers/docs/defi/confidential-settlement)

## Limits

- These are test networks on single CI machines. The Rayls stack is the CLI's demo network with one public development key for the token wallets of all members, so the banks are told apart by their chains, their relayers' keys and their databases. The five Canton nodes ran in one process.
- "Could not read" means: not in the bank's node, not with its keys, not in its database, and not in plain numbers in shared data. On the Rayls Private Network, "with its keys" means what Bank B's own relayer had decrypted and stored, plus the commitment check. I did not try to break any cryptography, and I did not study timing or traffic patterns.
- One kind of bond, one kind of cash token and one trade size. The Besu tokens and the Daml contract are minimal test contracts, not audited.
- On the Rayls Private Network only the pairing of an Enygma cash token with an ERC-1155 bond was run.

## Run it yourself

![A rendering of run logs from this folder (real output, shortened; not a screen capture)](images/run.gif)

Two workflows hold the whole test: [`settle-without-balances.yml`](../.github/workflows/settle-without-balances.yml) (Besu, Canton, Enygma DvP code, about 10 minutes) and [`settle-without-balances-rayls.yml`](../.github/workflows/settle-without-balances-rayls.yml) (Rayls Private Network, about 25 minutes). Fork the repository and start them from the Actions tab, or run [`run.sh`](run.sh) and [`rayls/run_private_network.sh`](rayls/run_private_network.sh) on a Linux machine with Docker. To check my results without rerunning anything, `python3 recheck.py` recounts them from the saved Canton logs and the saved Hub transactions in a few seconds; it does not use the summaries the experiment wrote, except for the rows saved from the operator's database ([`recheck.py`](recheck.py)).

| Run | Machine | What | Result, or who looked |
|---|---|---|---|
| [51049750701](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51049750701) | x64 | Besu 26.12.1, Canton 3.6.3, Enygma DvP | [data](data/run-2026-12-22T115628Z-x86_64.json), [log](runs/2026-12-22T115628Z-x86_64.log) |
| [51059852753](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51059852753) | ARM64 | the same versions | [data](data/run-2026-12-22T124738Z-aarch64.json), [log](runs/2026-12-22T124738Z-aarch64.log) |
| [51059876059](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51059876059) | x64 | Besu 26.11.3 | [data](data/run-2026-12-22T124941Z-x86_64.json), [log](runs/2026-12-22T124941Z-x86_64.log) |
| [51058100704](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51058100704) ([reading](runs/20261222T125323Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261222T125323Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz)), [51075609351](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51075609351) ([reading](runs/20261222T143408Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261222T143408Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz)) | ARM64 | Rayls Private Network | the two banks and the fourth member |
| [51065657427](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51065657427) ([reading](runs/20261222T133401Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T133401Z-X64-rayls-private-network/hub-transactions.jsonl.gz)), [51065819548](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51065819548) ([reading](runs/20261222T133407Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T133407Z-X64-rayls-private-network/hub-transactions.jsonl.gz)), [51075501582](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51075501582) ([reading](runs/20261222T142151Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T142151Z-X64-rayls-private-network/hub-transactions.jsonl.gz)) | x64 | Rayls Private Network | the two banks and the fourth member |
| [51083974284](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51083974284) ([reading](runs/20261222T150406Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T150406Z-X64-rayls-private-network/hub-transactions.jsonl.gz)), [51090552008](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51090552008) ([reading](runs/20261222T153046Z-X64-rayls-private-network/look.log), [Hub](runs/20261222T153046Z-X64-rayls-private-network/hub-transactions.jsonl.gz)) | x64 | Rayls Private Network | plus the network operator |
| [51084133496](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/51084133496) ([reading](runs/20261222T150200Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261222T150200Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz)) | ARM64 | Rayls Private Network | plus the network operator |

Enygma code: commit [a2f3930](https://github.com/raylsnetwork/enygma/commit/a2f3930b574609e384463b1510ef6755fcc4de03) of 5 December 2026. The Rayls container image digests are saved next to each reading. Keys are generated for each run or are public development keys, and nothing here touches a public chain. The Rayls script waits until all four members have agreed their pairwise keys; some of my starts stopped before the trade finished, for example on image download limits or before those keys were in place. Those gave no reading and stay visible in the Actions history.

## Sources

Read on 21 and 22 December 2026.

- Rayls docs: [DvP on Private Networks](https://docs.rayls.com/docs/delivery-vs-payment-on-rayls-private-networks?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Private DvP with Enygma](https://docs.rayls.com/docs/enygma-private-dvp?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Enygma privacy and auditing](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Privacy in a Private Network](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- Rayls blog: [Enygma DvP on testnet](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) (27 November 2026, editor's note of 7 December), [AMA recap on quantum and BN254](https://www.rayls.com/blog/quantum-ai-privacy-ama-recap?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) (11 December 2026)
- Rayls code: [enygma](https://github.com/raylsnetwork/enygma), [rayls-sovereign-contracts](https://github.com/raylsnetwork/rayls-sovereign-contracts), [rayls-sovereign-cli](https://github.com/raylsnetwork/rayls-sovereign-cli)
- Canton docs: [privacy differences](https://docs.canton.network/appdev/modules/m2-privacy-differences), [CIP-0056 token standard](https://docs.canton.network/overview/reference/cip-0056)
- Ethereum Foundation blog, [A security warning about the BN254 curve](https://blog.ethereum.org/2026/12/06/bn254-security-warning), Justin Drake and Antonio Sanso, 6 December 2026
- [Paladin atomic swap](https://lf-decentralized-trust-labs.github.io/paladin/head/tutorials/atomic-swap), [Dfns confidential swap](https://docs.dfns.co/solutions/confidential-swap), [Solana confidential settlement](https://solana.com/developers/docs/defi/confidential-settlement)
- My earlier tests: [Canton vs Ethereum](../2026-12-canton-vs-ethereum/) (15 December 2026), [auditor access](../2026-12-auditor-access/) (8 December 2026)

*Not investment advice. Written by hansonhan, a Rayls The Rail community contributor.*
