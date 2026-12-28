/**
 * The payment day of plan.json on a local Rayls Private Network (rayls init --full --members 4), driven only through Rayls' own
 * hardhat tasks and token contract. Runs inside the stack's `contracts` container (see run_private_network.sh).
 * Members A, B, C and D are the four banks, each with its own chain. Bank D issues the stablecoin as an Enygma token on its chain,
 * pays banks A, B and C their opening balances with private transfers, and then the 12 payments follow one after another.
 * Prints STEP lines and writes /tmp/payday.json. Development stack, publicly known dev key, no value anywhere.
 */
import hre from 'hardhat';
import * as fs from 'fs';

const { ethers } = hre;
const KEY = process.env['PRIVATE_KEY_SYSTEM'] as string;
const env = (k: string) => { const v = process.env[k]; if (!v) throw new Error('missing env ' + k); return v; };
const rpc = (pn: string) => new ethers.JsonRpcProvider(env(`PRIVACY_NODE_${pn}_RPC_URL`), undefined, { cacheTimeout: -1 });
const hub = new ethers.JsonRpcProvider(env('PNH_RPC_URL'), undefined, { cacheTimeout: -1 });
const me = new ethers.Wallet(KEY).address;
const out: any = { account: me, steps: [], opening: [], payments: [] };
const plan = JSON.parse(fs.readFileSync('/tmp/plan.json', 'utf8'));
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

const SYMBOL = 'BANKUSD';
const text = (v: number) => `${Math.floor(v / 100)}.${String(v % 100).padStart(2, '0')}`;

async function main() {
  for (const pn of 'ABCD') { const id = Number((await rpc(pn).getNetwork()).chainId); (out.chainIds ??= {})[pn] = id; process.env[`PRIVACY_NODE_${pn}_CHAIN_ID`] = String(id); }
  await hre.run('tokens:enygma:deploy', { pn: 'D', name: SYMBOL, symbol: SYMBOL });
  const coin = await bringIntoService('D', SYMBOL, SYMBOL, 'EnygmaTokenExample');
  const dec = Number(await coin.tok.decimals()); out.decimals = dec; out.resourceId = coin.rid;
  const units = (v: number) => ethers.parseUnits(text(v), dec);
  const token = async (pn: string): Promise<any> => pn === 'D' ? coin.tok : await onChain('EnygmaTokenExample', pn, coin.rid);
  const balance = async (pn: string): Promise<bigint> => { const t = await token(pn); return t ? await t.balanceOf(me) : 0n; };
  const total = Object.values(plan.opening as Record<string, number>).reduce((a, b) => a + b, 0);
  await (await coin.tok.mint(me, units(total))).wait();
  step('bank D issued the stablecoin', { amount: text(total) });
  await sleep(60000); // the relayer proves against the Hub's balance record, so the mint has to be final there first

  // One private payment. If the relayer refuses it, the amount goes back to the payer's chain; then it is sent again.
  async function pay(from: string, to: string, v: number) {
    const [f0, t0b] = [await balance(from), await balance(to)];
    for (let attempt = 1; ; attempt++) {
      const at = Date.now();
      await hre.run('tokens:enygma:send-cross', { symbol: SYMBOL, pnorigin: from, pndest: to, to: me, amount: text(v) });
      try {
        await until(`${from} pays ${to} ${text(v)}`, async () => (await balance(to)) === t0b + units(v), 240);
        const row = { from, to, amount: text(v), attempts: attempt, secondsToArrive: Math.round((Date.now() - at) / 1000) };
        await sleep(40000); // leave the Hub time to finalise it before the next bank proves against its balance record
        return row;
      } catch (e) { if (attempt === 3) throw e; await until('the refused payment is back with the payer', async () => (await balance(from)) === f0, 240); step('refused and returned, sending again', { from, to }); await sleep(45000); }
    }
  }
  for (const pn of 'ABC') {
    out.opening.push(await pay('D', pn, plan.opening[pn])); step(`opening balance of bank ${pn} paid in`, out.opening.at(-1));
  }
  for (const [from, to, v] of plan.payments) { out.payments.push(await pay(from, to, v)); step(`payment ${out.payments.length}`, out.payments.at(-1)); }
  await sleep(30000);
  out.closing = {}; for (const pn of 'ABCD') out.closing[pn] = ethers.formatUnits(await balance(pn), dec);
  out.done = true; step('done', out.closing);
}
main().catch((e) => { out.error = String(e?.message || e).slice(0, 1500); console.error('ERROR ' + out.error); process.exitCode = 1; })
  .finally(() => fs.writeFileSync('/tmp/payday.json', JSON.stringify(out, null, 1)));
