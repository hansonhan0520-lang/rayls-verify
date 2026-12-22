package tests

// counterparty_view_test.go
//
// Drop-in test for the public Rayls Enygma repository (github.com/raylsnetwork/enygma, folder enygma_dvp/test).
// It is run there by enygma/run_enygma.sh and calls that package's own client, contracts and helpers. As work that
// builds on that code it is offered under the same licence (see LICENSE.md in that repository).
//
// Question: two banks settle 100 units of a tokenised bond against 98,500.00 of tokenised cash with the Enygma DvP
// contracts. Afterwards, what can each bank work out about the OTHER bank's balance, using its own keys, everything
// the other side sent it, and everything on the chain?
//
//	own_deposit : each bank deposits its whole holding itself, then splits off the traded amount
//	shielded_in : each bank receives its whole holding as a shielded payment from the token's issuer, then splits
//
// Amounts are in hundredths (cents), so 98,500.00 is 9850000. Everything runs on a local chain with throwaway keys.

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"strings"
	"testing"

	"github.com/raylsnetwork/enygma_dvp/src/core"

	"github.com/ethereum/go-ethereum/accounts/abi"
	"github.com/ethereum/go-ethereum/accounts/abi/bind"
	"github.com/ethereum/go-ethereum/common"
	"github.com/ethereum/go-ethereum/core/types"
	"github.com/ethereum/go-ethereum/crypto"

	"enygma_dvp/layout"
)

type cpAsset struct {
	name      string
	token     *bind.BoundContract
	tokenAddr common.Address
	vault     *bind.BoundContract
	vaultAddr common.Address
	vaultId   *big.Int
}

type cpBank struct {
	name  string
	eoa   *bind.TransactOpts
	spend *core.SpendKeyPair
	view  *core.ViewKeyPair
}

func (b *cpBank) keys() core.KeyPair {
	return core.KeyPair{PrivateKey: b.spend.PrivateKey, PublicKey: b.spend.PublicKey}
}

type cpNote struct{ salt, amount, commit *big.Int }

type cpEnv struct {
	t        *testing.T
	tc       *dvpTestContext
	d        *directSwap
	vaultABI abi.ABI
	dvpABI   abi.ABI
	usd      *cpAsset
	bond     *cpAsset
	step     map[string]interface{}
}

var cpZero = big.NewInt(0)

func cents(units int64) *big.Int { return big.NewInt(units * 100) }
func money(v *big.Int) string {
	return fmt.Sprintf("%d.%02d", new(big.Int).Div(v, big.NewInt(100)), new(big.Int).Mod(v, big.NewInt(100)))
}

func cpBytecode(t *testing.T, rel string) []byte {
	raw, err := os.ReadFile("../artifacts/contracts/" + rel)
	if err != nil {
		t.Fatal(err)
	}
	var a struct {
		Bytecode string `json:"bytecode"`
	}
	if err := json.Unmarshal(raw, &a); err != nil {
		t.Fatal(err)
	}
	return common.FromHex(a.Bytecode)
}

func (e *cpEnv) must(what string, tx *types.Transaction, err error) *types.Receipt {
	e.t.Helper()
	if err != nil {
		e.t.Fatalf("%s: %v", what, err)
	}
	r, err := bind.WaitMined(e.tc.ctx, e.tc.client, tx)
	if err != nil || r.Status != types.ReceiptStatusSuccessful {
		e.t.Fatalf("%s: not mined successfully (%v)", what, err)
	}
	return r
}

