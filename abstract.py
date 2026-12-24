#!/usr/bin/env python3
"""Hippie DeFi Recovery Kit | Abstract recovery prototype v0.2 (read-only).
Python 3.10+; no dependencies, API keys, wallet connection or signing.
Usage: python3 abstract.py 0x... 0x... > report.json
The RPC and explorer receive queried public addresses. No addresses are embedded.
Balance discovery is not proof of recoverability; protocol positions need adapters.
"""
import os
import argparse
import collections
import concurrent.futures
import decimal
import json
import re
import urllib.parse
import urllib.request
from transport import tls

RPC = os.getenv("RPC_2741","https://api.mainnet.abs.xyz")
EXPLORER = "https://block-explorer-api.mainnet.abs.xyz/api"
NATIVE = "0x000000000000000000000000000000000000800a"
CHAIN_ID = 2741
ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
PAGE_SIZE = 100
MAX_PAGES = 100
decimal.getcontext().prec = 90

def request(url, payload=None):
    req = urllib.request.Request(url, data=None if payload is None else json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "HippieRecoveryKit/0.2"})
    with urllib.request.urlopen(req, timeout=25, context=tls()) as response:
        return json.load(response)

def rpc(method, params):
    result = request(RPC, {"jsonrpc":"2.0","id":1,"method":method,"params":params})
    if "error" in result or "result" not in result:
        raise RuntimeError(str(result.get("error", result)))
    return result["result"]

def explorer(address, action):
    rows = []
    for page in range(1, MAX_PAGES+1):
        params = dict(module="account",action=action,address=address,
                      page=page,offset=PAGE_SIZE,startblock=0,endblock=999999999)
        data = request(EXPLORER+"?"+urllib.parse.urlencode(params))
        result = data.get("result")
        if not isinstance(result,list) or (data.get("status") != "1" and result):
            raise RuntimeError(f"{action}: {data.get('message')}: {str(result)[:160]}")
        if data.get("status") != "1" and not result and "no" not in str(data.get("message","")).lower():
            raise RuntimeError(f"{action}: {data.get('message')}")
        rows.extend(result)
        if len(result) < PAGE_SIZE:
            return rows
        if page > 1 and rows[-PAGE_SIZE:] == rows[-2*PAGE_SIZE:-PAGE_SIZE]:
            raise RuntimeError(f"{action}: pagination repeated a page")
    raise RuntimeError(f"{action}: pagination limit reached")

def units(value, decimals=18):
    return format(decimal.Decimal(value) / decimal.Decimal(10)**decimals, "f")

def call(contract, data, block):
    return rpc("eth_call", [{"to":contract,"data":data},block])

