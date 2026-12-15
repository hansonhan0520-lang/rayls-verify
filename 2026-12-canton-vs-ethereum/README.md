[中文版](README_ZH.md)

# Canton vs Ethereum for banks: which is better?

For trades between banks that must stay confidential, Canton is the better fit: when I ran the same bond-for-cash trade on both on 15 December 2026, another bank on the Canton network received nothing and each issuer saw only its own leg, while on Ethereum any node could read both legs and even the buyer's failed first attempt. Ethereum is the better fit when a bank wants its token to reach public markets, and some banks use both: Société Générale's SG-FORGE issued its EURCV stablecoin on Ethereum in April 2023 and is bringing it to Canton for repo and collateral between institutions, announced in May 2026.

![One DvP trade on Canton and on Ethereum: who sees it, and when it is final](images/cover-en.png)

Both platforms settled both legs or neither. The other difference a bank will feel is finality: in my live reads, Ethereum mainnet's finalized block trailed the newest block by 13.4 to 15.6 minutes, while Canton's documentation says ["Finality is deterministic after confirmation"](https://docs.canton.network/appdev/modules/m2-network-architecture).

## Which one fits which need

| What the bank needs | Better fit | Why |
|---|---|---|
| Trade with other institutions without showing the trade to the rest of the network | Canton | In my test another bank's node got 0 transactions. Canton's docs: ["Canton default: Everything private. Visibility requires explicit declaration."](https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs) |
| Issue a token that any wallet, exchange or DeFi app can hold | Ethereum | That is the route EURCV took in 2023 ([Cointelegraph, 20 Apr 2023](https://cointelegraph.com/news/societe-generale-launches-euro-pegged-stablecoin-on-ethereum)) |
| Settlement that is final once confirmed, without a 15-minute wait | Canton, or an EVM chain with deterministic finality | Ethereum takes ["about 15 minutes"](https://ethereum.org/en/roadmap/single-slot-finality/) (ethereum.org); 13.4 to 15.6 minutes in my reads |
| Reuse Solidity contracts, EVM tools and EVM developers | Ethereum, or a permissioned EVM network | Canton contracts are written in Daml, a different language |
| Both legs settle, or neither | Either | Both passed in my test |

Big market infrastructure already mixes the two models. DTCC launched its Tokenization Service on 28 October 2026, and its press release says ["The service is currently integrated with the Canton Network and DTCC's private Besu network, with additional blockchain networks to be added in 2027."](https://www.tradeweb.com/newsroom/media-center/in-the-news/dtcc-tokenization-service-goes-live-marking-major-milestone-in-the-adoption-of-digital-assets/) Besu is an Ethereum client, so in that case the EVM side runs as a private network, not on public Ethereum.

## What I tested

I ran one delivery-versus-payment (DvP) trade, 100.00 units of a bond for 98,500.00 in cash, on both platforms. Five institutions take part: a seller, a buyer, a registrar that issues the bond, a cash bank that issues the cash token, and another bank that is on the network but not in the trade. The buyer first tries to pay 98,000.00, which must fail, then pays 98,500.00.

On Canton 3.6.3 (the open-source release), each institution runs its own participant node on one synchronizer, and the trade uses the `Iou` and `Swap` contract templates that ship with Canton. On Ethereum, a geth dev chain runs one small ERC-20 token per asset and a DvP contract that moves both tokens in one transaction ([Vyper source](contracts/)). Then I asked each Canton node, and any Ethereum RPC reader, what it could see.

I ran it three times on GitHub Actions: on x64 and ARM64 machines, with geth 1.16.3 and 1.17.1. All three gave the same table.

| Check (15 Dec 2026, 3 runs) | Canton 3.6.3 | Ethereum (geth dev chain) |
|---|---|---|
| Another bank on the network sees the trade | No. Its node received 0 transactions and holds 0 contracts | Yes. Any node reads both token transfers and the offer terms |
| The cash bank sees the bond leg | No. Its view of the trade is the USD transfer only | Yes |
| The registrar sees the cash leg | No. Its view is the BOND transfer only | Yes |
| Others see the failed attempt | No. It was rejected on the buyer's own node (`DAML_FAILURE`); not even the seller's node received it | Yes. A failed transaction from the buyer, with the function it called |
| Both legs settle, or neither | Yes | Yes |

![Who sees one DvP trade: Canton vs Ethereum](images/matrix-en.png)

On Canton, the seller's and buyer's nodes received the full transaction: the accepted swap, both transfers, the new bond owned by the buyer and the new cash owned by the seller. The registrar's node received the same transaction ID but only the bond transfer, and the cash bank's node only the cash transfer. The fifth bank's node received nothing at all. Holdings after the failed attempt were unchanged on both platforms.

One step Canton needed that Ethereum did not: before the trade, the seller had to share the bond with the buyer (the `Share` choice on the `Iou`). In my first try without it, the buyer's node could not see the bond and the trade failed with `CONTRACT_NOT_FOUND`. That is the "explicit declaration" from Canton's docs in practice. On Ethereum, everything is readable by default.

![A rendering of the run log (real output, not a screen capture)](images/run.gif)

### Finality, read live

In the same runs I read the newest and the finalized block from public RPC endpoints 8 times per run between 15:32 and 15:34 UTC. On Ethereum mainnet the finalized block trailed the newest by 67 to 78 blocks, which is 804 to 936 seconds (13.4 to 15.6 minutes). That matches ethereum.org: ["It takes about 15 minutes for an Ethereum block to finalize."](https://ethereum.org/en/roadmap/single-slot-finality/) In my longer check in October it was 12.6 to 19.2 minutes ([harness](https://github.com/hansonhan0520-lang/enygma-bench)). I did not time Canton finality on the public Global Synchronizer; the docs line is quoted above.

## Where Rayls fits

[Rayls](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) takes the EVM route to the same goal. Rayls Sovereign is ["a sovereign EVM-compatible chain operated by a single institution"](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), so a bank's own activity stays on its own ledger, much like a Canton participant node that stores only its own parties' contracts. Private transfers between institutions use Enygma Sovereign, which the docs describe ["as it runs in production today"](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan). It "is not available on the Rayls Public Chain", and its network operator and supervisor "can read every Enygma transfer and can freeze a token for a participant". The [privacy page](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) says what other members learn: "Assume the other members can see when you send and how often, but not what or to whom."

On the public side, the Rayls Public Chain is an EVM chain. In all 24 of my reads (8 per run, 3 runs), its finalized block was the newest block. Enygma Public, a testnet pilot, adds shielded payments there, and Rayls' summary is ["Enygma Public shields payments from the public, not from the auditor"](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan).

So against Canton, Rayls keeps Solidity and EVM tools, and on its public chain the newest block was already final in my reads, while Canton gives each issuer its own leg of one atomic trade out of the box. I did not run a DvP on Rayls, so this test does not show what a Rayls registrar would see of the cash leg; for that, check docs.rayls.com.

## What Canton costs you

Canton's privacy has its own trust points. Its docs say ["Your hosting validator sees all your party's data"](https://docs.canton.network/appdev/modules/m2-privacy-differences) and compare that choice to picking a bank or custodian. The synchronizer that orders transactions sees ["only encrypted messages"](https://docs.canton.network/overview/learn/privacy-model) by design, according to the privacy model page. Contracts are written in Daml, and there is no global RPC to read the whole ledger, which is the point but also means a new toolchain. Ethereum's costs are the mirror image: state is public, and on mainnet a pending transaction ["enters the mempool (visible to everyone)"](https://docs.canton.network/overview/understand/the-problem) before it is included.

## Limits

- These are test networks on CI machines, not bank deployments. All five Canton nodes ran in one process with a private synchronizer (one sequencer, one mediator), not the Global Synchronizer. Each node keeps its own store, but I did not test separation across physical hosts, and I did not inspect what the synchronizer stored.
- The Ethereum side was a dev chain, not mainnet. Who can read a transaction does not depend on that; finality does, which is why I read finality from mainnet.
- One trade, one pair of templates, three runs on one day. My DvP contract is a minimal test contract, not audited. Token standards used by banks (for example allowlisted tokens) can limit who may hold a token, but the transfers they emit are still public on Ethereum.
- Privacy options on the EVM side, such as a private Besu network or a privacy layer, change the Ethereum column. I tested two of them earlier: [a private EVM, shared chain vs a ledger per bank](../2026-12-private-evm/) and [auditor access](../2026-12-auditor-access/).

## Run it yourself

The folder holds everything: [`canton/`](canton/) (topology and the trade script), [`contracts/`](contracts/) (Vyper tokens and DvP, with compiled output), [`eth_dvp.py`](eth_dvp.py), [`experiment.py`](experiment.py), [`run.sh`](run.sh), and the workflow [`canton-vs-ethereum.yml`](../.github/workflows/canton-vs-ethereum.yml). It needs Java 21, Python 3.12 with `web3` and `vyper`, the Canton open-source release and a geth binary.

```
CANTON_HOME=/path/to/canton-open-source-3.6.3 GETH=/path/to/geth ./run.sh
```

Each run writes `data/run-<time>-<machine>.json` and `runs/<time>-<machine>.log`, plus the raw Canton and geth logs. The three runs behind this article:

| Run | Machine | geth | Data |
|---|---|---|---|
| [49576605949](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/49576605949) | x64 | 1.16.3 | [run-2026-12-15T153146Z-x86_64.json](data/run-2026-12-15T153146Z-x86_64.json) |
| [49576589481](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/49576589481) | ARM64 | 1.17.1 | [run-2026-12-15T153152Z-aarch64.json](data/run-2026-12-15T153152Z-aarch64.json) |
| [49576643116](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/49576643116) | x64 | 1.17.1 | [run-2026-12-15T153215Z-x86_64.json](data/run-2026-12-15T153215Z-x86_64.json) |

The images are drawn from those files by [`images/make_images.py`](images/make_images.py), which stops if the runs disagree. The run uses no keys and no accounts outside the test chains; the only outside reads are public RPC calls for finality.

## Sources

All read on 15 December 2026.

- Canton docs: [Canton for blockchain developers](https://docs.canton.network/appdev/modules/m2-canton-for-ethereum-devs), [network architecture](https://docs.canton.network/appdev/modules/m2-network-architecture), [privacy differences](https://docs.canton.network/appdev/modules/m2-privacy-differences), [privacy model](https://docs.canton.network/overview/learn/privacy-model), [the problem](https://docs.canton.network/overview/understand/the-problem)
- Canton 3.6.3 open-source release: [github.com/digital-asset/canton](https://github.com/digital-asset/canton/releases/tag/v3.6.3)
- ethereum.org, [Single slot finality](https://ethereum.org/en/roadmap/single-slot-finality/)
- DTCC press release, 28 Oct 2026, [via Tradeweb](https://www.tradeweb.com/newsroom/media-center/in-the-news/dtcc-tokenization-service-goes-live-marking-major-milestone-in-the-adoption-of-digital-assets/)
- SG-FORGE, [CoinVertible to Canton](https://www.sgforge.com/sg-tokenized-finance-and-bring-coinvertible-to-canton/) (13 May 2026); Cointelegraph, [EURCV on Ethereum](https://cointelegraph.com/news/societe-generale-launches-euro-pegged-stablecoin-on-ethereum) (20 Apr 2023)
- Rayls docs: [Rayls Sovereign](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Enygma Sovereign](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Privacy in a Private Network](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Enygma Public: who sees what](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- My earlier tests: [private EVM](../2026-12-private-evm/) (3 Dec 2026), [auditor access](../2026-12-auditor-access/) (8 Dec 2026), [Ethereum and Rayls finality](https://github.com/hansonhan0520-lang/enygma-bench) (Oct 2026)

*Not investment advice. Written by hansonhan, a Rayls The Rail community contributor.*
