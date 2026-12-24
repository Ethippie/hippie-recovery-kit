"""Bounded read-only portfolio discovery. Registry membership is not ownership."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from decimal import Decimal
import time
from abstract import ADDRESS, word, units

REGISTRY = '0xd5e3efda6bb5ab545cc2358796e96d9033496dda'
RESOLVER = '0x0000000078cc4cc1c14e27c0fa35ed6e5e58825d'
RIGHTS = 'c10dcfe266c1f71ef476efbd3223555750dc271e4115626b'.ljust(64,'0')
MEME = 'ethereum:0xb131f4a55907b10d1f0a50d8ab8fa09ec342cd74'


def address(x):
    return x.lower() if isinstance(x,str) and ADDRESS.fullmatch(x) and int(x,16) else None


def pages(network, wallet, action, fetch, notes, limit=5):
    for page in range(1,limit+1):
        params = dict(module='account',action=action,address=wallet,page=page,
                      offset=100,sort='desc',endblock=network.num,startblock=0)
        url = ('https://api.routescan.io/v2/network/mainnet/evm/1/etherscan/api'
               if network.i==1 else 'https://'+network.index+'/api')
        data = fetch(url+'?'+urlencode(params))
        items = data.get('result')
        if not isinstance(items,list) or (data.get('status')!='1' and
                (items or 'no ' not in str(data.get('message','')).lower())):
            raise ValueError('History unavailable')
        yield from items
        if len(items)<100:
            return
    notes.append(f'{action}: only the latest {limit*100} events checked.')


def related(n, wallet, fetch):
    if n.i != 2741:
        raise ValueError('Abstract only')
    notes, candidates = [], {}
    result = dict(accounts=[],notes=notes,block=n.num)
    def registered(a):
        return n.value(REGISTRY,'932bdb47'+word(int(a,16))) == 1
    try:
        if registered(wallet):
            result['self']=True
            return result
    except Exception:
        notes.append('AGW registry lookup incomplete.')
    try:
        linked=n.value(RESOLVER,'59892657'+word(int(wallet,16))+RIGHTS)
        if 0<linked<2**160 and linked!=int(wallet,16):
            candidates['0x'+word(linked)[-40:]]='delegation'
    except Exception:
        notes.append('AGW delegation unavailable.')
    try:
        for tx in pages(n,wallet,'txlist',fetch,notes):
            if str(tx.get('isError'))!='0' or int(tx.get('value') or 0)<=0:
                continue
            src,dst=address(tx.get('from')),address(tx.get('to'))
            other=src if dst==wallet else dst if src==wallet else None
            if other and other!=wallet:
                candidates.setdefault(other,'transfer')
    except Exception:
        notes.append('AGW transfer history incomplete.')
    if len(candidates)>20:
        notes.append('AGW search limited to 20 counterparties.')
    with ThreadPoolExecutor(4) as pool:
        jobs={a:pool.submit(registered,a) for a in list(candidates)[:20]}
        for a,job in jobs.items():
            try:
                if job.result():
                    result['accounts'].append(dict(wallet=a,source=candidates[a]))
            except Exception:
                notes.append('Could not verify an AGW candidate.')
    return result


def transfers(n,wallet,fetch,notes):
    tokens, collectibles = {}, {}
    def legacy():
        for action in ('tokentx','tokennfttx'):
            try:
                for x in pages(n,wallet,action,fetch,notes):
                    c=address(x.get('contractAddress'))
                    if not c:
                        continue
                    if action=='tokentx':
                        tokens[c]=True
                    elif address(x.get('to'))==wallet:
                        collectibles[c,int(x['tokenID'])]='ERC-721'
            except Exception:
                notes.append(action+' history incomplete.')
    if n.i in (2741,324):
        legacy()
    else:
        query={}
        try:
            for _ in range(5):
                data=fetch('https://'+n.index+'/api/v2/addresses/'+wallet+'/token-transfers?'+urlencode(query))
                for x in data['items']:
                    t=x.get('token') or {}
                    c=address(t.get('address_hash') or t.get('address'))
                    if not c:
                        continue
                    kind=t.get('type')
                    if kind=='ERC-20':
                        tokens[c]=True
                    elif kind in ('ERC-721','ERC-1155') and address((x.get('to') or {}).get('hash'))==wallet:
                        for item in x['total'] if isinstance(x.get('total'),list) else [x.get('total')]:
                            if isinstance(item,dict) and str(item.get('token_id')).isdigit():
                                collectibles[c,int(item['token_id'])]=kind
                query=data.get('next_page_params')
                if not query:
                    break
            else:
                notes.append('Token transfer history limited to five pages.')
        except Exception:
            notes.append('Primary transfer history incomplete.')
            if n.i==1:
                legacy()
    if len(collectibles)>30:
        notes.append('Only the first 30 NFT candidates checked.')
    def verify(pair):
        c,k=pair
        kind=collectibles[pair]
        if kind=='ERC-721':
            count=int(n.value(c,'6352211e'+word(k))==int(wallet,16))
        else:
            count=n.value(c,'00fdd58e'+word(int(wallet,16))+word(k))
        if count:
            return dict(contract=c,token_id=str(k),amount=str(count),kind=kind)
    found=[]
    with ThreadPoolExecutor(4) as pool:
        for job in [pool.submit(verify,pair) for pair in list(collectibles)[:30]]:
            try:
                item=job.result()
                if item:
                    found.append(item)
            except Exception:
                notes.append('NFT ownership check incomplete.')
    return list(tokens),found


def stake_quote(raw, fetch):
    price=fetch('https://coins.llama.fi/prices/current/'+MEME)['coins'][MEME]
    if price['symbol'].upper()!='MEME' or abs(time.time()-int(price['timestamp']))>3600:
        raise ValueError('No fresh MEME quote')
    value=Decimal(str(price['price']))
    if not value.is_finite() or value<=0:
        raise ValueError('Invalid quote')
    return format(Decimal(units(raw,18))*value,'.2f')