def scan(address, block):
    out = {"wallet":address,"chain_id":CHAIN_ID,"rpc_block":int(block,16),
           "native_eth":None,"erc20":[],"nft_candidates":[],"interactions":[],
           "history_counts":{},"errors":{},"protocol_recovery":"not evaluated"}
    try:
        out["native_eth"] = units(int(rpc("eth_getBalance",[address,block]),16))
        out["nonce"] = int(rpc("eth_getTransactionCount",[address,block]),16)
    except Exception as exc:
        out["errors"]["rpc"] = str(exc)
    actions=["txlist","tokentx","addresstokenbalance","tokennfttx"]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures={a:pool.submit(explorer,address,a) for a in actions}
        data={}
        for action, future in futures.items():
            try:
                data[action]=future.result()
                out["history_counts"][action]=len(data[action])
            except Exception as exc:
                out["errors"][action]=str(exc)
                data[action]=[]
    grouped=collections.defaultdict(collections.Counter)
    for tx in data["txlist"]:
        dest=tx.get("to","")
        if tx.get("from","").lower()==address.lower() and ADDRESS.fullmatch(dest) and dest.lower()!=address.lower() and tx.get("input","") not in ("","0x"):
            grouped[dest.lower()][tx["input"][:10]]+=1
    out["interactions"]=[{"contract":k,"selectors":dict(v),"status":"unreviewed"} for k,v in sorted(grouped.items())]
    for token in data["addresstokenbalance"]:
        contract=token.get("TokenAddress","")
        if not ADDRESS.fullmatch(contract) or contract.lower()==NATIVE:
            continue
        divisor=token.get("TokenDivisor")
        if divisor is None or divisor=="":
            continue  # non-fungible / unspecified, resolved from NFT history below
        entry={"contract":contract,"symbol":token.get("TokenSymbol"),"verified":False}
        try:
            decimals=int(divisor)
            if not 0<=decimals<=255: raise ValueError("invalid token decimals")
            actual=int(call(contract,"0x70a08231"+address[2:].lower().zfill(64),block),16)
            entry.update(raw=str(actual),amount=units(actual,decimals),verified=True)
        except Exception as exc:
            entry["error"]=str(exc)
        out["erc20"].append(entry)
    # Check the final transfer state per ERC-721 candidate; verify incoming owner via ownerOf.
    nft={}
    for event in data["tokennfttx"]:
        contract=event.get("contractAddress","")
        tid=event.get("tokenID")
        if not ADDRESS.fullmatch(contract) or tid is None: continue
        key=(contract.lower(),str(tid))
        item=nft.setdefault(key,{"contract":contract,"token_id":str(tid),"in":0,"out":0})
        if event.get("to","").lower()==address.lower(): item["in"]+=1
        if event.get("from","").lower()==address.lower(): item["out"]+=1
    for item in nft.values():
        if item["in"]<=item["out"]: continue
        try:
            tid=int(item["token_id"])
            owner=call(item["contract"],"0x6352211e"+format(tid,"064x"),block)
            item["ownership_verified"]=owner[-40:].lower()==address[2:].lower()
        except Exception as exc:
            item["ownership_verified"]=False
            item["error"]=str(exc)
        out["nft_candidates"].append(item)
    return out

# Myriad Abstract AMM, documented deployment and Polkamarkets V3_4 ABI:
# https://docs.myriad.markets/builders/myriad-api-reference
# https://github.com/Polkamarkets/polkamarkets-js/blob/main/abis/PredictionMarketV3_4.json
MYRIAD = "0x3e0f5f8f5fb043abfa475c0308417bF72c463289".lower()
USDC_E = "0x84a71ccd554cc1b02749b35d22f684cc8ec987e1"
MYRIAD_API = "https://api-v2.myriadprotocol.com"
MARKET_SELECTORS = set(("422f1043","1281311d","b02ed3db","ac68a748","5e648eff",
    "ec93f0f5","677bd9ff","757f0135","daaa14a3","857620e1","3620875e","d450deca"))
MAX_MARKETS = 100

def word(i):
    if not isinstance(i,int) or not 0 <= i < 2**256:
        raise ValueError("Invalid uint256")
    return format(i,"064x")

def words(h):
    if not isinstance(h,str) or not re.fullmatch(r"0x(?:[0-9a-fA-F]{64})*",h):
        raise ValueError("Malformed ABI data")
    return [int(h[i:i+64],16) for i in range(2,len(h),64)]

def market_ids_from_history(txs, address):
    ids=set()
    for t in txs:
        d=t.get("input","")
        if (t.get("from","").lower()==address.lower() and
            t.get("to","").lower()==MYRIAD and str(t.get("isError"))=="0" and
            len(d)>=74 and d[2:10].lower() in MARKET_SELECTORS):
            ids.add(int(d[10:74],16))
    return ids