// newAsset deploys one more token and one more ERC-20 vault with Rayls' own contracts and registers the vault in the
// fungible group, so cash and bond are both ERC-20 notes in separate vaults.
func (e *cpEnv) newAsset(name string) *cpAsset {
	t, tc := e.t, e.tc
	const tokArt, vaultArt = "erc20/contracts/RaylsERC20.sol/RaylsERC20.json", "core/contracts/vaults/Erc20CoinVault.sol/Erc20CoinVault.json"
	tokABI := loadOnchainABI(t, tokArt)
	dvpAddr := common.HexToAddress(loadOnchainReceipts(t)["EnygmaDvp"].ContractAddress)
	tokAddr, tx, tok, err := bind.DeployContract(tc.auth, tokABI, cpBytecode(t, tokArt), tc.client, name, name)
	e.must("deploy "+name, tx, err)
	vAddr, tx, v, err := bind.DeployContract(tc.auth, e.vaultABI, cpBytecode(t, vaultArt), tc.client, dvpAddr)
	e.must("deploy vault "+name, tx, err)
	tx, err = tc.dvp.Transact(tc.auth, "registerVault", vAddr, tokAddr, big.NewInt(1), big.NewInt(int64(layout.MerkleTreeDepth)))
	e.must("registerVault "+name, tx, err)
	var out []interface{}
	if err := v.Call(nil, &out, "getVaultId"); err != nil {
		t.Fatal(err)
	}
	id := out[0].(*big.Int)
	tx, err = tc.dvp.Transact(tc.auth, "addVaultToGroup", id, cpZero)
	e.must("addVaultToGroup "+name, tx, err)
	return &cpAsset{name, tok, tokAddr, v, vAddr, id}
}

func (e *cpEnv) newBank(name string) *cpBank {
	t, tc := e.t, e.tc
	k, err := crypto.GenerateKey()
	if err != nil {
		t.Fatal(err)
	}
	eoa, err := bind.NewKeyedTransactorWithChainID(k, big.NewInt(hardhatChainID))
	if err != nil {
		t.Fatal(err)
	}
	eoa.GasLimit = tc.auth.GasLimit
	nonce, err := tc.client.PendingNonceAt(tc.ctx, tc.auth.From)
	if err != nil {
		t.Fatal(err)
	}
	gp, err := tc.client.SuggestGasPrice(tc.ctx)
	if err != nil {
		t.Fatal(err)
	}
	tx, err := tc.auth.Signer(tc.auth.From, types.NewTransaction(nonce, eoa.From, big.NewInt(1e18), 21000, gp, nil))
	if err != nil {
		t.Fatal(err)
	}
	e.must("fund "+name, tx, tc.client.SendTransaction(tc.ctx, tx))
	spend, err := core.NewSpendKeyPair()
	if err != nil {
		t.Fatal(err)
	}
	view, err := core.NewViewKeyPair()
	if err != nil {
		t.Fatal(err)
	}
	return &cpBank{name, eoa, spend, view}
}

// deposit moves `amount` of the public token into the vault as one note owned by b (a public step).
func (e *cpEnv) deposit(a *cpAsset, b *cpBank, amount *big.Int) cpNote {
	t, tc := e.t, e.tc
	tx, err := a.token.Transact(tc.auth, "mint", b.eoa.From, amount)
	e.must("mint", tx, err)
	tx, err = a.token.Transact(b.eoa, "approve", a.vaultAddr, amount)
	e.must("approve", tx, err)
	ss, capsule, err := core.Encapsulate(b.view.EncapsKey)
	if err != nil {
		t.Fatal(err)
	}
	sb, _ := core.DerivePaymentSalt(ss)
	ek, _ := core.DerivePaymentKey(ss)
	salt := core.SaltBToField(sb)
	enc, err := core.EncryptPayload(ek, cpZero, amount)
	if err != nil {
		t.Fatal(err)
	}
	tx, err = a.vault.Transact(b.eoa, "depositV2", []*big.Int{amount, b.spend.PublicKey, salt, cpZero}, capsule, enc)
	e.must("depositV2", tx, err)
	c, err := core.Erc20CommitmentV2(b.spend.PublicKey, salt, amount, cpZero)
	if err != nil {
		t.Fatal(err)
	}
	return cpNote{salt, amount, c}
}

