# How can a company let auditors see its on-chain payments but hide them from competitors?

[中文版](README_ZH.md) · [Binance Square copy (Chinese)](https://www.binance.com/zh-CN/square/post/398017174848777) · [Quick Take on X](https://x.com/Hanson0520/status/2131667212801077613)

A company that pays suppliers on-chain can let its auditor read those payments, and keep competitors out, by putting the payments on a ledger that no competitor's node stores and giving the auditor a view of its own: a read-only login or a node on the company's own ledger, a viewer role on each payment (Canton), or an auditor key that decrypts shielded payments (Rayls Enygma Public, a testnet pilot). An allowlist on a shared chain does not do it: in my test on 8 December 2026, a competitor's node on a shared Hyperledger Besu chain read both of the company's payments in full.

*Written 8 December 2026 by hansonhan; quotes rechecked 11 December 2026. Every test below ran on throwaway networks with test keys and no real money. Nothing here is investment advice.*

![How can a company let auditors see its payments but hide them from competitors?](images/cover-en.png)

Last week I tested [what "private" means on a private EVM](../2026-12-private-evm/): on one shared permissioned chain, every member's node held every member's payments. That raises the next question a finance team asks. If competitors must not see our payments, how does the auditor see them? And does the auditor end up seeing more than the audit needs?

## The situation, and the four things to check

The company pays two suppliers: 1,250.00 to supplier 1, a payment the auditor is checking, and 800.00 to supplier 2, which is outside the audit. For every setup I asked the same four questions:

1. Does a competitor's node receive the payment at all?
2. Does the auditor see the audited payment, and only that one?
3. Can the auditor change anything, or only read?
4. When the audit ends, can the company take the access back, and does the auditor keep a copy?

## The options, and what my test showed

| Setup | Who offers it | Competitor | Auditor reads the audited payment | Auditor also reads the other payment | Auditor can change anything | After access is withdrawn |
|---|---|---|---|---|---|---|
| One shared permissioned chain, where the competitor and the auditor are members | [Hyperledger Besu](https://docs.besu-eth.org/private-networks/concepts/permissioning) | Reads both payments (tested) | Yes (tested) | Yes (tested) | Not tested: on this chain the auditor runs a validator | Nothing to withdraw: every member's node already holds a copy |
| Company's own ledger, auditor gets a read-only login | Besu [RPC authentication](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate) | HTTP 401, no login (tested) | Yes (tested) | Yes: the login opens the whole ledger (tested) | No: sending a transaction returned HTTP 401, `-40100 Unauthorized` (tested) | Login refused, and a token issued seconds before is refused too (tested) |
| Company's own ledger, auditor runs a node | Besu node allowlist | Its node got 0 peers and stayed at block 0 (tested) | Yes (tested) | Yes: the node receives the whole history (tested) | Not tested | New payments stop reaching it, but it keeps its copy of the old ones (tested) |
| Auditor listed as a viewer on each audited payment | [Canton](https://docs.canton.network/appdev/deep-dives/privacy-model) (Daml contracts) | Its node held 0 contracts; using the payment's contract id returned `CONTRACT_NOT_FOUND` (tested) | Yes (tested) | No (tested) | No: `DAML_AUTHORIZATION_ERROR` on transfer and archive (tested) | Not tested |
| Payments shielded from the public, not from the auditor: a public chain with one auditor key | [Rayls Enygma Public](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), a testnet pilot | Sees that a payment happened, not who paid whom or how much (tested on one public payment) | Yes, by design: the docs list "Every shielded transaction, decrypted" among what the auditor sees | Yes, by design (docs; exact scope on docs.rayls.com) | No: the auditor "can't spend or move anyone's funds" (docs) | Not tested |

The first row is the trap. A node allowlist decides who may join the network, and Besu's documentation says plainly that ["Local permissioning affects your node but not the rest of the network"](https://docs.besu-eth.org/private-networks/concepts/permissioning). Once a competitor is a member, its node executes and stores every payment, so no setting on the company's side can hide them.

The other rows differ on the auditor's scope. Besu controls access per method and per node, so an auditor with read access reads the whole ledger. Canton controls it per contract, so the auditor sees the payments it is named on. Enygma Public gives one auditor per deployment a view of every shielded payment in that deployment.

![Who can read the company's payments?](images/matrix-en.png)

## What each test showed

All numbers below are from the run on x64 with Besu 26.11.3 ([data](data/run-2026-12-08T150722Z-x86_64.json), [log](runs/2026-12-08T150722Z-x86_64.log)). The ARM64 run and the run on Besu 26.10.2 gave the same result table.

### Shared chain: the competitor reads everything

On a four-validator QBFT chain run by the company, a competitor, the auditor and an operator, the company paid both suppliers. The competitor's node returned each payment's sender, recipient and amount, and the supplier's balance of 125000 (1,250.00 at two decimals), both through the token's `balanceOf` and straight from contract storage with `eth_getStorageAt`. The auditor's node read exactly the same, including the payment outside the audit.

### Own ledger, read-only login: the auditor reads everything and writes nothing

The company ran its ledger alone, with JSON-RPC login switched on. Besu's credentials file ["defines user details and the JSON-RPC methods they can access"](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate), so the auditor's user got 12 read methods, such as `eth_getTransactionByHash`, `eth_getLogs` and `eth_call`, and nothing else. Without a login, or with a guessed password, the node answered HTTP 401. With the auditor's login it returned both payments, and `eth_getLogs` returned all 3 token transfers (the mint and both payments). Sending a transaction, adding a peer, adding a node to the allowlist and listing peers all returned HTTP 401 with `-40100 Unauthorized`. The permissions are per method, not per payment: there is no setting that shows the auditor one payment and hides the other.

### Own ledger, auditor's node: a copy that stays

Two nodes joined the company's ledger after the payments, set up identically except that only the auditor's node was on the company's node allowlist. The auditor's node connected, had synced past both payments 2 seconds after its RPC came up, and read both. The competitor's node stayed at 0 peers and block 0. Then the company called `perm_removeNodesFromAllowlist` for the auditor's node: within 15 seconds the company's node had 0 peers, the auditor's node stopped at block 34 while the ledger went on to block 53, and a third payment of 300.00 had not reached it 20 seconds later. The two earlier payments were still readable on the auditor's own node.

### Withdrawing the login

The company restarted its node with the auditor removed from the credentials file. A token the auditor had obtained 8.5 seconds before the restart, which had just worked, now returned HTTP 401, and a new login was refused. Besu tokens also ["expire five minutes after generation"](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate), so an auditor working by login has to keep logging in, and that is where withdrawal takes effect. Unlike the node, the login leaves no copy behind except what the auditor saved while reading.

### Canton: the auditor sees only the payments it is named on

I ran a Canton 3.6.3 network with one synchronizer and four participant nodes, one each for the company, the auditor, a competitor and the suppliers, using the `Iou` contract that ships with Canton (`signatory payer`, `observer owner`, `observer viewers`). The company created both payments and listed the auditor as a viewer on the first one only. The auditor's node then held 1 contract, supplier 1's 1,250.00; the company's node held 2; the competitor's node held 0. When the auditor tried to transfer or archive that payment, Canton returned `DAML_AUTHORIZATION_ERROR` naming the party whose authority was missing. When the competitor submitted a command using the payment's contract id, its own node answered `CONTRACT_NOT_FOUND`: the payment never reached it. Canton's documentation describes this auditor-as-observer pattern: ["The auditor sees the contract and its lifecycle but cannot act on it."](https://docs.canton.network/appdev/deep-dives/privacy-model)

### Enygma Public: what anyone can read

I read one fixed, already-public shielded USDr payment on the Rayls testnet ([0x5a84…f450](https://testnet-explorer.rayls.com/tx/0x5a84068136fbc126a59cea8b0dc008ccf95c05de78d906395c3ed1db2190f450?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), made by another tester on 24 November) with no account. It touches 4 addresses: the Enygma relayer, Multicall3 and two Enygma vaults. It emits 2 nullifiers, 4 commitments and 4 encrypted notes, and moves 0 tokens in the clear. Neither party nor the amount appears. I cannot open the auditor's side, because on the testnet Rayls is the auditor.

## Where Rayls fits

Rayls offers two of these patterns, for different situations.

### Rayls Sovereign is the "own ledger" pattern for institutions

Rayls Sovereign is ["a sovereign EVM-compatible chain operated by a single institution"](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), so payments that stay inside it are visible only to whoever the institution lets in, as in my login and node tests. Payments that cross to other institutions go through a Private Network Hub. For that traffic, the introduction says ["A designated Private Network Auditor, usually a financial regulator, holds decryption keys that give it a view of Private Network Hub data without any ability to move value"](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan). The [privacy page](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan) adds: "Assume the other members can see when you send and how often, but not what or to whom." The same page says the Private Network operator can read cross-chain activity, so it advises choosing the operator accordingly. Private transfers between institutions use Enygma Sovereign, the edition of Rayls' privacy protocol for institutions, which the docs describe ["as it runs in production today"](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan). It "is not available on the Rayls Public Chain", and its network operator and supervisor "can read every Enygma transfer and can freeze a token for a participant".

### Enygma Public is the "shielded payment with an auditor key" pattern on a public chain

Enygma Public, the edition for the public chain, is a testnet pilot and a separate product from Enygma Sovereign. Rayls' own summary is ["Enygma Public shields payments from the public, not from the auditor"](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan). The auditor sees every shielded transaction, decrypted, and cannot spend, move or freeze funds. The scope is set per deployment: "One auditor per deployment. An auditor reads only its own deployment, for example its own country's." What stays public is worth knowing: registered accounts' addresses, public keys and usernames, and the address, token and amount of money entering or leaving the shielded pool. A competitor watching the chain can see money going into and out of the shielded pool, but not whom the company pays inside it.

Neither product, as documented, picks the auditor's view payment by payment the way Canton's viewer list does. In exchange, Enygma Public works on a chain anyone can join, and Sovereign keeps in-house payments behind the institution's own firewalls.

## Other options I did not run

[ZKsync Prividium](https://docs.zksync.io/zk-stack/prividium) is a private, permissioned chain run within the institution's own infrastructure or cloud. "Full RPC and explorer access remain restricted to chain operators and internal systems", and access goes through a proxy RPC where an operator can create roles such as Trader, Auditor or Admin, with access "controlled at the contract-function level, with optional restrictions based on function arguments". That is finer than Besu's per-method login. I took this from the documentation and did not test it.

On Besu itself, the [Paladin](https://www.lfdecentralizedtrust.org/projects/paladin) project adds privacy at the application layer. I did not test it either.

## Five questions to ask before choosing

1. Does any competitor run a node on the ledger that stores our payments? If yes, an allowlist will not hide them.
2. Is the auditor's access per method, per contract or per deployment? That decides whether it sees one payment or all of them.
3. Does the auditor get a copy (a node) or a view (a login, a role, a key)? Only a view can be fully taken back.
4. Can the auditor sign, send or change anything? Test it, as above, rather than trusting the role name.
5. Who else can read? The operator of a Prividium chain, a Canton synchronizer (which sees ["encrypted blobs, routing metadata (which validators to deliver to), and confirmation results"](https://docs.canton.network/appdev/deep-dives/privacy-model)), a Rayls Private Network operator, or an Enygma relayer each see something different.

## Run it yourself

The whole experiment runs on GitHub Actions in about four minutes. Open **Actions → auditor-access → Run workflow**, pick a runner (x64 or ARM64) and a Besu version. It downloads Canton 3.6.3 from [its GitHub release](https://github.com/digital-asset/canton/releases/tag/v3.6.3), starts the Canton network, then starts seven Besu nodes in Docker with fresh keys, and commits the data file and logs back to this folder.

| Run | Machine | Besu | Canton | Actions run |
|---|---|---|---|---|
| 2026-12-08 15:07:22 UTC | x64 | 26.11.3 | 3.6.3 | [48089272086](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/48089272086) |
| 2026-12-08 15:07:34 UTC | ARM64 | 26.11.3 | 3.6.3 | [48089287299](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/48089287299) |
| 2026-12-08 15:07:39 UTC | x64 | 26.10.2 | 3.6.3 | [48089301615](https://github.com/hansonhan0520-lang/rayls-verify/actions/runs/48089301615) |

All three produced the same result table. The animation below is a rendering of the first run's log, not a screen capture.

![The x64 run, line by line](images/run.gif)

Three earlier runs of the first version (48087379711, 48087400294, 48087417526) gave the same results for every test, but tested the login withdrawal less cleanly; their data files were not committed because of a bug in the commit step, fixed in commit 3c08f8b.

| File | What it does |
|---|---|
| [`gen_network.py`](gen_network.py) | Builds the two Besu chains, the logins (company: all methods; auditor: 12 read methods) and the two late nodes |
| [`experiment.py`](experiment.py) | Runs T0 to T6 and writes `data/run-<time>.json` and `runs/<time>.log` |
| [`canton/audit.canton`](canton/audit.canton), [`canton/topology.conf`](canton/topology.conf) | The Canton network and the viewer test |
| [`run.sh`](run.sh), [`docker-compose.yml`](docker-compose.yml) | Start everything, collect node logs into `runs/<time>-nodes/` |
| [`contracts/DepositToken.vy`](contracts/DepositToken.vy) | The 39-line Vyper token (2 decimals) used on Besu |
| [`images/make_images.py`](images/make_images.py), [`images/make_gif.py`](images/make_gif.py) | Draw the images from the data files and the animation from a run log |

## Limits

These are test networks on CI machines, not production deployments. Each run made one set of payments per setup. The Canton network ran in one process on one machine; each participant node keeps its own store, but I did not test separation across physical hosts. Besu stands in for "an EVM ledger with a login"; other clients have their own access controls. I did not run Prividium or Rayls Sovereign, and I could not open the Enygma auditor view. Statements about them come from their documentation. The withdrawal tests show what happens on the company's side, not what an auditor might have saved while it had access.

## Sources

- Besu, [Authenticate and authorize JSON-RPC](https://docs.besu-eth.org/public-networks/how-to/use-besu-api/authenticate) and [Permissioning](https://docs.besu-eth.org/private-networks/concepts/permissioning), read 8 Dec 2026, rechecked 11 Dec
- Canton, [Privacy model](https://docs.canton.network/appdev/deep-dives/privacy-model) and [Compliance](https://docs.canton.network/appdev/modules/m7-compliance), read 8 Dec 2026, rechecked 11 Dec; [Canton 3.6.3 release](https://github.com/digital-asset/canton/releases/tag/v3.6.3) (20 Oct 2026), whose `daml/CantonExamples/Iou.daml` defines the contract used
- ZKsync, [Prividium](https://docs.zksync.io/zk-stack/prividium), read 8 Dec 2026, rechecked 11 Dec
- LF Decentralized Trust, [Paladin](https://www.lfdecentralizedtrust.org/projects/paladin)
- Rayls, [Enygma Public: who sees what](https://docs.rayls.com/docs/enygma-public-who-sees-what?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Rayls Sovereign introduction](https://docs.rayls.com/docs/a-warm-introduction-rayls-sovereign?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Privacy in a Private Network](https://docs.rayls.com/docs/evm-privacy?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), [Enygma Sovereign](https://docs.rayls.com/docs/a-warm-introduction-to-rayls-enygma?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan), read 8 Dec 2026, rechecked 11 Dec
- Rayls testnet explorer, [the shielded payment used in T0](https://testnet-explorer.rayls.com/tx/0x5a84068136fbc126a59cea8b0dc008ccf95c05de78d906395c3ed1db2190f450?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=hansonhan)
- My earlier tests: [a private EVM, shared chain vs a ledger per bank](../2026-12-private-evm/) (3 Dec 2026) and [Enygma Public's auditor keys](../2026-11-private-payments/) (26 Nov 2026)
