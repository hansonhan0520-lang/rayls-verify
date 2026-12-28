// Runs in the contracts container: 4-byte selectors and topic hashes of everything the image compiled, for readable output.
const fs = require('fs'), path = require('path'), { Interface } = require('ethers'); const out = {};
const walk = (d) => { for (const f of fs.readdirSync(d, { withFileTypes: true })) { const p = path.join(d, f.name);
  if (f.isDirectory()) { if (f.name !== 'build-info') walk(p); } else if (p.endsWith('.json') && !p.endsWith('.dbg.json')) { try { const j = JSON.parse(fs.readFileSync(p)); if (!Array.isArray(j.abi)) continue;
    const i = new Interface(j.abi); i.forEachFunction((x) => { out['0x' + x.selector.slice(2)] ??= x.name; }); i.forEachEvent((x) => { out[x.topicHash.slice(0, 10)] ??= x.name; }); } catch (e) {} } } };
for (const d of ['artifacts', 'out']) if (fs.existsSync(d)) walk(d);
fs.writeFileSync('/tmp/abi-names.json', JSON.stringify(out)); console.log('names', Object.keys(out).length);
