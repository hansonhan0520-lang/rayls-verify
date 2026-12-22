/**
 * The same trade on a local Rayls Private Network (rayls init --full --members 4), driven only through Rayls' own
 * hardhat tasks and token contracts. Runs inside the stack's `contracts` container (see run_private_network.sh).
 * Members: A = bank A (cash holder), B = bank B (bond holder), C = cash issuer, D = another bank with no part in the trade.
 * Two cases, separate tokens for each:
 *   full  : bank B puts its whole 2,000.00 bond holding into the token that is registered with the Hub
 *   split : bank B keeps the holding in a token that only exists on its own chain and moves exactly 100.00 into the
 *           registered token
 * In both cases C issues 50,000,000.00 Enygma cash and pays bank A 5,000,000.00 with a private transfer, A moves exactly
 * 98,500.00 into DvP (Rayls' own deposit step), B moves 100.00 bonds into DvP, both call swap with the same shared id,
 * and each side withdraws what it bought. Bonds are ERC-1155 units in hundredths, so 100.00 bonds = 10,000 units.
 * Prints STEP lines and writes /tmp/trade.json. Development stack, publicly known dev key, no value anywhere.
 */
import hre from 'hardhat';
import * as fs from 'fs';

const { ethers } = hre;
const KEY = process.env['PRIVATE_KEY_SYSTEM'] as string;
const env = (k: string) => { const v = process.env[k]; if (!v) throw new Error('missing env ' + k); return v; };
const rpc = (pn: string) => new ethers.JsonRpcProvider(env(`PRIVACY_NODE_${pn}_RPC_URL`), undefined, { cacheTimeout: -1 });
const hub = new ethers.JsonRpcProvider(env('PNH_RPC_URL'), undefined, { cacheTimeout: -1 });
const me = new ethers.Wallet(KEY).address;
const out: any = { account: me, steps: [] };
const t0 = Date.now();
const step = (s: string, extra: any = {}) => { const o = { s: Math.round((Date.now() - t0) / 1000), step: s, ...extra }; out.steps.push(o); console.log('STEP ' + JSON.stringify(o)); };
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
async function until<T>(what: string, f: () => Promise<T | undefined | false>, seconds = 300): Promise<T> {
  const end = Date.now() + seconds * 1000; let last: any;
  while (Date.now() < end) { try { const v = await f(); if (v) return v as T; } catch (e: any) { last = e; } await sleep(3000); }
  throw new Error(`timed out after ${seconds} s waiting for: ${what}${last ? ' (' + String(last.message).slice(0, 200) + ')' : ''}`);
}
async function registry(pn: string, name: string) {
  const s = new ethers.Wallet(KEY, pn === 'HUB' ? hub : rpc(pn));
  const reg = await ethers.getContractAt('DeploymentProxyRegistryV1', env(pn === 'HUB' ? 'PNH_DEPLOYMENT_PROXY_REGISTRY' : `PRIVACY_NODE_${pn}_DEPLOYMENT_PROXY_REGISTRY`), s);
  return await reg.getContract(name);
}
async function onChain(contract: string, pn: string, resourceId: string) {
  const s = new ethers.Wallet(KEY, rpc(pn));
  const ep = await ethers.getContractAt('EndpointV1', await registry(pn, 'Endpoint'), s);
  const addr = await ep.getAddressByResourceId(resourceId);
  if (addr === ethers.ZeroAddress) return undefined;
  return await ethers.getContractAt(contract, addr, s);
}
async function bringIntoService(pn: string, key: string, match: string, kind: string) {
  const addr = env(`TOKEN_${key}_ADDRESS`);
  await hre.run('tokens:register', { pn, tokenAddress: addr, isCustom: 'false' });
  await hre.run('tokens:approve-pn', { pn, tokenAddress: addr });
  await hre.run('submitTokenToHub', { pn, tokenAddress: addr });
  const hubReg = await ethers.getContractAt('TokenRegistryV1', await registry('HUB', 'TokenRegistry'), new ethers.Wallet(KEY, hub));
  const rid = await until(`${key} registered on the Hub`, async () => {
    const all = await hubReg.getAllTokens({ gasLimit: 5000000 });
    const t = all.find((x: any) => String(x.symbol).toUpperCase() === match.toUpperCase() || String(x.name).toUpperCase() === match.toUpperCase());
    return t && t.resourceId !== ethers.ZeroHash ? (t.resourceId as string) : undefined;
  });
  process.env[`TOKEN_${key}_RESOURCE_ID`] = rid;
  await hre.run('tokens:approve-hub', { symbol: key });
  const tok = await ethers.getContractAt(kind, addr, new ethers.Wallet(KEY, rpc(pn)));
  await until(`${key} active on ${pn}'s chain`, async () => (await tok.resourceId()) !== ethers.ZeroHash);
  step(`${key} in service`, { issuingChain: pn, resourceId: rid });
  return { rid, tok };
}

