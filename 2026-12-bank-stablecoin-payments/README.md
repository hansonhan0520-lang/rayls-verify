[中文版](README_ZH.md)

# Which blockchains are best for stablecoin payments between banks?

Ethereum fits best when banks want a bank-issued stablecoin that other institutions can already hold, such as EURCV or EURqi, while Arc, Tempo and the Rayls Public Chain suit public payments that should be final as soon as they are in a block, with fees in a dollar stablecoin. If the amount has to stay private, look at Canton or a Rayls Private Network and check how it is set up, because the set-up decides who can read a payment: in my local tests the coin's issuer was the only outside bank that could on Canton, and on the Rayls Private Network no outside bank could, only the network operator.

*I wrote this for The Rail, the Rayls community program, where members earn points for their work. How I tested, the code and the raw logs are all in this folder.*

![Three local networks, 12 payments between four banks: the outside banks read 24 of 24 payments on a shared EVM ledger, 6 of 24 on Canton (all by the issuing bank) and 0 of 24 on a Rayls Private Network](images/cover-en.png)

Many comparisons stop at "public" or "private". I wanted a count. On 28 December 2026 I let four test banks pay each other 12 times on three local networks and then asked each bank which payments between the *other* banks it could read. Every payment has two banks outside it, so there are 24 chances to look:

- One shared EVM ledger: read 24 times out of 24.
- Canton: 6 out of 24, all by the bank that issues the coin.
- Rayls Private Network: 0 out of 24. The network operator could read all 12 payments, by design.

## Which network fits which need

