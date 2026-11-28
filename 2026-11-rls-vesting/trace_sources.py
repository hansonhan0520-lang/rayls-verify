import json, sys, time, urllib.request
from collections import defaultdict
T="0xb5f7b021a78f470d31d762c1dda05ea549904fbd"
def get(u):
    for i in range(4):
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":"rv"}),timeout=40))
        except Exception: time.sleep(2*(i+1))
def info(a):
    j=get(f"https://eth.blockscout.com/api/v2/addresses/{a}") or {}
    tags=[t["name"] for t in ((j.get("metadata") or {}).get("tags") or [])]
    return ("contract " if j.get("is_contract") else "EOA ")+(j.get("name") or "")+(" "+",".join(tags) if tags else "")
for w in sys.argv[1:]:
    items,q=[], ""
    for _ in range(30):
        j=get(f"https://eth.blockscout.com/api/v2/addresses/{w}/token-transfers?type=ERC-20&token={T}&filter=to"+q)
        if not j: break
        items+=j["items"]; n=j.get("next_page_params")
        if not n: break
        q="&"+"&".join(f"{k}={v}" for k,v in n.items())
    src=defaultdict(float); first={}
    for t in items:
        f=t["from"]["hash"].lower(); src[f]+=int(t["total"]["value"])/1e18; first[f]=t["timestamp"][:10]
    print(f"\n{w} [{info(w)}] inflows: {len(items)} transfers, {sum(src.values())/1e6:,.1f}M"+(" (truncated)" if len(items)>=1500 else ""))
    for s in sorted(src,key=lambda s:-src[s])[:6]:
        print(f"   {s} {src[s]/1e6:10,.2f}M first {first[s]}  [{info(s)}]")