// pay spends `in` with the shielded payment circuit: `amount` to `to`, the rest back to `from`. Any account may
// submit the transaction; here the deployer does, standing in for a relayer.
func (e *cpEnv) pay(a *cpAsset, from *cpBank, in cpNote, to *cpBank, amount *big.Int) (paid, change cpNote) {
	t, tc := e.t, e.tc
	mp, err := loadVaultMerkleTree(t, tc.client, a.vaultAddr, tc.merkleDepth).GenerateProof(in.commit)
	if err != nil {
		t.Fatal(err)
	}
	rest := new(big.Int).Sub(in.amount, amount)
	r, err := tc.gnarkClient.BoundPaymentProof(vaultInt(a.vaultAddr), cpZero, []*big.Int{in.amount}, []core.KeyPair{from.keys()},
		[]*big.Int{in.salt}, []*big.Int{amount, rest}, []*big.Int{to.spend.PublicKey, from.spend.PublicKey},
		[][]byte{to.view.EncapsKey, from.view.EncapsKey}, tc.merkleDepth, []*core.MerkleProof{mp}, []*big.Int{big.NewInt(int64(mp.TreeNumber))}, cpZero)
	if err != nil {
		t.Fatalf("payment proof: %v", err)
	}
	tx, err := tc.dvp.Transact(tc.auth, "payment", onchainProofReceipt{Proof: proofStringsToOnchain(t, r.Proof), Statement: r.ContractStatement(),
		NumberOfInputs: big.NewInt(1), NumberOfOutputs: big.NewInt(2)}, a.vaultId, r.CipherText, r.EncTxData)
	e.must("payment", tx, err)
	// the payee finds its note with its own view key; the payer rebuilds its change note from its own spend key
	owned, err := core.ScanForErc20Notes(to.view.DecapsKey, to.spend.PublicKey, []core.OnChainErc20Event{{Commitment: r.CommitmentsOut()[0], CipherText: r.CipherText, EncTxData: r.EncTxData}})
	if err != nil || len(owned) != 1 || owned[0].Amount.Cmp(amount) != 0 {
		t.Fatalf("payee could not open its note: %v %v", owned, err)
	}
	salt, c, err := core.WithdrawChangeNote(from.spend.PrivateKey, r.Nullifiers()[0], rest, cpZero)
	if err != nil || c.Cmp(r.CommitmentsOut()[1]) != 0 {
		t.Fatalf("payer could not rebuild its change note: %v", err)
	}
	return cpNote{owned[0].SaltBField, amount, owned[0].Commitment}, cpNote{salt, rest, c}
}

// leg proofs ------------------------------------------------------------------------------------------------------

type cpTrade struct {
	initiator        *core.DvPInitiatorResult
	saltToB, saltToA *big.Int // the two salts bank A's ciphertext gives bank B
}

func (e *cpEnv) settle(a, b *cpBank, cash, bond cpNote) cpTrade {
	t, tc := e.t, e.tc
	terms := core.DvPLegTerms{Deadline: currentBlockTimestamp(t, tc.client).Uint64() + 3600}
	cp, err := loadVaultMerkleTree(t, tc.client, e.usd.vaultAddr, tc.merkleDepth).GenerateProof(cash.commit)
	if err != nil {
		t.Fatal(err)
	}
	ar, err := tc.gnarkClient.DvPInitiatorProof(a.keys(), cash.salt, cash.amount, cpZero, b.spend.PublicKey, b.view.EncapsKey, bond.amount, cpZero,
		big.NewInt(int64(cp.TreeNumber)), cp, tc.merkleDepth, vaultInt(e.usd.vaultAddr), vaultInt(e.bond.vaultAddr), terms)
	if err != nil {
		t.Fatalf("bank A leg: %v", err)
	}
	// bank B opens what bank A sent it: the cash amount and the two output salts
	ss, err := core.Decapsulate(b.view.DecapsKey, ar.CipherText)
	if err != nil {
		t.Fatal(err)
	}
	sb, _ := core.DerivePaymentSalt(ss)
	sa, _ := core.DeriveDvpSaltInit(ss)
	saltB, saltA := core.SaltBToField(sb), core.SaltBToField(sa)
	bp, err := loadVaultMerkleTree(t, tc.client, e.bond.vaultAddr, tc.merkleDepth).GenerateProof(bond.commit)
	if err != nil {
		t.Fatal(err)
	}
	br, err := tc.gnarkClient.DvPInitiatorProofFromSalts(b.keys(), bond.salt, bond.amount, cpZero, a.spend.PublicKey, saltA, cash.amount, cpZero, saltB,
		big.NewInt(int64(bp.TreeNumber)), bp, tc.merkleDepth, vaultInt(e.bond.vaultAddr), vaultInt(e.usd.vaultAddr), terms)
	if err != nil {
		t.Fatalf("bank B leg: %v", err)
	}
	rc := func(r *core.DvPInitiatorResult) onchainProofReceipt {
		return onchainProofReceipt{Proof: proofStringsToOnchain(t, r.Proof), Statement: r.Statement, NumberOfInputs: big.NewInt(1), NumberOfOutputs: big.NewInt(1)}
	}
	dl := new(big.Int).SetUint64(terms.Deadline)
	e.d.mustSubmit("bank A's leg", "submitPartialSettlement", rc(ar), e.usd.vaultId, cpZero, dl)
	if _, spent := e.d.noteState(e.usd.vault, rc(ar)); spent {
		t.Fatal("cash moved before the bond leg arrived")
	}
	e.d.mustSubmit("bank B's leg", "submitPartialSettlement", rc(br), e.bond.vaultId, cpZero, dl)
	for _, x := range []struct {
		v *bind.BoundContract
		r onchainProofReceipt
	}{{e.usd.vault, rc(ar)}, {e.bond.vault, rc(br)}} {
		if _, spent := e.d.noteState(x.v, x.r); !spent {
			t.Fatal("a leg did not settle")
		}
	}
	return cpTrade{ar, saltB, saltA}
}