async function main() {
  const tasks = Object.keys(hre.tasks).filter((t) => t.startsWith('dvp') || t.startsWith('tokens:enygma'));
  step('tasks available in this image', { tasks: tasks.length });
  const chainId = async (pn: string) => Number((await rpc(pn).getNetwork()).chainId);
  const ids = { A: await chainId('A'), B: await chainId('B'), C: await chainId('C'), D: await chainId('D') };
  for (const [pn, id] of Object.entries(ids)) process.env[`PRIVACY_NODE_${pn}_CHAIN_ID`] = String(id); // read by Rayls' send-cross task
  out.chainIds = ids; out.hubBlockBefore = await hub.getBlockNumber();

  out.cases = {};
  for (const kase of process.env['QUICK'] ? ['full'] : ['full', 'split']) out.cases[kase] = await trade(kase, ids);
  await sleep(15000);
  out.hubBlockAfter = await hub.getBlockNumber(); out.done = true;
  step('done');
}

const mint1155 = async (t: any, units: number) => (await t['mint(address,uint256,uint256,bytes,(string,string,bool)[])'](me, 1, units, '0x', [], { gasLimit: 5000000 })).wait();

async function trade(kase: string, ids: any) {
  const r: any = {}, CASH = 'CASH' + kase.toUpperCase(), BOND = 'BOND' + kase.toUpperCase(), HOME = 'HOME' + kase.toUpperCase();
  const say = (s: string, extra: any = {}) => step(`[${kase}] ${s}`, extra);

  // cash: an Enygma token issued on C's chain, then a private payment to bank A
  await hre.run('tokens:enygma:deploy', { pn: 'C', name: CASH, symbol: CASH });
  const cash = await bringIntoService('C', CASH, CASH, 'EnygmaTokenExample');
  const dec = Number(await cash.tok.decimals()); const u = (n: string) => ethers.parseUnits(n, dec);
  out.cashDecimals = dec; r.cashResourceId = cash.rid;
  await (await cash.tok.mint(me, u('50000000'))).wait();
  // The relayer proves against the Hub's balance record, so the mint has to be final there first. A refused transfer is re-minted to C.
  let cashA: any;
  for (let attempt = 1; !cashA; attempt++) {
    await sleep(60000);
    await hre.run('tokens:enygma:send-cross', { symbol: CASH, pnorigin: 'C', pndest: 'A', to: me, amount: '5000000' });
    try { cashA = await until('bank A receives 5,000,000 cash', async () => { const t: any = await onChain('EnygmaTokenExample', 'A', cash.rid); return t && (await t.balanceOf(me)) === u('5000000') ? t : undefined; }, 200); }
    catch (e) { say('transfer not delivered, C holds ' + ethers.formatUnits(await cash.tok.balanceOf(me), dec)); if (attempt === 3 || (await cash.tok.balanceOf(me)) !== u('50000000')) throw e; }
  }
  say('C issued 50,000,000.00 cash and paid bank A 5,000,000.00 with a private transfer');
  if (process.env['QUICK']) return r; // only to test the operator's services

  // bond: an ERC-1155 DvP token on B's chain; in the split case the holding itself stays in a token B never registers
  let home: any;
  if (kase === 'split') {
    await hre.run('dvp:erc1155:deploy', { pn: 'B', name: HOME, uri: 'bond://home' });
    await hre.run('tokens:register', { pn: 'B', tokenAddress: env(`TOKEN_${HOME}_ADDRESS`), isCustom: 'false' });
    await hre.run('tokens:approve-pn', { pn: 'B', tokenAddress: env(`TOKEN_${HOME}_ADDRESS`) });
    home = await ethers.getContractAt('Erc1155DvpExample', env(`TOKEN_${HOME}_ADDRESS`), new ethers.Wallet(KEY, rpc('B')));
    await mint1155(home, 200000);
    say("bank B holds 2,000.00 bonds in a token on its own chain only", { balance: String(await home.balanceOf(me, 1)) });
  }
  await hre.run('dvp:erc1155:deploy', { pn: 'B', name: BOND, uri: 'bond://' + kase });
  const bond = await bringIntoService('B', BOND, BOND, 'Erc1155DvpExample'); const b: any = bond.tok; r.bondResourceId = bond.rid;
  if (home) { await (await home.burn(me, 1, 10000, { gasLimit: 5000000 })).wait(); await mint1155(b, 10000); } else await mint1155(b, 200000);
  say('bank B holds bonds in the registered token', { units: String(await b.balanceOf(me, 1)) });
  await sleep(60000);

  // DvP step 1: each bank moves exactly the traded amount into DvP
  await (await cashA.depositToDvp(u('98500'))).wait();
  await (await b.depositIntoDvp(1, 10000, '0x', { gasLimit: 5000000 })).wait();
  say('bank A moved 98,500.00 cash and bank B 100.00 bonds into DvP', { bankAKeeps: String(await cashA.balanceOf(me)) });
  await sleep(90000);

  // DvP step 2: both sides call swap with the same shared id
  const sharedId = ethers.keccak256(ethers.toUtf8Bytes(`settle-without-balances-${kase}-${Date.now()}`)); r.sharedId = sharedId;
  await (await cashA.swapWithDvpForERC1155(1, 10000, bond.rid, u('98500'), ids.B, sharedId, 0, { gasLimit: 5000000 })).wait();
  await (await b.swapWithDvpForEnygma(1, 10000, '0x', u('98500'), cash.rid, ids.A, sharedId, 0, { gasLimit: 5000000 })).wait();
  say('both banks called swap', { sharedId });
  await sleep(120000);

  // DvP step 3: each side withdraws what it bought. Retried until the swap has completed on the Hub.
  const withdraw = async (what: string, pn: string, kind: string, rid: string, bal: (t: any) => Promise<bigint>, want: bigint, call: (t: any) => Promise<any>) => await until(what, async () => {
    const t: any = await onChain(kind, pn, rid);
    if (!t) return undefined;
    if ((await bal(t)) >= want) return t;
    await (await call(t)).wait();
    for (let i = 0; i < 20; i++) { await sleep(5000); if ((await bal(t)) >= want) return t; }
    return undefined;
  }, 600);
  const cashB: any = await withdraw('bank B withdraws the cash', 'B', 'EnygmaTokenExample', cash.rid, (t) => t.balanceOf(me), u('98500'), (t) => t.callWithdrawFromDvp(u('98500')));
  const bondA: any = await withdraw('bank A withdraws the bonds', 'A', 'Erc1155DvpExample', bond.rid, (t) => t.balanceOf(me, 1), 10000n, (t) => t.withdrawFromDvp(1, 10000, '0x', { gasLimit: 5000000 }));
  await sleep(15000);
  r.final = { bankA_cash: ethers.formatUnits(await cashA.balanceOf(me), dec), bankB_cash: ethers.formatUnits(await cashB.balanceOf(me), dec),
    bankA_bonds: Number(await bondA.balanceOf(me, 1)) / 100, bankB_bonds: (Number(await b.balanceOf(me, 1)) + (home ? Number(await home.balanceOf(me, 1)) : 0)) / 100 };
  say('settled and withdrawn', r.final);
  return r;
}
main().catch((e) => { out.error = String(e?.message || e).slice(0, 1500); console.error('ERROR ' + out.error); process.exitCode = 1; })
  .finally(() => fs.writeFileSync('/tmp/trade.json', JSON.stringify(out, null, 1)));