def api_market_ids(address):
    """Only candidate IDs; never trust API claim amounts or calldata."""
    ids=set()
    for page in range(1,MAX_PAGES+1):
        q=urllib.parse.urlencode(dict(network_id=CHAIN_ID,token_address=USDC_E,
                                     page=page,limit=100,min_shares=0.1))
        data=request(MYRIAD_API+"/users/"+address+"/portfolio?"+q)
        items=data.get("data")
        if not isinstance(items,list): raise ValueError("Unexpected Myriad API response")
        for p in items:
            if (p.get("networkId")==CHAIN_ID and str(p.get("token","")).lower()==USDC_E
                    and (p.get("winningsToClaim") is True or p.get("voidedWinningsToClaim") is True)
                    and float(p.get("value") or 0)>=0.1):
                ids.add(int(p["marketId"]))
        if not data.get("pagination",{}).get("hasNext"): return ids
    raise RuntimeError("Myriad API pagination limit reached")

def trace_payout(node,address):
    """Count only successful direct USDC.e CALLs, never nested DELEGATECALLs."""
    if not isinstance(node,dict) or node.get("error") or node.get("revertReason"):
        return 0
    total=0
    d=node.get("input","")
    output=node.get("output")
    if (str(node.get("type","")).lower()=="call" and
        str(node.get("to","")).lower()==USDC_E and
        str(node.get("from","")).lower()==MYRIAD and
        isinstance(d,str) and re.fullmatch(r"0xa9059cbb[0-9a-fA-F]{128}",d)
        and d[10:74].lower()==address[2:].lower().zfill(64) and
        isinstance(output,str) and output.startswith("0x") and len(output)==66
        and int(output,16)==1):
        total+=int(d[74:138],16)
    for child in node.get("calls") or []:
        total+=trace_payout(child,address)
    return total

def verify_claim(address,market,outcome,voided,block):
    data="0x"+("ec93f0f5"+word(market)+word(outcome) if voided else "677bd9ff"+word(market))
    # No signatures, approvals, or broadcasts. 'from' is only the eth_call simulation context.
    tx=dict(from_=address,to=MYRIAD,data=data,value="0x0")
    tx["from"]=tx.pop("from_")
    try:
        rpc("eth_call",[tx,block])
    except Exception as exc:
        return {"market_id":market,"outcome_id":outcome,"status":"simulation_failed","detail":str(exc)}
    try:
        trace=rpc("debug_traceCall",[tx,block,{"tracer":"callTracer"}])
        raw=trace_payout(trace,address)
        if raw>0:
            return dict(market_id=market,outcome_id=outcome,
                claim_type="voided" if voided else "winnings",
                draft=dict(to=MYRIAD,chainId=2741,data=data,value="0x0",recipient=address),status="payout_confirmed_in_simulation",token="USDC.e",
                simulated_payout=units(raw,6),raw_payout=str(raw),block=int(block,16))
        return {"market_id":market,"outcome_id":outcome,"status":"payout_not_proven"}
    except Exception as exc:
        return {"market_id":market,"outcome_id":outcome,"status":"trace_unavailable","detail":str(exc)}

def check_market(address,market,block):
    try:
        d=words(call(MYRIAD,"0xbfacba3d"+word(market),block))
        if len(d)!=6 or d[0]!=2:
            return []
        alt=words(call(MYRIAD,"0x1d7920aa"+word(market),block))
        if len(alt)!=9 or "0x"+format(alt[3],"040x")!=USDC_E:
            return []
        shares=words(call(MYRIAD,"0xb31eb895"+word(market)+address[2:].lower().zfill(64),block))
        if len(shares)<3 or shares[1]!=64 or shares[2]!=len(shares)-3:
            raise ValueError("Unexpected shares ABI")
        outcomes=shares[3:]
        if d[5]==2**256-1: # voided outcome (-1)
            return [verify_claim(address,market,i,True,block) for i,s in enumerate(outcomes) if s>0]
        if d[5]>=len(outcomes) or not outcomes[d[5]]: return []
        status=words(call(MYRIAD,"0x2c2aa24e"+word(market)+address[2:].lower().zfill(64),block))
        if len(status)!=5: raise ValueError("Unexpected claim status ABI")
        return [verify_claim(address,market,d[5],False,block)] if status[0]==1 and status[1]==0 else []
    except Exception as exc:
        return [{"market_id":market,"status":"market_check_failed","detail":str(exc)}]