// what the chain and the counterparty show ------------------------------------------------------------------------

type cpChain struct {
	words    map[string]bool // every 32-byte word in calldata and logs since `from`
	events   map[string][]core.OnChainErc20Event
	commits  map[string]bool
	deposits []cpDeposit
	txs      int
}
type cpDeposit struct {
	asset  string
	from   common.Address
	pk     *big.Int
	amount *big.Int
}

func (e *cpEnv) readChain(from uint64) cpChain {
	t, tc := e.t, e.tc
	c := cpChain{words: map[string]bool{}, events: map[string][]core.OnChainErc20Event{}, commits: map[string]bool{}}
	head, err := tc.client.BlockNumber(tc.ctx)
	if err != nil {
		t.Fatal(err)
	}
	add := func(b []byte, off int) {
		for i := off; i+32 <= len(b); i += 32 {
			c.words[new(big.Int).SetBytes(b[i:i+32]).String()] = true
		}
	}
	dep := e.vaultABI.Methods["depositV2"]
	note, pay, leaf := e.vaultABI.Events["EncryptedNote"], e.dvpABI.Events["Payment"], e.vaultABI.Events["LeafInserted"]
	name := map[common.Address]string{e.usd.vaultAddr: "USD", e.bond.vaultAddr: "BOND"}
	byId := map[string]string{e.usd.vaultId.String(): "USD", e.bond.vaultId.String(): "BOND"}
	signer := types.LatestSignerForChainID(big.NewInt(hardhatChainID))
	for n := from; n <= head; n++ {
		blk, err := tc.client.BlockByNumber(tc.ctx, new(big.Int).SetUint64(n))
		if err != nil {
			t.Fatal(err)
		}
		for _, tx := range blk.Transactions() {
			c.txs++
			add(tx.Data(), 4)
			if tx.To() != nil && name[*tx.To()] != "" && bytes.HasPrefix(tx.Data(), dep.ID) {
				args, err := dep.Inputs.Unpack(tx.Data()[4:])
				if err != nil {
					t.Fatal(err)
				}
				p := args[0].([]*big.Int)
				sender, err := types.Sender(signer, tx)
				if err != nil {
					t.Fatal(err)
				}
				c.deposits = append(c.deposits, cpDeposit{name[*tx.To()], sender, p[1], p[0]})
			}
			r, err := tc.client.TransactionReceipt(tc.ctx, tx.Hash())
			if err != nil {
				t.Fatal(err)
			}
			for _, lg := range r.Logs {
				add(lg.Data, 0)
				for _, tp := range lg.Topics {
					c.words[tp.Big().String()] = true
				}
				if len(lg.Topics) < 3 {
					continue
				}
				switch lg.Topics[0] {
				case note.ID, pay.ID:
					ev := note
					asset := name[lg.Address]
					if lg.Topics[0] == pay.ID {
						ev, asset = pay, byId[lg.Topics[1].Big().String()]
					}
					v, err := ev.Inputs.NonIndexed().Unpack(lg.Data)
					if err != nil {
						t.Fatal(err)
					}
					c.events[asset] = append(c.events[asset], core.OnChainErc20Event{Commitment: lg.Topics[2].Big(), CipherText: v[0].([]byte), EncTxData: v[1].([]byte)})
				case leaf.ID:
					c.commits[lg.Topics[2].Big().String()] = true
				}
			}
		}
	}
	return c
}

