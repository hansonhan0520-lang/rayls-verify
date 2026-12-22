/**
 * The same trade on a local Rayls Private Network (rayls init --full --members 4), driven only through Rayls' own
 * hardhat tasks and token contracts. Runs inside the stack's `contracts` container:
 *   npx hardhat run /tmp/trade.ts --no-compile
 * Members: A = bank A (cash holder), B = bank B (bond holder), C = cash issuer, D = another bank with no part in the trade.
 *   1. C issues 50,000,000 of an Enygma cash token and pays bank A 5,000,000 with a private cross-institution transfer.
 *   2. B holds 2,000 units of a bond (ERC-1155, one fungible id).
 *   3. A moves exactly 98,500 into DvP, B moves exactly 100 bonds into DvP, both sides call swap with the same shared id.
 *   4. Each side withdraws what it bought to its own chain.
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

  // cash: an Enygma token issued on C's chain
  await hre.run('tokens:enygma:deploy', { pn: 'C', name: 'Cash token', symbol: 'CASHUSD' });
  const cash = await bringIntoService('C', 'CASHUSD', 'CASHUSD', 'EnygmaTokenExample');
  const dec = Number(await cash.tok.decimals()); const u = (n: string) => ethers.parseUnits(n, dec);
  out.cashDecimals = dec;
  await (await cash.tok.mint(me, u('50000000'))).wait();
  step('C mints 50,000,000.00 cash on its own chain');
  await sleep(20000);
  await hre.run('tokens:enygma:send-cross', { symbol: 'CASHUSD', pnorigin: 'C', pndest: 'A', to: me, amount: '5000000' });
  const cashA: any = await until('bank A receives 5,000,000 cash', async () => { const t: any = await onChain('EnygmaTokenExample', 'A', cash.rid); return t && (await t.balanceOf(me)) === u('5000000') ? t : undefined; }, 420);
  step('bank A received 5,000,000.00 cash by a private transfer', { balance: String(await cashA.balanceOf(me)) });

  // bond: an ERC-1155 DvP token on B's chain
  await hre.run('dvp:erc1155:deploy', { pn: 'B', name: 'BOND2030', uri: 'bond://2030' });
  const bond = await bringIntoService('B', 'BOND2030', 'BOND2030', 'Erc1155DvpExample');
  await (await (bond.tok as any)['mint(address,uint256,uint256,bytes,(string,string,bool)[])'](me, 1, 2000, '0x', [], { gasLimit: 5000000 })).wait();
  step('bank B holds 2,000 bonds', { balance: String(await (bond.tok as any).balanceOf(me, 1)) });
  await sleep(20000);

  // DvP step 1: each bank moves exactly the traded amount into DvP
  await (await cashA.depositToDvp(u('98500'))).wait();
  step('bank A deposits 98,500.00 cash into DvP', { ownBalanceAfter: String(await cashA.balanceOf(me)) });
  await (await (bond.tok as any).depositIntoDvp(1, 100, '0x', { gasLimit: 5000000 })).wait();
  step('bank B deposits 100 bonds into DvP');
  await sleep(90000);

  // DvP step 2: both sides call swap with the same shared id
  const sharedId = ethers.keccak256(ethers.toUtf8Bytes('settle-without-balances-' + Date.now()));
  out.sharedId = sharedId;
  await (await cashA.swapWithDvpForERC1155(1, 100, bond.rid, u('98500'), ids.B, sharedId, 0, { gasLimit: 5000000 })).wait();
  await (await (bond.tok as any).swapWithDvpForEnygma(1, 100, '0x', u('98500'), cash.rid, ids.A, sharedId, 0, { gasLimit: 5000000 })).wait();
  step('both banks called swap', { sharedId });
  await sleep(120000);

  // DvP step 3: each side withdraws what it bought. Retried until the swap has completed on the Hub.
  const cashB: any = await until('bank B withdraws the cash', async () => {
    const t: any = await onChain('EnygmaTokenExample', 'B', cash.rid);
    if (!t) return undefined;
    if ((await t.balanceOf(me)) >= u('98500')) return t;
    await (await t.callWithdrawFromDvp(u('98500'))).wait();
    for (let i = 0; i < 20; i++) { await sleep(5000); if ((await t.balanceOf(me)) >= u('98500')) return t; }
    return undefined;
  }, 600);
  step('bank B withdrew 98,500.00 cash to its own chain', { balance: String(await cashB.balanceOf(me)) });
  const bondA: any = await until('bank A withdraws the bonds', async () => {
    const t: any = await onChain('Erc1155DvpExample', 'A', bond.rid);
    if (!t) return undefined;
    if ((await t.balanceOf(me, 1)) >= 100n) return t;
    await (await t.withdrawFromDvp(1, 100, '0x', { gasLimit: 5000000 })).wait();
    for (let i = 0; i < 20; i++) { await sleep(5000); if ((await t.balanceOf(me, 1)) >= 100n) return t; }
    return undefined;
  }, 600);
  step('bank A withdrew 100 bonds to its own chain', { balance: String(await bondA.balanceOf(me, 1)) });
  await sleep(15000);
  out.final = { bankA_cash: String(await cashA.balanceOf(me)), bankA_bonds: String(await bondA.balanceOf(me, 1)), bankB_cash: String(await cashB.balanceOf(me)), bankB_bonds: String(await (bond.tok as any).balanceOf(me, 1)) };
  out.hubBlockAfter = await hub.getBlockNumber(); out.done = true;
  step('done', out.final);
}
main().catch((e) => { out.error = String(e?.message || e).slice(0, 1500); console.error('ERROR ' + out.error); process.exitCode = 1; })
  .finally(() => fs.writeFileSync('/tmp/trade.json', JSON.stringify(out, null, 1)));