def scan_myriad(address,block,txs=None,history_only=False,explicit_ids=(),explicit_only=False):
    result=dict(protocol="Myriad",contract=MYRIAD,collateral="USDC.e",sources=[],errors={},positions=[])
    ids=set(explicit_ids)
    if explicit_ids: result["sources"].append("explicit_market_ids")
    # Optional API is discovery only. Fallback works without protocol-operated API.
    if not history_only and not explicit_only:
        try:
            ids.update(api_market_ids(address))
            result["sources"].append("myriad_api_candidates")
        except Exception as exc:
            result["errors"]["myriad_api"]=str(exc)
            history_only=True
    if history_only and not explicit_only:
        try:
            if txs is None: txs=explorer(address,"txlist")
            ids.update(market_ids_from_history(txs,address))
            result["sources"].append("explorer_direct_transactions")
        except Exception as exc:
            result["errors"]["history"]=str(exc)
    if len(ids)>MAX_MARKETS:
        result["errors"]["limit"]=f"Only first {MAX_MARKETS} of {len(ids)} markets checked"
    market_ids=sorted(ids)[:MAX_MARKETS]
    result["candidate_markets"]=len(market_ids)
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for items in pool.map(lambda m:check_market(address,m,block),market_ids):
            result["positions"].extend(items)
    result["confirmed_payout"]=units(sum(int(p["raw_payout"]) for p in result["positions"]
        if p.get("status")=="payout_confirmed_in_simulation"),6)
    result["limitations"]=["USDC.e winning and voided outcome shares only",
        "No liquidity or fee claims yet; direct transaction fallback can miss relayed positions",
        "API discovery filters estimated payouts below 0.1 USDC.e (dust); use --history-only or --market for additional candidates",
        "Payout is simulated on Abstract L2, not bridged off the chain; no transaction broadcast"]
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("addresses",nargs="+",help="public Abstract addresses only")
    parser.add_argument("--myriad-only",action="store_true",help="Only run Myriad recovery adapter")
    parser.add_argument("--history-only",action="store_true",help="Discover Myriad market IDs from direct explorer history, not Myriad API")
    parser.add_argument("--market",type=int,action="append",default=[],help="Optional additional Myriad market IDs to check")
    parser.add_argument("--explicit-only",action="store_true",help="Only check the market IDs passed via --market")
    args=parser.parse_args()
    if args.explicit_only and not args.market: parser.error("--explicit-only requires --market")
    addresses=list(dict.fromkeys(a.lower() for a in args.addresses))
    if any(not ADDRESS.fullmatch(a) for a in addresses):
        parser.error("Expected public 20-byte EVM addresses (0x + 40 hex characters).")
    chain=int(rpc("eth_chainId",[]),16)
    if chain!=CHAIN_ID: raise SystemExit("Unexpected chain ID")
    block=rpc("eth_blockNumber",[])
    reports=[]
    for a in addresses:
        report={"wallet":a,"chain_id":CHAIN_ID} if args.myriad_only else scan(a,block)
        report["myriad"]=scan_myriad(a,block,history_only=args.history_only,explicit_ids=args.market,explicit_only=args.explicit_only)
        reports.append(report)
    print(json.dumps({"version":"0.2","read_only":True,"rpc":RPC,"explorer":EXPLORER,
        "limitations":["Myriad USDC.e only; other DeFi protocols not evaluated",
        "Explorer history may lag the RPC block; NFT history is not exhaustive for ERC-1155",
        "Token values and bridge availability are not evaluated"],"wallets":reports},indent=2))
if __name__=="__main__":
    main()