// learn answers, for `me` looking at `other`: which amounts of the other bank's asset can I open, link or confirm?
func (e *cpEnv) learn(me, other *cpBank, asset string, c cpChain, sentToMe []core.OnChainErc20Event, mySalts []*big.Int, otherLeft *big.Int) map[string]interface{} {
	t := e.t
	opened := []string{}
	evs := append(append([]core.OnChainErc20Event{}, c.events[asset]...), sentToMe...)
	notes, err := core.ScanForErc20Notes(me.view.DecapsKey, me.spend.PublicKey, evs)
	if err != nil {
		t.Fatal(err)
	}
	for _, n := range notes {
		opened = append(opened, money(n.Amount))
	}
	linked := []string{}
	for _, d := range c.deposits {
		if d.asset == asset && (d.pk.Cmp(other.spend.PublicKey) == 0 || d.from == other.eoa.From) {
			linked = append(linked, money(d.amount))
		}
	}
	// even with the right number in hand: does it match any commitment on chain, using every salt this bank knows?
	guess := false
	for _, s := range mySalts {
		g, err := core.Erc20CommitmentV2(other.spend.PublicKey, s, otherLeft, cpZero)
		if err != nil {
			t.Fatal(err)
		}
		guess = guess || c.commits[g.String()]
	}
	return map[string]interface{}{
		"ciphertexts_tried": len(evs), "amounts_opened": opened, "public_deposits_linked_to_other_bank": linked,
		"correct_guess_of_remaining_balance_confirmed": guess,
	}
}