| Network | Choose it when | Where banks use it now | Who can read a payment | Newest block already final? (my readings) | Fee paid in |
|---|---|---|---|---|---|
| **Ethereum** | the coin should be bank-issued and widely accepted | [EURCV](https://www.sgforge.com/product/coinvertible/) from Societe Generale-FORGE; [EURqi](https://qivalis.eu/press/news/qivalis-begins-phased-rollout-of-its-euro-denominated-e-money-token), owned by 37 banks, for selected partners since 8 December | anyone | 0 of 202; 15.8 minutes behind (median) | ETH |
| **Solana** | you settle with Visa in USDC | [Cross River Bank and Lead Bank](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-launches-stablecoin-settlement-in-the-united-states.html) have settled with Visa this way since December 2025 | anyone | 1 of 202; 0.2 seconds behind (median) | SOL |
| **Arc** | you want USDC for the payment and the fee | [in Visa's settlement pilot since April](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html); mainnet [since 16 September](https://www.circle.com/pressroom/circle-launches-arc-mainnet-an-economic-operating-system-for-the-internet) | anyone; the private option [is on a developer network](https://docs.arc.io/arc/concepts/opt-in-privacy) | 196 of 202; otherwise at most 2 blocks behind | [USDC](https://docs.arc.io/arc/concepts/stablecoin-native-model) |
| **Tempo** | you want to choose the fee stablecoin | [in the same Visa pilot](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html) | anyone; private [Zones](https://tempo.com/docs/zones) are in beta | 202 of 202 | [a USD stablecoin](https://tempo.com/docs/concepts/fees) |
| **Canton** | amounts must stay private and your team can work in Daml | [Lloyds](https://www.lloydsbankinggroup.com/media/press-releases/2026/lloyds-banking-group/lloyds-and-visa-test-round-the-clock-cross-border-settlement-using-stablecoins.html) used its own Canton node in a live settlement test with Visa | the two banks and the issuer (my test; I did not test the network operator) | not measured | not compared |
| **Rayls Private Network** | amounts must stay private and your team works in Solidity | by [Rayls' own docs](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), its payment layer Enygma Sovereign is in production; I tested the demo network | the two banks and the network operator (my test) | not measured | not compared |
| **Rayls Public Chain** | you want a public EVM chain with a dollar fee | [BRL1.p](https://docs.rayls.com/docs/get-brl1p?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), a bridged Brazilian real stablecoin, is live there; that is public use, not bank-to-bank | anyone; shielded payments (Enygma Public) are a testnet pilot | 202 of 202 | [USDr](https://docs.rayls.com/docs/public-chain-tokenomics?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) |

*As of 28 December 2026. "Anyone" describes an ordinary transfer; I did not test the private options of public chains. Solana, Arc, Tempo and Canton appear here because banks or Visa use them, not because I ran payments on their public networks. Settling with Visa or inside one group is close to a payment between two banks, but it is not the same thing. U.S. Bank's [USBDC pilot on Stellar](https://www.usbank.com/about-us-bank/news-and-stories/article-library/us-bank-launches-usbdc-stablecoin.html), for example, moved money between its own entities.*

## One payment day between four banks

Bank D issues a test dollar and pays every bank an opening balance. Then every bank pays every other bank once: 12 payments, 29,391,335.60 in total. No two amounts are equal, so finding an amount identifies the payment ([`plan.json`](plan.json)). Afterwards I sat in each bank's seat and searched everything that bank has, meaning its own node, its own database and whatever all members share.

Three roles are worth keeping apart in the table. The *other banks* are A, B and C whenever they are not part of a payment. The *issuer* is bank D, which created the coin. The *network operator* runs the part of the network that all members share.

| Local test networks, 28 December 2026 | Shared Besu ledger | Canton 3.6.3 | Rayls Private Network |
|---|---|---|---|
| Set-up | one chain, four validators, an ERC-20 coin | one node per bank, my own small Daml contract | four members started with the Rayls CLI, an Enygma coin |
| Payments between other banks, read by banks A, B and C | 18 of 18 | 0 of 18 | 0 of 18 |
| The same for bank D, the issuer | 6 of 6 | 6 of 6 | 0 of 6 |
| Closing balances of the other banks | read with one `balanceOf` call each | read by bank D only | not found |
| Payments the network operator could read | no such role | not tested | 12 of 12, with payer, payee and amount |
| Control: a bank finds its own payments | 24 of 24 | 24 of 24 | 24 of 24 |
| Runs, same answers each time | 3 | 3 | 3 |

*What was run: open-source or demo software on GitHub Actions machines, x64 and ARM64. What was not run: any bank's production system. The Rayls column tests a Private Network, which joins several institutions over a shared Hub, and not Rayls Sovereign on its own.*

![Who can read a payment between two other banks: other banks, issuing bank and network operator on three setups](images/matrix-en.png)

### On my shared Besu ledger, joining means reading

The Besu chain admits only the four banks. That keeps strangers out and changes nothing among members, because each bank's node holds the whole ledger. When the day was over, bank C could list every payment between A and B and read what each had left, 9,350,420.60 and 11,759,744.60. That is a competitor's liquidity position, updated with every block.

### On Canton, the issuer sees what the others do not

Canton's docs state the rule: ["Transaction content is only visible to authorized parties (signatories, observers, controllers)."](https://docs.canton.network/overview/learn/privacy-model) The nodes of banks A, B and C received their own payments and nothing about the rest. Bank D's node received everything, because in my contract the issuer signs every holding. By the rule above, a contract with other signatories would show the payments to other parties, so read this row as a result for my contract and not for every coin on Canton. With a separate e-money institution as issuer that may be exactly what you want. If the issuer is one of the competing banks, the others should know it before they sign.

### On a Rayls Private Network, the operator sees what the banks do not

Here each bank has its own EVM chain, and a payment crosses a shared Hub as an Enygma transfer. I read every transaction and log on that Hub (552 transactions and 10,013 logs in the first run). None of the 12 amounts is there. The 40,000,000.00 that bank D issued is, in plain numbers, and the docs say so: ["Mints and burns are public."](https://docs.rayls.com/docs/how-enygma-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) Once issued, the coin moves without its issuer looking on, which is the main difference from my Canton set-up.

Something does remain visible. For every private transfer I could tell which bank had sent it, and when. The receiver did not stand out, because each transfer carries one encrypted message for every one of the four members. [Rayls' privacy page](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) gives the matching advice: plan as if the timing and the number of your payments are known inside the network, while content and receiver are not.

A compliance officer will ask who can still check. The operator can: its services listed all 12 payments with payer, payee and amount. Of the key it uses the docs say, ["It can read but can't spend."](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)

## The same openness, seen on a real bank-issued stablecoin

My Besu chain is a lab, so I also looked at EURCV, the euro stablecoin of Societe Generale-FORGE, on Ethereum mainnet. In the week of 21 to 27 December 2026 its public record shows 3,849 transfers between holders, 129.3 million EURCV in all. For each of the 377 addresses that moved EURCV I added up what came in and what went out, then compared the result with the token's own balance record at both ends of the week. All 377 matched ([script](eurcv_positions.py), [data](data/eurcv-positions-2026-12-21_2026-12-28.json)).

An address is not a name, and I did not try to attach any. But a bank you have paid once knows your address. As long as you keep using that address, it can follow your position to the cent. For a coin meant to circulate widely that openness has a good side too: anyone can check the supply.

## When can the receiving bank treat the money as final?

On 28 December 2026, in two sessions of 25 minutes (starting 03:58 and 04:25 UTC), I asked six public networks for their newest block and their final block, every 15 seconds. Base is an Ethereum layer 2 and also [in Visa's pilot](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html).

| Chain | Newest block was already final | How far the final block was behind |
|---|---|---|
| Rayls Public Chain | 202 of 202 | 0 blocks |
| Tempo | 202 of 202 | 0 blocks |
| Arc | 196 of 202 | at most 2 blocks, 1 second |
| Solana | 1 of 202 | 0.2 seconds (median), 0.4 at most |
| Ethereum | 0 of 202 | 15.8 minutes (median), 12.6 to 19.0 |
| Base | 0 of 202 | 17.4 minutes (median), 14.0 to 20.7 |

This is the gap between "newest" and "final" that a bank's payment system would see over a public RPC on a normal day. (On Solana I compared the "processed" and the "finalized" slot.) It says nothing about how consensus behaves when a network splits or slows down. The Ethereum figure fits ethereum.org: ["It takes about 15 minutes for an Ethereum block to finalize."](https://ethereum.org/en/roadmap/single-slot-finality/) [Arc's docs](https://docs.arc.io/arc/concepts/deterministic-finality) describe only two states, unconfirmed and final. I therefore read its few late answers as a public node that had not caught up yet, which is my inference. Final on the ledger is also not the same as final in law; the contract between the banks has to say which event counts.

## Where Rayls fits

[Rayls](https://www.rayls.com/?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) covers both halves of the answer with separate products, and it helps to keep them apart.

- **Rayls Sovereign** is the EVM chain of one institution. XP launched its dollar stablecoin [USDXP on Rayls Sovereign](https://www.rayls.com/blog/xp-launches-usdxp-stablecoin-on-rayls-infrastructure?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) in March 2026. That is a product for XP's own clients, so it shows the ledger in use and not bank-to-bank payments.
- **A Rayls Private Network** connects the chains of several institutions through a Hub. Payments between them use Enygma Sovereign, the part I tested above.
- **The Rayls Public Chain** is for coins that should circulate in public. Its fee token is USDr, a dollar stablecoin, so a bank does not have to hold a volatile coin to pay fees. Enygma Public, the shielded option there, is a testnet pilot, and Rayls sums it up like this: ["Enygma Public shields payments from the public, not from the auditor."](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)

One point belongs in any vendor review. On 6 December 2026 two Ethereum Foundation researchers wrote: ["BN254 should now be treated as insecure, including against classical, non-quantum attackers."](https://blog.ethereum.org/2026/12/06/bn254-security-warning) Many zero-knowledge systems use that curve. Rayls [answered the next day](https://www.rayls.com/blog/rayls-enygma-dvp-testnet?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) that Enygma's proofs run on it today, that it is moving them off, and that an update will follow in early 2027. My test shows who can read an amount. It does not measure how strong a proof is.

## Questions to settle before you pick a chain

**Whose coin is it, and can the receiver turn it back into money at par?** [Qivalis](https://qivalis.eu/trust-center/redemption-policy), for example, says the law gives EURqi holders a claim to redeem at par whenever they want. Without a right like that, the choice of chain hardly matters.

**Who may read a payment?** Name the other banks, the issuer, the operator and the supervisor, and write yes or no next to each. Then test it from every seat, as above, before real money moves.

**How much cash has to be ready?** Making my 12 payments one after another took 11,361,226.35 of ready cash across the four banks. Paying only the net amounts at the end of the day would have taken 5,344,334.70. The amounts are invented, but the lesson is general: a faster chain shortens the wait and does not shrink the first number. Netting does, and it needs an agreement between the banks more than it needs a blockchain.

## Limits

- Small test networks on single CI machines. All four Canton nodes ran in one process with a private synchronizer. The Rayls stack is the CLI's demo network, where one public development key holds the wallets of all members, so the banks are told apart by their chains, their relayers' keys and their databases.
- "Could not read" means the amount was not in the bank's node, its database or the shared data, neither in plain numbers nor in anything its own relayer had decrypted. I did not try to break cryptography, and I did not study what a patient observer could infer from timing.
- My Daml contract and my ERC-20 are minimal and unaudited. Another Canton token design may show the issuer less or more.
- I compared neither fees nor throughput. The finality readings cover one day; [an earlier reading](../2026-12-canton-vs-ethereum/) of 15 December gave the same picture for Ethereum and the Rayls Public Chain.

## Run it yourself

![A rendering of run logs from this folder (real output, shortened; not a screen capture)](images/run.gif)

Fork the repository and start the three workflows from the Actions tab: [`bank-stablecoin-payments.yml`](../.github/workflows/bank-stablecoin-payments.yml) (Besu and Canton, about 5 minutes), [`bank-stablecoin-payments-rayls.yml`](../.github/workflows/bank-stablecoin-payments-rayls.yml) (Rayls Private Network, about 30 minutes) and [`bank-stablecoin-payments-public.yml`](../.github/workflows/bank-stablecoin-payments-public.yml) (the read-only checks on public chains). `python3 recheck.py` recounts every number in this article from the saved raw files.

| Run | Machine | What | Data and log |
| --- | --- | --- | --- |
| [52220624895](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52220624895) | x64 | Besu 26.12.1, Canton 3.6.3 | [data](data/run-2026-12-28T040013Z-x86_64.json), [log](runs/2026-12-28T040013Z-x86_64.log) |
| [52221212459](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52221212459) | ARM64 | Besu 26.12.1, Canton 3.6.3 | [data](data/run-2026-12-28T040513Z-aarch64.json), [log](runs/2026-12-28T040513Z-aarch64.log) |
| [52221215820](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52221215820) | x64 | Besu 26.11.3, Canton 3.6.3 | [data](data/run-2026-12-28T040526Z-x86_64.json), [log](runs/2026-12-28T040526Z-x86_64.log) |
| [52219764119](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52219764119) | ARM64 | Rayls Private Network, with the operator's view | [reading](runs/20261228T041738Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261228T041738Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz) |
| [52224587706](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52224587706) | ARM64 | Rayls Private Network, with the operator's view | [reading](runs/20261228T045431Z-ARM64-rayls-private-network/look.log), [Hub](runs/20261228T045431Z-ARM64-rayls-private-network/hub-transactions.jsonl.gz) |
| [52224591085](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52224591085) | x64 | Rayls Private Network, with the operator's view | [reading](runs/20261228T045533Z-X64-rayls-private-network/look.log), [Hub](runs/20261228T045533Z-X64-rayls-private-network/hub-transactions.jsonl.gz) |
| [52223838582](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52223838582) | x64 | EURCV on Ethereum mainnet | [data](data/eurcv-positions-2026-12-21_2026-12-28.json) |
| [52220626830](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52220626830) | x64 | Finality reading, six public chains | [data](data/finality-2026-12-28T035800Z-x86_64.json), [log](runs/finality-2026-12-28T035800Z-x86_64.log) |
| [52223986109](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/52223986109) | x64 | Finality reading, six public chains | [data](data/finality-2026-12-28T042517Z-x86_64.json), [log](runs/finality-2026-12-28T042517Z-x86_64.log) |

The digests of the Rayls container images are saved next to each reading. Keys are made for each run or are public development keys, and nothing here writes to a public chain. The Rayls script waits until every pair of members has agreed a key; not every start of mine got through that step, and a fresh start worked.

## Sources

Read on 28 December 2026.

- Bank and issuer pages: [Societe Generale-FORGE, CoinVertible](https://www.sgforge.com/product/coinvertible/); [Qivalis, EURqi rollout](https://qivalis.eu/press/news/qivalis-begins-phased-rollout-of-its-euro-denominated-e-money-token) (8 December 2026); [Lloyds and Visa test](https://www.lloydsbankinggroup.com/media/press-releases/2026/lloyds-banking-group/lloyds-and-visa-test-round-the-clock-cross-border-settlement-using-stablecoins.html) (30 September 2026); [U.S. Bank, USBDC](https://www.usbank.com/about-us-bank/news-and-stories/article-library/us-bank-launches-usbdc-stablecoin.html) (9 September 2026)
- Visa: [USDC settlement in the United States](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-launches-stablecoin-settlement-in-the-united-states.html) (December 2025); [five more blockchains](https://corporate.visa.com/en/sites/visa-perspectives/newsroom/visa-expands-stablecoin-settlement-adds-five-blockchains.html) (29 April 2026)
- Rayls docs: [Privacy in a Private Network](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [How Enygma works](https://docs.rayls.com/docs/how-enygma-works?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Who sees what](https://docs.rayls.com/docs/enygma-privacy-and-auditing?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Enygma Sovereign](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Public Chain tokenomics](https://docs.rayls.com/docs/public-chain-tokenomics?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- Canton docs: [Privacy model](https://docs.canton.network/overview/learn/privacy-model). Arc docs: [finality](https://docs.arc.io/arc/concepts/deterministic-finality), [Privacy Sector](https://docs.arc.io/arc/concepts/opt-in-privacy). Tempo docs: [finality](https://tempo.com/docs/concepts/blockspace/finality), [fees](https://tempo.com/docs/concepts/fees), [Zones](https://tempo.com/docs/zones). Circle: [Arc mainnet](https://www.circle.com/pressroom/circle-launches-arc-mainnet-an-economic-operating-system-for-the-internet)
- Ethereum: [single slot finality](https://ethereum.org/en/roadmap/single-slot-finality/); Ethereum Foundation blog, [A security warning about the BN254 curve](https://blog.ethereum.org/2026/12/06/bn254-security-warning) (6 December 2026)
- My earlier tests: [settling without revealing balances](../2026-12-settle-without-balances/), [Canton vs Ethereum](../2026-12-canton-vs-ethereum/), [auditor access](../2026-12-auditor-access/)

*Not investment advice. Written by hansonhan, a Rayls The Rail community contributor.*
