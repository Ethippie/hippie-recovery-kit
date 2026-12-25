"""Read-only, block-pinned portfolio checks."""
from abstract import word,units
from concurrent.futures import ThreadPoolExecutor
from discovery import address

MULTI='0xca11bde05977b3631167028862be2a173976ca11'


def batch(n, calls, notes, size=80, retry=True):
    """Multicall3.tryAggregate(false, calls). A revert affects only that entry."""
    out=[]
    for start in range(0,len(calls),size):
        group=calls[start:start+size]
        offsets=payload=''
        for contract,data in group:
            assert address(contract)
            offsets+=word(32*len(group)+len(payload)//2)
            payload+=word(int(contract,16))+word(64)+word(len(data)//2)+data.ljust((len(data)+63)//64*64,'0')
        call='bce38bd7'+word(0)+word(64)+word(len(group))+offsets+payload
        try:
            result=n.call(MULTI,call)
            if result[:2]!=[32,len(group)]:
                raise ValueError('Malformed multicall header')
            chunk=[]
            for j in range(len(group)):
                pos=2+result[2+j]//32
                ok,offset,length=result[pos:pos+3]
                if offset!=64 or ok not in (0,1) or pos+3+(length+31)//32>len(result):
                    raise ValueError('Malformed multicall tuple')
                chunk.append(result[pos+3:pos+3+length//32] if ok and length%32==0 and length else None)
            out.extend(chunk)
        except Exception as exc:
            if retry and len(group)>12:
                out.extend(batch(n,group,notes,max(12,len(group)//2),False))
                continue
            notes.append(f'Batch of {len(group)} checks failed: {str(exc)[:90]}')
            out.extend([None]*len(group))
    return out

import json
import os
import time
from pathlib import Path
from decimal import Decimal
from functools import lru_cache
from urllib.request import Request
from urllib.parse import urlencode
from transport import tls

REG=json.loads(Path(__file__).with_name('networks.json').read_text())
FACTORY='0xd394e9cc20f43d2651293756f8d320668e850f1b'
CHEF='0x41210a7c9853da7a65cad516c32c25fa5c7eb0b0'
VERANTA='0x944766f715b51967e56afde5f0aa76ceacc9e7f9'
VERANTA_STAKING='0xd546040f08e6b3a4f1d21683b9bd9935d73bd9e9'
AVNT='0x696f9436b67233384889472cd7cd58a6fb5df4f1'
# Symbiotic DefaultCollateralFactory and VaultFactory on Ethereum.
# https://github.com/DefiLlama/DefiLlama-Adapters/blob/main/projects/symbiotic/index.js
SYMBIOTIC_COLLATERAL='0x1bc8fcfbe6aa17e4a7610f51b888f34583d202ec'
SYMBIOTIC_VAULTS='0xaeb6bdd95c502390db8f52c8909f703e9af6a346'
# Liquid staking receipts, not an additional balance on top of wallet holdings.
LIQUID_STAKING={
    '0x35fa164735182de50811e8e2e824cfb9b6118ac2':('ether.fi','eETH'),
    '0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee':('ether.fi','weETH'),
    '0xae7ab96520de3a18e5e111b5eaab095312d7fe84':('Lido','stETH'),
    '0x7f39c581f595b53c5cb19bd0b3f8da6c935e2ca0':('Lido','wstETH'),
}
# Fuel Points Phase 1 pre-deposit proxy (Ethereum L1).
# https://paragraph.com/@fuel-labs-2/introducing-the-fuel-points-program
# https://github.com/FuelLabs/verified-assets/blob/main/ASSETS.md (Ethereum L1)
# Verified implementation ABI: 0xd2F5Cc4A954fE75c736aF92c2974C746F0229DDF
FUEL_PREDEPOSIT='0x19b5cc75846bf6286d599ec116536a333c4c2c14'
ZERO='0x'+'0'*40
FUEL_ASSETS={
    ZERO: ('ETH',18),
    '0xc02aaa39b223fe8d0a0e5c4f27ead9083c756cc2': ('WETH',18),
    '0xcd5fe23c85820f7b72d0926fc9b05b43e359b7ee': ('weETH',18),
    '0xa1290d69c65a6fe4df752f95823fae25cb99e5a7': ('rsETH',18),
    '0xae78736cd615f374d3085123a210448e74fc6393': ('rETH',18),
    '0xa2e3356610840701bdf5611a53974510ae27e2e1': ('wbETH',18),
    '0x7a4effd87c2f3c55ca251080b1343b605f327e3a': ('rstETH',18),
    '0x5fd13359ba15a84b76f7f87568309040176167cd': ('amphrETH',18),
    '0x4041381e947cfd3d483d67a25c6aa9dc924250c5': ('Manta mBTC',18),
    '0x8cdf550c04bc9b9f10938368349c9c8051a772b6': ('Manta mETH',18),
    '0x3f24e1d7a973867fc2a03fe199e5502514e0e11e': ('Manta mUSD',18),
    '0xf469fbd2abcd6b9de8e169d128226c0fc90a012e': ('pumpBTC',8),
    '0xc96de26018a54d51c097160568752c4e3bd6c364': ('FBTC',8),
    '0x7a56e1c57c7475ccf742a1832b028f0456652f97': ('SolvBTC',18),
    '0xd9d920aa40f578ab794426f5c90f6c731d159def': ('SolvBTC.BBN',18),
    '0xd5f7838f5c461feff7fe49ea5ebaf7728bb0adfa': ('Mantle mETH',18),
    '0x83f20f44975d03b1b09e64809b757c47f942beea': ('sDAI',18),
    '0xdac17f958d2ee523a2206206994597c13d831ec7': ('USDT',6),
    '0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48': ('USDC',6),
    '0x4c9edd5852cd905f086c759e8383e09bff1e68b3': ('USDe',18),
    '0x9d39a5de30e57443bff2a8307a4256c8797a3497': ('sUSDe',18),
    '0x82f5104b23ff2fa54c2345f821dac9369e9e0b26': ('rsUSDe',18),
    '0x7f39c581f595b53c5cb19bd0b3f8da6c935e2ca0': ('wstETH',18),
    '0xbf5495efe5db9ce00f80364c8b423567e58d2110': ('ezETH',18),
    '0x8c9532a60e0e7c6bbd2b2c1303f63ace1c3e9811': ('pzETH',18),
    '0x84631c0d0081fde56deb72f6de77abbfb6a9f93a': ('Re7LRT',18),
    '0xbeef69ac7870777598a04b2bd4771c71212e6abc': ('steakLRT',18),
}
PENDLE='https://api-v2.pendle.finance/core/v1/'
SLUG={1:'ethereum',42161:'arbitrum',43114:'avax',8453:'base',5000:'mantle',
      534352:'scroll',56:'bsc',137:'polygon',10:'optimism',59144:'linea',146:'sonic'}


def addr(v):
    if not 0<v<2**160:
        raise ValueError('Invalid address word')
    return '0x'+word(v)[-40:]


def pad(c):
    return word(int(c,16))


def array(v):
    if not v or len(v)<2 or v[0]!=32 or v[1]!=len(v)-2:
        raise ValueError('Invalid list response')
    return [addr(x) for x in v[2:]]


def balances(n, wallet, contracts, notes):
    contracts=list(dict.fromkeys(contracts))
    result=batch(n,[(c,'70a08231'+pad(wallet)) for c in contracts],notes,120)
    if any(not x or len(x)!=1 for x in result):
        notes.append('Some balance calls unavailable or unsupported.')
    return {c:x[0] for c,x in zip(contracts,result) if x and len(x)==1 and x[0]}


def attempt(notes, label, fn, default=None):
    try:
        return fn()
    except Exception as exc:
        notes.append(label+' incomplete ('+type(exc).__name__+')')
        return default


def row(protocol,c,title,amount,guide,**fields):
    return dict(kind='Portfolio',protocol=protocol,contract=c,title=title,
                amount=amount,status='Balance verified',guide=guide,**fields)


def arbswap(n,a,notes,report):
    count=n.value(FACTORY,'574f2ba3')
    if count>500:
        notes.append('Arbswap limited to first 500 pairs.')
    calls=[(FACTORY,'1e3dd18b'+word(i)) for i in range(min(count,500))]
    pairs=[addr(x[0]) for x in batch(n,calls,notes) if x and len(x)==1 and 0<x[0]<2**160]
    if len(pairs)!=count:
        notes.append('Arbswap pair list incomplete.')
    report['Arbswap pairs']=len(pairs)
    return balances(n,a,pairs,notes)


def pair_details(n,c,b):
    # The factory enumerated this LP. No router or approval is needed to price it.
    t0,t1,supply,reserves=batch(n,[(c,s) for s in
        ('0dfe1681','d21220a7','18160ddd','0902f1ac')],[])
    if not all((t0,t1,supply,reserves)) or len(reserves)!=3 or not 0<b<=supply[0]:
        return
    tokens=[addr(t0[0]),addr(t1[0])]
    if tokens[0]==tokens[1]:
        return
    meta=batch(n,[(t,sig) for t in tokens for sig in ('313ce567','95d89b41')],[])
    if not all(meta) or max(meta[0][0],meta[2][0])>36:
        return
    parts=[units(reserves[j]*b//supply[0],meta[2*j][0]) for j in range(2)]
    return dict(kind='V2 LP',contract=c,protocol='Arbswap',factory=FACTORY,
                title=' / '.join(n.symbol(t,meta[2*j+1]) for j,t in enumerate(tokens)),
                tokens=tokens,parts=parts,amount=' + '.join(parts),lp_raw=str(b),
                status='Estimated share',guide='Verify both assets and pool liquidity. No exit simulated.')


def farm(n,a,c,name,notes,rows,report,ids=None):
    count=n.value(c,'081e3eda')
    if count>128:
        notes.append(name+' limited to 128 pools.')
    pids=list(range(min(count,128))) if ids is None else sorted(i for i in ids if i<count)[:128]
    info=batch(n,[(c,'93f1a40b'+word(i)+pad(a)) for i in pids],notes)
    report[name+' farm pools']=report.get(name+' farm pools',0)+sum(bool(v) for v in info)
    if not all(info):
        notes.append(name+' userInfo incomplete.')
    for i,v in zip(pids,info):
        if not v or len(v)<2 or not v[0]:
            continue
        p,lp=batch(n,[(c,'1526fe27'+word(i)),(c,'78ed5d1f'+word(i))],notes)
        token=addr((lp or p)[0]) if (lp or p) and 0<(lp or p)[0]<2**160 else None
        title='Pool #'+str(i)
        amount=str(v[0])+' raw'
        if token:
            amount=n.amount(token,v[0])+' '+n.symbol(token)
        entry=row(name,c,title,amount,'Staked balance. Review pool rules, locks and rewards before unstaking. No transaction prepared.',pool_id=i,lp_token=token,staked_raw=str(v[0]))
        if ids is not None:
            entry['status']='Unverified farm interface'
            entry['candidate']=True
        rows.append(entry)
        reward=batch(n,[(c,s+word(i)+pad(a)) for s in ('2f607fdd','4e86b808','c4a27f54','98969e82')],notes)
        for x in reward:
            if x and len(x)==1 and x[0]:
                entry['pending_raw']=str(x[0])
                break


def stargate(n,a,r,notes,rows,report):
    pools=r['pools']
    held=balances(n,a,pools,notes)
    report['Stargate V1 pools']=len(pools)
    for c,b in held.items():
        item=row('Stargate',c,'V1 · '+pools[c],n.amount(c,b)+' LP',
                 'Check the source-chain pool and available liquidity. LP conversion is an estimate, not a withdrawal simulation.',lp_raw=str(b))
        rows.append(item)
        asset,converted=batch(n,[(c,'fc0c546a'),(c,'f6cd35ee'+word(b))],notes)
        if asset and converted and 0<asset[0]<2**160:
            t=addr(asset[0])
            item.update(tokens=[t],underlying_raw=str(converted[0]),amount=n.amount(t,converted[0])+' '+pools[c])
    staking=r.get('staking')
    if not staking:
        return
    tokens=array(n.call(staking,'9d63848a'))
    if len(tokens)>100:
        notes.append('Stargate V2 limited to 100 pools.')
    tokens=tokens[:100]
    report['Stargate V2 pools']=len(tokens)
    values=batch(n,[(staking,'f7888aec'+pad(t)+pad(a)) for t in tokens]+[(t,'70a08231'+pad(a)) for t in tokens],notes)
    for j,(token,x) in enumerate(zip(tokens*2,values)):
        if not x:
            notes.append('Stargate V2 check incomplete.')
        elif x[0]:
            locked=j<len(tokens)
            rows.append(row('Stargate',staking if locked else token,'V2 · '+('Staked' if locked else 'LP'),
                n.amount(token,x[0])+' '+n.symbol(token),'Review Stargate staking and local redemption liquidity separately.',lp_token=token,lp_raw=str(x[0])))


def euler(n,a,r,notes,rows,report,deep):
    factory=r['euler']
    vaults=set()
    for x in batch(n,[(r['evc'],sig+pad(a)) for sig in ('a4d25d1e','fd6046d7')],notes):
        if x:
            vaults.update(array(x))
        else:
            notes.append('Euler account lookup incomplete.')
    if deep:
        count=n.value(factory,'0a68b7ba')
        if count>2000:
            notes.append('Euler factory limited to 2000 vaults.')
        for lo in range(0,min(count,2000),500):
            data=n.call(factory,'c0e96df6'+word(lo)+word(min(count,lo+500)))
            vaults.update(array(data))
    report['Euler vaults']=len(vaults)
    for c,b in balances(n,a,sorted(vaults),notes).items():
        item=row('Euler',c,'Vault shares',str(b)+' raw','Review collateral, debt and vault liquidity in Euler. No withdrawal simulated.',shares_raw=str(b))
        rows.append(item)
        asset,value=batch(n,[(c,'38d52e0f'),(c,'07a2d13a'+word(b))],notes)
        if asset and value and asset[0]:
            t=addr(asset[0])
            item.update(title=n.symbol(t),tokens=[t],amount=n.amount(t,value[0]),underlying_raw=str(value[0]))


@lru_cache(maxsize=32)
def indexed(wallet,minute,fetch):
    return fetch(PENDLE+'dashboard/positions/database/'+wallet)['positions']


def pendle(n,a,notes,rows,fetch,report,deep=False):
    count=0
    for chain in indexed(a,int(time.time()/120),fetch):
        if int(chain['chainId'])!=n.i:
            continue
        candidates=chain.get('openPositions',[])
        if deep:
            candidates=candidates+chain.get('closedPositions',[])[:20]
        markets=list(dict.fromkeys(address(str(p.get('marketId','')).split('-')[-1])
                                    for p in candidates))
        if len(markets)>50:
            notes.append('Pendle discovery limited to 50 indexed markets.')
        for market in markets[:50]:
            if not market:
                continue
            def check():
                nonlocal count
                sy,pt,yt=map(addr,n.call(market,'2c8ce6bc'))
                held=balances(n,a,[market,pt,yt,sy],notes)
                count+=1
                guide='Check market expiry and available redemption in Pendle. No exit simulated.'
                lp=None
                for t,kind in [(market,'LP'),(pt,'PT'),(yt,'YT'),(sy,'SY')]:
                    if not held.get(t) or any(x['contract']==t for x in rows):
                        continue
                    item=row('Pendle V2',t,kind+' · '+n.symbol(pt),
                             n.amount(t,held[t])+' '+kind,guide,market=market,raw=str(held[t]))
                    rows.append(item)
                    if kind=='LP':
                        lp=item
                if lp:
                    def underlying():
                        state=n.call(market,'794052f3'+word(0))
                        total_pt,total_sy,total_lp=state[:3]
                        if not total_lp or held[market]>total_lp or min(total_pt,total_sy)<0:
                            raise ValueError('Invalid market state')
                        pt_share=total_pt*held[market]//total_lp
                        sy_share=total_sy*held[market]//total_lp
                        asset=sy
                        sy_name=n.symbol(sy)
                        # Preview conversion to the yield token when supported.
                        try:
                            token=addr(n.value(sy,'76d5de85'))
                            converted=n.value(sy,'cbe52ae3'+pad(token)+word(sy_share))
                            if converted>0:
                                asset,sy_share,sy_name=token,converted,n.symbol(token)
                        except Exception:
                            pass
                        parts=[n.amount(pt,pt_share)+' '+n.symbol(pt),
                               n.amount(asset,sy_share)+' '+sy_name]
                        lp.update(amount=' + '.join(parts),parts=parts,tokens=[pt,asset],
                                  underlying_estimate=True,status='Estimated LP share')
                    attempt(notes,'Pendle LP share',underlying)
                if lp or deep:
                    def rewards():
                        tokens=array(n.call(market,'c4f59f9b'))
                        if not tokens:
                            return
                        values=n.call(market,'9262187b'+pad(a),a)
                        if values[:2]!=[32,len(tokens)] or len(values)!=2+len(tokens):
                            raise ValueError('Invalid reward result')
                        rewards=[dict(token=t,amount=n.amount(t,v)+' '+n.symbol(t),raw=str(v))
                                 for t,v in zip(tokens,values[2:]) if v>0]
                        if not rewards:
                            return
                        target=lp
                        if target is None:
                            target=row('Pendle V2',market,'Rewards',
                                       ' + '.join(x['amount'] for x in rewards),guide,market=market)
                            rows.append(target)
                        target['rewards']=rewards
                        target['reward_amount']=' + '.join(x['amount'] for x in rewards)
                        target['reward_status']='Reward call returned amounts · payout unverified'
                    attempt(notes,'Pendle rewards',rewards)
            attempt(notes,'Pendle market',check)
    report['Pendle markets']=count


def registry_entities(n,factory,notes,report,label,limit):
    count=n.value(factory,'5cd8b15e')
    if count>limit:
        notes.append(f'{label} limited to {limit}/{count} entries.')
    values=batch(n,[(factory,'b42ba2a2'+word(i)) for i in range(min(count,limit))],notes)
    result=[]
    for v in values:
        if v and len(v)==1 and 0<v[0]<2**160:
            result.append(addr(v[0]))
    report[label]=len(result)
    if len(result)!=min(count,limit):
        notes.append(label+' registry incomplete.')
    return result


def symbiotic(n,a,notes,rows,report,deep):
    def collateral():
        entities=registry_entities(n,SYMBIOTIC_COLLATERAL,notes,report,'Symbiotic collateral contracts',300)
        for c,b in balances(n,a,entities,notes).items():
            def add():
                asset=addr(n.value(c,'38d52e0f')); symbol=n.symbol(asset)
                rows.append(row('Symbiotic',c,'Default collateral · '+symbol,
                                n.amount(asset,b)+' '+symbol,
                                'Check collateral withdrawal rules in Symbiotic. No exit simulated.',
                                tokens=[asset],raw=str(b)))
            attempt(notes,'Symbiotic collateral details',add)
    attempt(notes,'Symbiotic collateral registry',collateral)
    if deep:
        def vaults():
            entities=registry_entities(n,SYMBIOTIC_VAULTS,notes,report,'Symbiotic vault contracts',500)
            results=batch(n,[(c,'59f769a9'+pad(a)) for c in entities],notes)
            for c,b in zip(entities,results):
                if not b or len(b)!=1 or not b[0]:
                    continue
                def add():
                    asset=addr(n.value(c,'d8dfeb45')); symbol=n.symbol(asset)
                    rows.append(row('Symbiotic',c,'Active vault deposit · '+symbol,
                                    n.amount(asset,b[0])+' '+symbol,
                                    'Review vault epochs, queued withdrawals and slashing. No exit simulated.',
                                    tokens=[asset],raw=str(b[0])))
                attempt(notes,'Symbiotic vault details',add)
            # Newer vaults expose ERC-4626 shares instead of activeBalanceOf.
            newer=[c for c,b in zip(entities,results) if b is None]
            for c,b in balances(n,a,newer,notes).items():
                def add():
                    asset=addr(n.value(c,'38d52e0f'))
                    assets=n.value(c,'07a2d13a'+word(b))
                    symbol=n.symbol(asset)
                    rows.append(row('Symbiotic',c,'Vault · '+symbol,
                                    n.amount(asset,assets)+' '+symbol,
                                    'Review vault epochs, queued withdrawals and slashing. No exit simulated.',
                                    tokens=[asset],shares_raw=str(b),underlying_raw=str(assets)))
                attempt(notes,'Symbiotic ERC-4626 vault details',add)
        attempt(notes,'Symbiotic vault registry',vaults)


def veranta_staking(n,a,notes,rows,report):
    held,total,stored=batch(n,[(VERANTA_STAKING,s) for s in
                               ('70a08231'+pad(a),'18160ddd','7e90d7ef'+pad(a))],notes)
    if any(v is None or len(v)!=1 for v in (held,total,stored)):
        notes.append('Veranta staking ledger incomplete.')
    stake=held[0] if held and len(held)==1 else 0
    rewards=stored[0] if stored and len(stored)==1 else 0
    if held and total and len(held)==len(total)==1:
        pending=batch(n,[(VERANTA_STAKING,'c4b3f43a'+pad(a)+word(stake)+word(total[0]))],notes)[0]
        if pending and len(pending)==1:
            rewards+=pending[0]
            report['Veranta pending rewards']=True
        else:
            notes.append('Veranta newly accrued rewards unavailable.')
    if stake or rewards:
        parts=([units(stake,18)+' AVNT'] if stake else [])+([units(rewards,18)+' AVNT rewards'] if rewards else [])
        item=row('Veranta',VERANTA_STAKING,'Staking and rewards',' + '.join(parts),
                 'Check unstaking and claim rules in Veranta. No exit simulated.',
                 tokens=[AVNT]*len(parts),parts=parts,staked_raw=str(stake),pending_raw=str(rewards))
        if rewards:
            item['reward_amount']=units(rewards,18)+' AVNT'
            item['reward_status']='Estimated accrued rewards · payout unverified'
        rows.append(item)
    report['Veranta staking']=sum(v is not None and len(v)==1 for v in (held,total,stored))


def liquid_staking(n,a,notes,rows,report):
    for c,b in balances(n,a,list(LIQUID_STAKING),notes).items():
        name,symbol=LIQUID_STAKING[c]
        rows.append(row(name,c,'Liquid staking · '+symbol,units(b,18)+' '+symbol,
                        'Receipt token already held in the wallet, not an additional deposit. Review redemption rules and liquidity. No exit simulated.',
                        tokens=[c],raw=str(b),wallet_receipt=True))
    report['Liquid staking receipts']=len(LIQUID_STAKING)


def fuel_predeposits(n,a,notes,rows,report):
    """Read the Phase 1 deposit ledger, independently of wallet token balances."""
    if n.i != 1:
        return
    assets=list(FUEL_ASSETS)
    results=batch(n,[(FUEL_PREDEPOSIT,'d4fac45d'+pad(a)+pad(t)) for t in assets],notes)
    checked=0
    for t,b in zip(assets,results):
        if b is None or len(b)!=1 or not 0<=b[0]<2**240:
            continue
        checked+=1
        if not b[0]:
            continue
        symbol,decimals=FUEL_ASSETS[t]
        item=row('Fuel',FUEL_PREDEPOSIT,'Legacy pre-deposit · '+symbol,
                 units(b[0],decimals)+' '+symbol,
                 'Legacy Fuel Points Phase 1 deposit on Ethereum. On Etherscan, inspect '
                 'the verified proxy and its withdraw(token, to, amount) method. '
                 'Verify your own recipient, the raw amount, and payout in your wallet. No automatic exit.',
                 tokens=[t],raw=str(b[0]),
                 withdrawal_parameters={'token':t,'to':a,'amount':str(b[0])})
        item['status']='Deposit balance verified'
        rows.append(item)
        try:
            tx={'from':a,'to':FUEL_PREDEPOSIT,
                'data':'0x7bdbd122'+pad(t)+pad(a)+word(b[0])}
            if n.rpc('eth_call',[tx,n.block])!='0x':
                raise ValueError('Unexpected withdraw response')
            item['status']='Withdraw call passed · payout unverified'
        except Exception:
            item['reason']='Withdrawal simulation unavailable or reverted. Do not treat this balance as a confirmed payout.'
    report['Fuel predeposit assets']=checked
    if checked!=len(assets):
        notes.append(f'Fuel pre-deposit checks incomplete: {checked}/{len(assets)} assets.')

def classify(n,a,market,notes,deep,fetch):
    rows,report,known=[],{},{}
    r=REG.get(str(n.i),{})
    def aave():
        tokens=market['tokens']
        debts={t['debt']:t for t in tokens.values() if t.get('debt')}
        issues=[]
        hits=balances(n,a,list(tokens)+list(debts),issues)
        notes.extend(issues)
        if issues:
            report['Aave partial']=True
        report['Aave reserves']=len(tokens)
        for c,b in hits.items():
            if c in tokens:
                known[c]=b
            else:
                meta=debts[c]
                rows.append(row('Aave V3',c,'Debt · '+meta['symbol'],units(b,meta['decimals']),
                                'Check health factor and repayment requirements.',liability=True))
    jobs=[]
    if n.i==1:
        jobs.extend([('Fuel',lambda:fuel_predeposits(n,a,notes,rows,report)),
                     ('Symbiotic',lambda:symbiotic(n,a,notes,rows,report,deep)),
                     ('Liquid staking',lambda:liquid_staking(n,a,notes,rows,report))])
    if n.i==42161:
        jobs.extend([('Arbswap',lambda:known.update(arbswap(n,a,notes,report))),
                     ('Arbswap farms',lambda:farm(n,a,CHEF,'Arbswap',notes,rows,report))])
    if n.i==8453:
        jobs.extend([('Veranta vault',lambda:known.update(balances(n,a,[VERANTA],notes))),
                     ('Veranta staking',lambda:veranta_staking(n,a,notes,rows,report))])
    if market:
        jobs.append(('Aave',aave))
    if r.get('pools'):
        jobs.append(('Stargate',lambda:stargate(n,a,r,notes,rows,report)))
        for c in r['farms']:
            jobs.append(('Stargate farm',lambda c=c:farm(n,a,c,'Stargate',notes,rows,report)))
    if r.get('reul'):
        def reward():
            token=r['reul']
            b=n.value(token,'70a08231'+pad(a))
            if b:
                rows.append(row('Euler',token,'Reward · rEUL',units(b,18)+' rEUL',
                                'Already in the wallet. Check vesting in Euler before redeeming.',reward=True,raw=str(b)))
        jobs.append(('Euler rEUL',reward))
    if r.get('euler'):
        jobs.append(('Euler',lambda:euler(n,a,r,notes,rows,report,deep)))
    if n.i in SLUG or deep:
        jobs.append(('Pendle',lambda:pendle(n,a,notes,rows,fetch,report,deep)))
    with ThreadPoolExecutor(5) as pool:
        futures=[pool.submit(attempt,notes,label,fn) for label,fn in jobs]
        for future in futures:
            future.result()
    return rows,report,known


DEBANK={1:'eth',10:'op',42161:'arb',43114:'avax',8453:'base',137:'matic',56:'bsc',
        5000:'mnt',534352:'scrl',59144:'linea',100:'xdai',324:'era',146:'sonic',2741:'abs'}


def indexed_protocols(i,a):
    """External report only. Never take transaction targets or links from this feed."""
    key=os.environ.get('DEBANK_ACCESS_KEY')
    if not key or i not in DEBANK:
        return []
    query=urlencode({'id':a,'chain_id':DEBANK[i]})
    req=Request('https://pro-openapi.debank.com/v1/user/complex_protocol_list?'+query,
                headers={'AccessKey':key,'Accept':'application/json'})
    from urllib.request import build_opener,HTTPRedirectHandler,HTTPSHandler
    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None
    with build_opener(NoRedirect(),HTTPSHandler(context=tls())).open(req,timeout=10) as response:
        entries=json.loads(response.read(4000000))
    if not isinstance(entries,list):
        raise ValueError('Index unavailable')
    output=[]
    for protocol in entries:
        if protocol.get('chain')!=DEBANK[i]:
            continue
        for pos in protocol.get('portfolio_item_list',[]):
            stats=pos.get('stats') or {}
            detail=pos.get('detail') or {}
            item=dict(name=str(protocol.get('name','Unknown'))[:64],type=str(pos.get('name',''))[:40],
                      net_usd=stats.get('net_usd_value'),assets=[])
            for field in ('supply_token_list','borrow_token_list','reward_token_list','token_list'):
                for token in detail.get(field) or []:
                    item['assets'].append(dict(type=field.split('_')[0],symbol=str(token.get('symbol',''))[:24],
                                               amount=str(token.get('amount',''))[:48]))
            output.append(item)
    return output


def prices(i,rows,fetch):
    if i not in SLUG:
        return
    quotes=[]
    for item in rows:
        if item.get('liability') or item.get('usd'):
            continue
        assets=item.get('tokens',[])
        amounts=item.get('parts',[item['amount']])
        if not assets or len(assets)!=len(amounts) or item['kind'] not in ('V2 LP','Lending','Portfolio','ERC-4626'):
            continue
        try:
            values=[Decimal(x.split()[0]) for x in amounts if 'raw' not in x]
        except Exception:
            continue
        if len(values)==len(assets) and all(v.is_finite() and v>0 for v in values):
            quotes.append((item,[('coingecko:ethereum' if i==1 and t==ZERO else SLUG[i]+':'+t,v) for t,v in zip(assets,values)]))
    ids=list(dict.fromkeys(t for _,pairs in quotes for t,v in pairs))
    if not ids:
        return
    data=fetch('https://coins.llama.fi/prices/current/'+','.join(ids[:50]))['coins']
    for item,pairs in quotes:
        total=Decimal(0)
        for t,v in pairs:
            q=data.get(t)
            if not q or abs(time.time()-q['timestamp'])>3600 or q.get('confidence',1)<0.7:
                break
            total+=Decimal(str(q['price']))*v
        else:
            if total.is_finite() and total>0:
                item['usd']=format(total,'.2f') if total>=Decimal('.01') else '<0.01'
                item['price_source']='DefiLlama'


def history_farms(n,a,history,notes,rows,report):
    seen=set()
    for entry in history:
        c=entry['contract']
        if not entry.get('pids') or c in seen or c in [CHEF,*REG.get(str(n.i),{}).get('farms',[])]:
            continue
        if len(seen)>=8:
            notes.append('Additional farm candidates skipped after 8 contracts.')
            break
        seen.add(c)
        attempt(notes,'Farm interface',lambda:farm(n,a,c,'Possible farm',notes,rows,report,entry['pids']))


def history_staking(n,a,history,notes,rows,report,skip=()):
    """Candidate discovery only. Unknown contracts may implement misleading methods."""
    seen=set(skip)|{x['contract'] for x in rows}
    contracts=list(dict.fromkeys(x['contract'] for x in history
                                 if address(x['contract']) and x['contract'] not in seen))
    if len(contracts)>80:
        notes.append('Staking interface discovery limited to 80 historical contracts.')
    contracts=contracts[:80]
    probes=batch(n,[(c,s) for c in contracts for s in ('72f702f3','d1af0c7d')],notes)
    candidates=[]
    for i,c in enumerate(contracts):
        t,r=probes[2*i:2*i+2]
        if all(v and len(v)==1 and 0<v[0]<2**160 for v in (t,r)):
            candidates.append((c,addr(t[0]),addr(r[0])))
    values=batch(n,[(c,s+pad(a)) for c,_,_ in candidates for s in ('70a08231','008cc262')],notes)
    for i,(c,t,r) in enumerate(candidates):
        b,e=values[2*i:2*i+2]
        if not all(v and len(v)==1 for v in (b,e)) or not (b[0] or e[0]):
            continue
        def add():
            parts=[n.amount(token,v)+' '+n.symbol(token)+suffix
                   for token,v,suffix in ((t,b[0],' staked'),(r,e[0],' earned')) if v]
            item=row('Possible staking',c,'Historical staking contract',' + '.join(parts),
                     'Unverified interface. Confirm the protocol and token addresses independently. No exit simulated.',
                     candidate=True,staked_raw=str(b[0]),pending_raw=str(e[0]),tokens=[t,r])
            item['status']='Unverified staking interface'
            rows.append(item)
        attempt(notes,'Historical staking details',add)
    report['Historical staking interfaces']=len(contracts)


def record(out,c,label,data):
    entry=out.setdefault(c,dict(contract=c,label=label or 'Historical interaction'))
    if isinstance(data,str) and len(data)>=74 and data[:10].lower() in (
            '0xe2bbb158','0x441a3e70','0x8dbdbe6d','0x18fccc76','0x0ad58d2f','0xd1abb907'):
        try:
            pid=int(data[10:74],16)
        except ValueError:
            return
        if 0<=pid<10000 and pid not in entry.get('pids',[]):
            entry.setdefault('pids',[]).append(pid)


# Arbitrum One V2 fork, https://docs.arbswap.io/arbswap/contracts/smart-contracts
ARB_ROUTER='0xd01319f4b65b79124549de409d36f25e04b3e551'
ARB_PAIR='0x6e8aee8ed658fdcbbb7447743fdd98152b3453a0'
ARB_ASSETS=('0x82af49447d8a07e3bd95bd0d56f35241523fbab1',
            '0xff970a61a04b1ca14834a43f5de4533ebddb5cc8')


def arbswap_exit(n,wallet):
    """Read-only preflight. No client-supplied targets, recipient, or calldata."""
    if n.i!=42161:
        raise ValueError('Select Arbitrum One')
    started=int(time.time())
    pair,router=ARB_PAIR,ARB_ROUTER
    a,b=ARB_ASSETS
    checks=[(router,'c45a0155'),(pair,'c45a0155'),
            (FACTORY,'e6a43905'+pad(a)+pad(b)),(pair,'0dfe1681'),(pair,'d21220a7'),
            (pair,'313ce567'),(a,'313ce567'),(b,'313ce567'),
            (pair,'70a08231'+pad(wallet)),(pair,'dd62ed3e'+pad(wallet)+pad(router)),
            (pair,'18160ddd'),(pair,'0902f1ac')]
    data=batch(n,checks,[])
    if not all(data) or any(len(x)!=1 for x in data[:-1]) or len(data[-1])!=3:
        raise ValueError('Pool data incomplete. Retry before interacting.')
    values=[x[0] for x in data[:-1]]
    if values[:8]!=[int(t,16) for t in (FACTORY,FACTORY,pair,a,b)]+[18,18,6]:
        raise ValueError('Unexpected router, pair or assets. Stop here.')
    lp,allowance,supply=values[8:]
    if not 0<lp<=supply:
        raise ValueError('No valid LP balance. Rescan the wallet.')
    expected=[r*lp//supply for r in data[-1][:2]]
    mins=[v*995//1000 for v in expected]
    if not all(mins):
        raise ValueError('Position too small to set nonzero minimums.')
    out=dict(block=n.num,router=router,pair=pair,owner=wallet,lp=units(lp),allowance=units(allowance),
             estimated=[units(expected[0]),units(expected[1],6)])
    if allowance<lp:
        if allowance:
            return dict(out,state='partial')
        target=pair
        code='095ea7b3'+pad(router)+word(lp)
        fields=dict(spender=router,amount=str(lp))
        state='approve'
        if n.call(pair,code,wallet)!=[1]:
            raise ValueError('Approval simulation did not return true.')
    else:
        deadline=started+600
        fields=dict(tokenA=a,tokenB=b,liquidity=str(lp),amountAMin=str(mins[0]),
                    amountBMin=str(mins[1]),to=wallet,deadline=str(deadline))
        code='baa2abde'+pad(a)+pad(b)+word(lp)+word(mins[0])+word(mins[1])+pad(wallet)+word(deadline)
        target=router
        state='remove'
        result=n.call(router,code,wallet)
        if len(result)!=2 or any(x<m for x,m in zip(result,mins)):
            raise ValueError('Withdrawal simulation failed minimums.')
        out.update(receive=[units(result[0]),units(result[1],6)],deadline=deadline)
    tx=dict(to=target,data='0x'+code,**{'from':wallet})
    try:
        gas=int(n.rpc('eth_estimateGas',[tx]),16)
        price=int(n.rpc('eth_gasPrice',[]),16)
        if gas and price:
            out['fee']=units(gas*price)
    except Exception:
        pass
    if time.time()>started+180:
        raise ValueError('Stale check. Refresh before continuing.')
    return dict(out,state=state,fields=fields,target=target,expires=started+180,tx=dict(tx,value='0x0'),lp_raw=str(lp),allowance_raw=str(allowance))