func TestCounterpartyView(t *testing.T) {
	if !chainAvailable() || !serverAvailable("localhost:8081") {
		t.Fatal("start the chain, deploy, init and the gnark server first (enygma/run_enygma.sh)")
	}
	tc := newDvpTestContext(t)
	defer tc.client.Close()
	e := &cpEnv{t: t, tc: tc, vaultABI: loadOnchainABI(t, "core/contracts/vaults/Erc20CoinVault.sol/Erc20CoinVault.json"),
		dvpABI: loadOnchainABI(t, "core/contracts/EnygmaDvp.sol/EnygmaDvp.json")}
	e.d = &directSwap{t: t, tc: tc, abi: e.dvpABI, dvp: common.HexToAddress(loadOnchainReceipts(t)["EnygmaDvp"].ContractAddress)}
	e.usd, e.bond = e.newAsset("USD"), e.newAsset("BOND")
	t.Logf("vaults: USD id %s, BOND id %s", e.usd.vaultId, e.bond.vaultId)

	cashAll, cashPay := cents(5_000_000), cents(98_500)
	bondAll, bondPay := cents(2_000), cents(100)
	cashLeft, bondLeft := new(big.Int).Sub(cashAll, cashPay), new(big.Int).Sub(bondAll, bondPay)
	result := map[string]interface{}{}

	for _, mode := range []string{"own_deposit", "shielded_in"} {
		from, err := tc.client.BlockNumber(context.Background())
		if err != nil {
			t.Fatal(err)
		}
		from++
		a, b, other := e.newBank("Bank A"), e.newBank("Bank B"), e.newBank("another bank")
		var cash, bonds cpNote
		var issuer *cpBank
		if mode == "own_deposit" {
			cash, bonds = e.deposit(e.usd, a, cashAll), e.deposit(e.bond, b, bondAll)
		} else {
			// the issuers hold a larger pool and pay each bank its holding inside the vault
			ci, reg := e.newBank("cash issuer"), e.newBank("registrar")
			issuer = ci
			cash, _ = e.pay(e.usd, ci, e.deposit(e.usd, ci, cents(50_000_000)), a, cashAll)
			bonds, _ = e.pay(e.bond, reg, e.deposit(e.bond, reg, cents(80_000)), b, bondAll)
		}

		// can bank A pay 98,500.00 straight out of the 5,000,000.00 note?
		direct := "accepted"
		if mode == "own_deposit" {
			mp, err := loadVaultMerkleTree(t, tc.client, e.usd.vaultAddr, tc.merkleDepth).GenerateProof(cash.commit)
			if err != nil {
				t.Fatal(err)
			}
			_, err = tc.gnarkClient.DvPInitiatorProof(a.keys(), cash.salt, cashPay, cpZero, b.spend.PublicKey, b.view.EncapsKey, bondPay, cpZero,
				big.NewInt(int64(mp.TreeNumber)), mp, tc.merkleDepth, vaultInt(e.usd.vaultAddr), vaultInt(e.bond.vaultAddr),
				core.DvPLegTerms{Deadline: currentBlockTimestamp(t, tc.client).Uint64() + 3600})
			if err != nil {
				// only an unsatisfied circuit constraint counts as a refusal; a server fault must fail the test
				if !strings.Contains(err.Error(), "is not satisfied") {
					t.Fatalf("the prover failed for another reason: %v", err)
				}
				direct = "refused by the circuit: " + strings.Trim(err.Error()[strings.Index(err.Error(), "constraint #"):], "\"} \n")
			}
			t.Logf("%s: 98,500.00 straight out of the 5,000,000.00 note: %.200s", mode, direct)
		}

		cashNote, cashChange := e.pay(e.usd, a, cash, a, cashPay) // each bank splits by paying itself
		bondNote, bondChange := e.pay(e.bond, b, bonds, b, bondPay)
		tr := e.settle(a, b, cashNote, bondNote)
		c := e.readChain(from)

		// positive control: the balances are there, and their owners can rebuild them
		if !c.commits[cashChange.commit.String()] || !c.commits[bondChange.commit.String()] {
			t.Fatal("the change notes are not on chain")
		}
		sent := []core.OnChainErc20Event{{Commitment: tr.initiator.CommitB(), CipherText: tr.initiator.CipherText, EncTxData: tr.initiator.EncTxData}}
		salts := []*big.Int{tr.saltToA, tr.saltToB}
		seen := map[string]bool{}
		for k, v := range map[string]*big.Int{"bank_a_before": cashAll, "bank_a_left": cashLeft, "cash_traded": cashPay, "bank_b_before": bondAll, "bank_b_left": bondLeft, "bond_traded": bondPay} {
			seen[k] = c.words[v.String()]
		}
		row := map[string]interface{}{
			"bank_b_about_bank_a_cash":            e.learn(b, a, "USD", c, sent, salts, cashLeft),
			"bank_a_about_bank_b_bonds":           e.learn(a, b, "BOND", c, nil, append(salts, tr.initiator.SaltA), bondLeft),
			"other_bank_about_bank_a":             e.learn(other, a, "USD", c, sent, nil, cashLeft),
			"plain_number_in_any_calldata_or_log": seen,
			"owner_can_rebuild_remaining_note":    map[string]string{"bank_a": money(cashChange.amount), "bank_b": money(bondChange.amount)},
			"transactions_scanned":                c.txs, "settled_both_legs": true,
		}
		if mode == "own_deposit" {
			row["pay_from_full_note"] = direct
		} else {
			// the issuer knows what it paid bank A; can its keys open anything that happened afterwards?
			row["cash_issuer_about_bank_a"] = e.learn(issuer, a, "USD", c, nil, nil, cashLeft)
		}
		result[mode] = row
	}
	js, _ := json.MarshalIndent(result, "", " ")
	t.Logf("RESULT %s", js)
	if p := os.Getenv("COUNTERPARTY_VIEW_OUT"); p != "" {
		if err := os.WriteFile(p, js, 0o644); err != nil {
			t.Fatal(err)
		}
	}
}
