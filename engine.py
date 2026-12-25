"""Read-only EVM discovery. All JSON amounts use strings."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
import os,json,urllib.request,re,time
import abstract, discovery, portfolio
from pathlib import Path

# Selected reserves from bgd-labs/aave-address-book, src/AaveV3{Network}.sol
AAVE = json.loads(Path(__file__).with_name('aave.json').read_text())
from transport import tls
from threading import Lock
from abstract import word,words,units,ADDRESS
CHAINS={
5000:('Mantle','rpc.mantle.xyz','explorer.mantle.xyz','mantlescan.xyz'),
100:('Gnosis','gnosis-rpc.publicnode.com','gnosis.blockscout.com','gnosisscan.io'),
43114:('Avalanche C-Chain','avalanche-c-chain-rpc.publicnode.com','avalanche.blockscout.com','snowtrace.io'),
56:('BNB Chain','bsc-rpc.publicnode.com','bsc.blockscout.com','bscscan.com'),
137:('Polygon','polygon-bor-rpc.publicnode.com','polygon.blockscout.com','polygonscan.com'),
59144:('Linea','rpc.linea.build','explorer.linea.build','lineascan.build'),
1:('Ethereum','ethereum-rpc.publicnode.com','eth.blockscout.com','etherscan.io'),
324:('zkSync Era','mainnet.era.zksync.io','block-explorer-api.mainnet.zksync.io','explorer.zksync.io'),
2741:('Abstract','api.mainnet.abs.xyz','block-explorer-api.mainnet.abs.xyz','explorer.mainnet.abs.xyz'),
10:('Optimism','optimism-rpc.publicnode.com','optimism.blockscout.com','optimistic.etherscan.io'),
8453:('Base','base-rpc.publicnode.com','base.blockscout.com','basescan.org'),
42161:('Arbitrum','arbitrum-one-rpc.publicnode.com','arbitrum.blockscout.com','arbiscan.io')}
BACKUPS = {
    5000: 'mantle-rpc.publicnode.com',
    1: 'eth.drpc.org', 10: 'mainnet.optimism.io', 56: 'bsc-dataseed.bnbchain.org',
    100: 'rpc.gnosischain.com', 137: 'polygon.drpc.org', 324: 'zksync.drpc.org',
    8453: 'mainnet.base.org', 42161: 'arb1.arbitrum.io/rpc',
    43114: 'api.avax.network/ext/bc/C/rpc', 59144: 'linea.drpc.org',
    2741: 'abstract.drpc.org',
}
MORE={
534352:('Scroll','rpc.scroll.io','scroll.blockscout.com','scrollscan.com','scroll-rpc.publicnode.com','ETH'),
146:('Sonic','rpc.soniclabs.com','sonic.blockscout.com','sonicscan.org','sonic-rpc.publicnode.com','S'),
9745:('Plasma','rpc.plasma.to','plasma.blockscout.com','plasmascan.to','plasma-rpc.publicnode.com','XPL'),
42220:('Celo','forno.celo.org','celo.blockscout.com','celoscan.io','celo-rpc.publicnode.com','CELO'),
1088:('Metis','andromeda.metis.io/?owner=1088','metis.blockscout.com','andromeda-explorer.metis.io','metis.drpc.org','METIS'),
1868:('Soneium','rpc.soneium.org','soneium.blockscout.com','soneium.blockscout.com','soneium.drpc.org','ETH'),
57073:('Ink','rpc-gel.inkonchain.com','explorer.inkonchain.com','explorer.inkonchain.com','ink.drpc.org','ETH'),
4326:('MegaETH','mainnet.megaeth.com/rpc','megaeth.blockscout.com','mega.etherscan.io','megaeth.drpc.org','ETH'),
130:('Unichain','mainnet.unichain.org','unichain.blockscout.com','uniscan.xyz','unichain-rpc.publicnode.com','ETH'),
143:('Monad','rpc.monad.xyz','monad.blockscout.com','monadscan.com','monad-rpc.publicnode.com','MON'),
60808:('BOB','rpc.gobob.xyz','explorer.gobob.xyz','explorer.gobob.xyz','bob.drpc.org','ETH'),
80094:('Berachain','rpc.berachain.com','berachain.blockscout.com','berascan.com','berachain-rpc.publicnode.com','BERA'),
999:('HyperEVM','rpc.hyperliquid.xyz/evm','hyperevm.blockscout.com','hyperevmscan.io','hyperliquid.drpc.org','HYPE'),
}
CHAINS.update({i:m[:4] for i,m in MORE.items()})
BACKUPS.update({i:m[4] for i,m in MORE.items()})
# Independent public providers, checked against the expected chain ID before use.
# Soneium: https://docs.soneium.org/docs/builders/sfa
# BOB: https://chainlist.org/chain/60808
RPC_POOL = {
    1868: ('soneium-rpc.publicnode.com', 'rpc.soneium.org',
           'soneium.drpc.org', '1868.rpc.thirdweb.com'),
    60808: ('rpc.gobob.xyz', '60808.rpc.thirdweb.com',
            'bob.rpc.sentio.xyz', 'rpc.swiftnodes.io/rpc/bob'),
}
ROUTES={
1:('5c69bee701ef814a2b6a3edd4b1652cb9cc5aa6f','7a250d5630b4cf539739df2c5dacb4c659f2488d'),
10:('0c3c1c532f1e39edf36be9fe0be1410313e074bf','4a7b5da61326a6379179b40d00f57e5bbdc962c2'),
8453:('8909dc15e40173ff4699343b6eb8132c65e18ec6','4752ba5dbc23f44d87826276bf6fd6b1c372ad24'),
42161:('f1d7cc64fb4452f05c498126312ebe29f30fbcf9','4752ba5dbc23f44d87826276bf6fd6b1c372ad24'),
324:('0700fb51560cfc8f896b2c812499d17c5b0bf6a7','be7d1fd1f6748bbdefc4fbacafbb11c6fc506d1d')}
STAKELAND='0xc059a531b4234d05e9ef4ac51028f7e6156e2cce'
VAULT='0xa3931d71877c0e7a3148cb7eb4463524fec27fbd'
SEEDS={1:[STAKELAND,'0xb4e16d0168e52d35cacd2c6185b44281ec28c9dc',VAULT],
324:['0xd0ce094412898760c2a5e37abec39b0e785b45ae'],
2741:[abstract.USDC_E,'0x9ebe3a824ca958e4b3da772d2065518f009cba62']}
V3={i:'0xc36442b4a4522e871399cd717abdd847ab11fe88' for i in [1,10,42161]}
V3[8453]='0x03a520b32c04bf3beef7beb72e919cf822ed34f1'
def fetch(url,payload=None):
    req=urllib.request.Request(url,None if payload is None else json.dumps(payload).encode(),
        {'Content-Type':'application/json','User-Agent':'HippieKit/1.0'})
    with urllib.request.urlopen(req,timeout=14,context=tls()) as r:return json.loads(r.read(6000000))
def addr(n):
    if not 0<n<2**160:raise ValueError('Invalid contract address')
    return '0x'+format(n,'040x')
def aw(a):return word(int(a,16))
def one(v):
    if len(v)!=1:raise ValueError('Unexpected response length')
    return v[0]
def short(a):return a[:7]+'…'+a[-5:]
def split(s,limit):
    a=list(dict.fromkeys(re.split(r'[\s,;]+',s.strip().lower()))) if s.strip() else []
    if len(a)>limit or any(not ADDRESS.fullmatch(x) or not int(x,16) for x in a):raise ValueError('Invalid public address or input limit exceeded')
    return a
class Network:
    def __init__(self,i):
        self.i=i
        self.name,self.host,self.index,self.explorer=CHAINS[i]
        override = os.getenv('RPC_'+str(i))
        self.urls = [override] if override else ['https://'+host for host in RPC_POOL.get(i,(self.host,BACKUPS[i]))]
        self.lock = Lock()
        self.current = 0
        self.verified = False
        self.block = self.rpc('eth_blockNumber', [])
        self.num = int(self.block, 16)

    def request(self, url, method, params):
        r = fetch(url, dict(id=1, jsonrpc='2.0', method=method, params=params))
        if not isinstance(r, dict) or r.get('id') != 1:
            raise ValueError('Malformed RPC response')
        if 'error' in r:
            msg = str(r['error'].get('message', 'RPC error'))[:130]
            if 'revert' in msg.lower() or r['error'].get('code') == 3:
                raise RuntimeError('Contract reverted')
            raise ValueError('Provider rejected '+method)
        result = r.get('result')
        if method in ('eth_getTransactionReceipt','eth_getTransactionByHash'):
            if result is not None and not isinstance(result,dict):
                raise ValueError('Malformed transaction response')
        elif method == 'eth_getLogs':
            if not isinstance(result, list):
                raise ValueError('Malformed log response')
        elif not isinstance(result, str) or not re.fullmatch('0x[0-9a-fA-F]*', result):
            raise ValueError('Malformed RPC result')
        elif method != 'eth_call' and result == '0x':
            raise ValueError('Missing RPC quantity')
        return result

    def rpc(self, m, p):
        if m not in ('eth_chainId','eth_blockNumber','eth_getBalance','eth_call','eth_getLogs','eth_estimateGas','eth_gasPrice','eth_getTransactionReceipt','eth_getTransactionByHash'):
            raise ValueError('Read only')
        # Snapshot the current preference. Each attempt is independent and
        # a successful fallback is promoted only after the method succeeds.
        # Log-range limits must not displace an otherwise healthy endpoint.
        with self.lock:
            first, verified = self.current, self.verified
        errors = []
        last_error = None
        for offset in range(len(self.urls)):
            idx = (first + offset) % len(self.urls)
            url = self.urls[idx]
            try:
                if not (idx == first and verified):
                    if int(self.request(url,'eth_chainId',[]),16) != self.i:
                        raise ValueError('Wrong chain ID')
                result = self.request(url,m,p)
                with self.lock:
                    if m != 'eth_getLogs' or self.current == idx:
                        self.current = idx
                        self.verified = True
                return result
            except RuntimeError:
                raise
            except Exception as exc:
                last_error = exc
                if 'CERTIFICATE_VERIFY_FAILED' in str(exc):
                    reason = 'TLS certificate check failed'
                elif isinstance(exc, ValueError):
                    reason = str(exc)[:40]
                elif getattr(exc,'code',None):
                    reason = 'HTTP '+str(exc.code)
                else:
                    reason = 'unavailable'
                errors.append(reason)
        if all(e == 'TLS certificate check failed' for e in errors):
            raise ConnectionError('TLS certificate check failed. Install certifi with python3 -m pip install -U certifi and restart.') from last_error
        reasons = ', '.join(dict.fromkeys(errors))
        raise ConnectionError(f'{m} failed on {len(errors)} RPC(s) ({reasons}). Retry or set RPC_{self.i}.') from last_error

    def call(self,c,d,a=None):
        tx={'to':c,'data':'0x'+d}
        if a:tx['from']=a
        return words(self.rpc('eth_call',[tx,self.block]))
    def value(self,c,d):return one(self.call(c,d))
    def amount(self,c,n):
        try:
            dec=self.value(c,'313ce567')
            if dec>36:raise ValueError()
            return units(n,dec)
        except Exception:return str(n)+' raw'
    def symbol(self,c,w=None):
        try:
            if w is None:w=self.call(c,'95d89b41')
            raw=b''.join(x.to_bytes(32,'big') for x in w)
            s=(raw[64:64+w[1]] if len(w)>1 and w[0]==32 else raw).rstrip(b'\0').decode()
            if re.fullmatch(r'[A-Za-z0-9 ._+:/-]{1,24}',s):return s
        except Exception:pass
        return short(c)
    def discover(self,a,notes):
        out=[]
        try:
            url='https://'+self.index
            if self.i in (324,2741):
                r=fetch(url+'/api?'+urlencode(dict(module='account',action='addresstokenbalance',address=a,page=1,offset=100)))
                if r.get('status')!='1':raise RuntimeError('Index unavailable')
                if len(r['result'])>=100:notes.append('Index capped at 100 tokens')
                return [x['TokenAddress'] for x in r['result'] if x.get('TokenDivisor') not in ('',None) and x['TokenAddress'].lower()!=abstract.NATIVE]
            q={'type':'ERC-20'}
            for _ in range(3):
                r=fetch(url+'/api/v2/addresses/'+a+'/tokens?'+urlencode(q))
                for x in r['items']:
                    t=x['token'];out.append(t.get('address_hash') or t.get('address'))
                q=r.get('next_page_params')
                if not q:return out
            notes.append('Index capped at 3 pages')
            return out
        except Exception:
            if self.i not in (324,2741):
                try:
                    items = fetch(url+'/api/v2/addresses/'+a+'/token-balances')
                    if not isinstance(items,list):
                        raise ValueError()
                    for item in items:
                        t = item['token']
                        if t.get('type') == 'ERC-20':
                            out.append(t.get('address_hash') or t.get('address'))
                    if out:
                        notes.append('Primary index incomplete. Used the alternate balance list.')
                        return out
                except Exception:
                    pass
            notes.append('Token index incomplete. Checking known contracts and recent transfers.')
            for size in (1000,100):
                try:
                    logs=self.rpc('eth_getLogs',[dict(fromBlock=hex(max(0,self.num-size+1)),toBlock=self.block,
                      topics=['0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef',None,'0x'+aw(a)])])
                    out.extend(x['address'] for x in logs if len(x['topics'])==3)
                    notes.append(f'Transfer search limited to {size} blocks.')
                    return out
                except Exception:
                    continue
            notes.append('Recent logs unavailable.')
            return out

    def history(self,a,notes):
        # Historical interactions are candidates, never proof of a deposit.
        out={}
        try:
            if self.i in (324,2741):
                for page in range(1,4):
                    r=fetch('https://'+self.index+'/api?'+urlencode(dict(module='account',action='txlist',address=a,page=page,offset=100,sort='desc')))
                    items=r.get('result')
                    if not isinstance(items,list):raise ValueError('History unavailable')
                    for x in items:
                        c=x.get('to','')
                        if x.get('from','').lower()==a.lower() and x.get('isError')=='0' and x.get('input','') not in ('','0x') and ADDRESS.fullmatch(c):
                            portfolio.record(out,c.lower(),None,x.get('input'))
                    if len(items)<100:break
                else:notes.append('History limited to 300 transactions.')
            else:
                q={}
                for _ in range(3):
                    r=fetch('https://'+self.index+'/api/v2/addresses/'+a+'/transactions?'+urlencode(q))
                    for x in r['items']:
                        dest=x.get('to') or {};src=x.get('from') or {};c=dest.get('hash','')
                        if src.get('hash','').lower()==a.lower() and dest.get('is_contract') and x.get('status')=='ok' and ADDRESS.fullmatch(c):
                            portfolio.record(out,c.lower(),dest.get('name'),x.get('raw_input'))
                    q=r.get('next_page_params')
                    if not q:break
                else:notes.append('History limited to 3 pages.')
        except Exception:
            notes.append('Primary transaction history incomplete or unavailable.')
            if self.i==1:
                try:
                    for tx in discovery.pages(self,a,'txlist',fetch,notes):
                        c=discovery.address(tx.get('to'))
                        if (c and discovery.address(tx.get('from'))==a and
                            str(tx.get('isError'))=='0' and tx.get('input') not in ('','0x',None)):
                            portfolio.record(out,c,None,tx.get('input'))
                except Exception:
                    notes.append('Ethereum fallback history incomplete.')
        return list(out.values())

    def aave(self,c,a,b,market):
        token = market['tokens'][c]
        pool = token.get('pool',market['pool'])
        asset = token['asset']
        row = dict(kind='Lending', protocol='Aave V3', contract=c, pool=pool,
                   title=token['symbol'], amount=units(b,token['decimals']), tokens=[asset],
                   status='Supply balance', guide='Open Aave, select this network and check Your supplies. Check debt and available liquidity before withdrawing.')
        try:
            if addr(self.value(c,'b16a19de')) != asset:
                raise ValueError('Underlying asset mismatch')
            account = self.call(pool,'bf92857c'+aw(a))
            if len(account)!=6:
                raise ValueError('Unexpected account data')
            if account[1]:
                row.update(status='Debt outstanding', guide='Check your health factor in Aave. Removing collateral can cause liquidation. Full withdrawal simulation skipped.')
                return row
            data = '69328dec'+aw(asset)+word(b)+aw(a)
            if one(self.call(pool,data,a)) != b:
                raise ValueError('Unexpected withdrawal amount')
            row.update(status='Withdraw simulation passed',
                       draft=dict(chainId=self.i,to=pool,data='0x'+data,value='0x0',recipient=a))
        except Exception as exc:
            row.update(status='Withdrawal unconfirmed',reason=str(exc)[:120])
        return row

    def pair(self,c,a,b,t0,t1):
        if t0==t1:raise ValueError('Invalid pair')
        supply=self.value(c,'18160ddd')
        reserves=self.call(c,'0902f1ac')
        if len(reserves)!=3 or not 0<b<=supply:raise ValueError('Invalid reserves or supply')
        amounts=[r*b//supply for r in reserves[:2]]
        row=dict(kind='V2 LP',contract=c,tokens=[t0,t1],lp_raw=str(b),status='Estimated share',guide='Verify the factory and withdrawal router independently. No trusted route configured.')
        row['title']=self.symbol(t0)+' / '+self.symbol(t1)
        row['parts']=[self.amount(t,n) for t,n in zip([t0,t1],amounts)]
        row['amount']=' + '.join(row['parts'])
        try:
            f=addr(self.value(c,'c45a0155'))
            row['factory']=f
            if addr(self.value(f,'e6a43905'+aw(t0)+aw(t1)))!=c:raise ValueError('Pair mismatch')
            if self.i==42161 and f==portfolio.FACTORY:
                row.update(protocol='Arbswap',guide='Verify the pair, router and both minimum outputs. No exit simulated.')
                if addr(self.value(portfolio.ARB_ROUTER,'c45a0155'))!=f:
                    raise ValueError('Router mismatch')
                row['router']=portfolio.ARB_ROUTER
                return row
            if self.i not in ROUTES or f[2:]!=ROUTES[self.i][0]:return row
            router='0x'+ROUTES[self.i][1]
            if addr(self.value(router,'c45a0155'))!=f:raise ValueError('Router mismatch')
            row['router']=router
            row['protocol']='SpaceFi' if self.i==324 else 'Uniswap V2'
            allowance=self.value(c,'dd62ed3e'+aw(a)+aw(router))
            row['allowance_raw']=str(allowance)
            row['guide']='Use the verified router’s removeLiquidity with both minimum outputs, a fresh deadline and your own wallet as recipient. Recheck the simulation immediately before signing.'
            if allowance<b:
                row.update(status='Allowance insufficient',guide='Full exit needs a larger LP allowance. Verify the router and pair independently. Limit any approval to the intended LP amount, then rescan.')
                return row
            if min(amounts)<2:row['status']='Dust / manual review';return row
            mins=[max(1,n*995//1000) for n in amounts]
            args=aw(t0)+aw(t1)+word(b)+word(mins[0])+word(mins[1])+aw(a)+word(int(time.time())+600)
            result=self.call(router,'baa2abde'+args,a)
            if len(result)!=2 or any(x<y for x,y in zip(result,mins)):raise ValueError('Unexpected router return')
            row['draft']=dict(chainId=self.i,to=router,data='0xbaa2abde'+args,value='0x0',recipient=a,minimums_raw=list(map(str,mins)),deadline=int(args[-64:],16))
            row.update(status='Router simulation passed',simulated_raw=list(map(str,result)))
        except Exception as e:row.update(status='Route unconfirmed',reason=str(e)[:150])
        return row
    def inspect(self,c,a,b=None):
        if b and self.i==42161 and c not in AAVE['42161']['tokens']:
            pair=portfolio.pair_details(self,c,b)
            if pair:return pair
        if b is None:b=self.value(c,'70a08231'+aw(a))
        if not b:return
        if self.i == 1 and c == STAKELAND:
            return dict(raw=str(b),kind='StakeLand',protocol='StakeLand',contract=c,title='Staked MEME (sMEME)',amount=self.amount(c,b)+' MEME',status='Deposit balance verified',guide='Open the official StakeLand dashboard and choose Unstake. No withdrawal simulation performed.')
        market = AAVE.get(str(self.i))
        if market and c in market['tokens']:
            return self.aave(c,a,b,market)
        def probe(sig):
            try:return addr(self.value(c,sig))
            except Exception as e:
                if isinstance(e,(RuntimeError,ValueError)) and ('revert' in str(e).lower() or isinstance(e,ValueError)):return None
                raise
        t0=probe('0dfe1681')
        if t0:return self.pair(c,a,b,t0,addr(self.value(c,'d21220a7')))
        asset=probe('38d52e0f')
        if asset:
            n=min(b,self.value(c,'d905777e'+aw(a)))
            row=dict(kind='ERC-4626',contract=c,title=self.symbol(c)+' → '+self.symbol(asset),tokens=[asset],shares_raw=str(b),redeemable_shares_raw=str(n),status='No redeemable shares',guide='Check vault limits and pending withdrawal periods. Verify the vault issuer separately.',amount='0')
            if self.i==8453 and c==portfolio.VERANTA:
                row['protocol']='Veranta'
            if self.i == 1 and c == VAULT:
                row['protocol'] = 'Sky · sUSDS'
            if n:
                preview=self.value(c,'4cdad506'+word(n))
                row.update(amount=self.amount(asset,preview),status='Preview only')
                try:
                    out=one(self.call(c,'ba087652'+word(n)+aw(a)*2,a))
                    row.update(simulated_raw=str(out),status='Redeem simulation passed' if out==preview and out else 'Review discrepancy',guide='Check the asset address and net payout in your wallet. The simulated redeem sets both owner and recipient to the scanned address. Contract returns alone do not prove a transfer.')
                    if out==preview and out:row['draft']=dict(chainId=self.i,to=c,data='0xba087652'+word(n)+aw(a)*2,value='0x0',recipient=a,shares_raw=str(n))
                except Exception as e:row['reason']=str(e)[:150]
            return row
        return dict(kind='Token',contract=c,title=self.symbol(c),amount=self.amount(c,b),status='Balance only',guide='Token names can be forged. Verify the contract address before interacting.')
    def v3(self,a,notes):
        m=V3[self.i];n=self.value(m,'70a08231'+aw(a))
        if n>15:notes.append('V3 capped at 15 NFTs')
        rows=[]
        for i in range(min(n,15)):
            try:
                k=word(self.value(m,'2f745c59'+aw(a)+word(i)))
                if addr(self.value(m,'6352211e'+k))!=a:raise ValueError()
                p=self.call(m,'99fbab88'+k)
                if len(p)!=12:raise ValueError()
                if not any([p[7],p[10],p[11]]):continue
                t0,t1=addr(p[2]),addr(p[3])
                rows.append(dict(kind='Uniswap V3',contract=m,title=self.symbol(t0)+' / '+self.symbol(t1),tokens=[t0,t1],amount='#'+str(int(k,16)),liquidity_raw=str(p[7]),owed_raw=[str(p[10]),str(p[11])],status='Ownership verified',guide='Open the NFT in Uniswap Positions. Check liquidity and collectable fees. Stored tokensOwed can exclude uncollected fees. Exit not simulated.'))
            except Exception:notes.append('V3 NFT check incomplete')
        return rows
    def staking(self,c,a):
        t=addr(self.value(c,'72f702f3'))
        b=self.value(c,'70a08231'+aw(a))
        earned=self.value(c,'008cc262'+aw(a))
        if not (b or earned):return
        r=addr(self.value(c,'d1af0c7d'))
        row=dict(kind='Staking',contract=c,tokens=[t,r],title=self.symbol(t)+' + '+self.symbol(r),amount=self.amount(t,b)+' + '+self.amount(r,earned),status='Manual review',guide='First amount is staked, second is earned. Check lockups and reward rules. Verify the contract independently.')
        if b:
            try:
                self.call(c,'2e1a7d4d'+word(b),a)
                row['status']='Withdraw call passed · payout unverified'
            except Exception as e:row['reason']=str(e)[:120]
        return row
    def scan(self,a,extra,stakes,myriad=True,deep=True):
        notes=[];rows=[]
        out=dict(currency={56:'BNB',137:'POL',100:'xDAI',43114:'AVAX',5000:'MNT',**{k:v[5] for k,v in MORE.items()}}.get(self.i,'ETH'),chain=self.name,id=self.i,block=self.num,wallet=a,explorer='https://'+self.explorer+'/address/',notes=notes,rows=rows)
        try:out['eth']=units(int(self.rpc('eth_getBalance',[a,self.block]),16))
        except Exception:notes.append('Native balance unavailable')
        out['mode']='deep' if deep else 'quick'
        market=AAVE.get(str(self.i))
        found,history,out['nfts']=[],[],[]
        with ThreadPoolExecutor(5) as sources:
            direct=sources.submit(portfolio.classify,self,a,market,notes,deep,fetch)
            external=sources.submit(portfolio.indexed_protocols,self.i,a)
            if deep or self.i==2741:
                index=sources.submit(self.discover,a,notes)
                past=sources.submit(self.history,a,notes)
                transfers=sources.submit(discovery.transfers,self,a,fetch,notes)
                found=portfolio.attempt(notes,'Token index',index.result,[])
                history=portfolio.attempt(notes,'History',past.result,[])
                tokens,out['nfts']=portfolio.attempt(notes,'Transfers',transfers.result,([],[]))
                found.extend(tokens)
            direct_rows,out['coverage'],known=portfolio.attempt(notes,'Protocol checks',direct.result,([],{},{}))
            rows.extend(direct_rows)
            out['indexed']=portfolio.attempt(notes,'DeBank',external.result,[])
            out['index_enabled']=bool(portfolio.os.environ.get('DEBANK_ACCESS_KEY') and self.i in portfolio.DEBANK)
        if deep:
            portfolio.history_farms(self,a,history,notes,rows,out['coverage'])
            portfolio.history_staking(self,a,history,notes,rows,out['coverage'],skip=[*stakes,*known])
        if self.i==1:
            out['stake']='unavailable'

        out['history']=history
        nft_contracts={x['contract'] for x in out['nfts']}
        found += [x['contract'] for x in history if x['contract'] not in (a,abstract.NATIVE,V3.get(self.i)) and x['contract'] not in nft_contracts]
        already={r['contract'] for r in rows if r.get('contract') and not r.get('candidate')}
        verified=known
        known=list(verified)
        def source(c):
            if market and c in market['tokens']:return 'Aave V3'
            return 'Arbswap' if self.i==42161 else 'Veranta'
        if market and (not out['coverage'].get('Aave reserves') or out['coverage'].get('Aave partial')):
            known+=list(market['tokens'])[:6]
        found=[c for c in found if isinstance(c,str) and c.lower() not in already]
        cs=list(dict.fromkeys(x.lower() for x in known+extra+SEEDS.get(self.i,[])+found if isinstance(x,str) and x.lower() not in already and ADDRESS.fullmatch(x)))
        if len(cs)>100:notes.append('First 100 contracts checked. Add more individually.')
        out['contracts']=len(cs[:100])
        out['checked']=0
        with ThreadPoolExecutor(5) as pool:
            jobs={pool.submit(self.inspect,c,a,verified.get(c)):c for c in cs[:100]}
            for c in stakes:jobs[pool.submit(self.staking,c,a)]=c
            if self.i in V3:jobs[pool.submit(self.v3,a,notes)]='V3'
            if self.i==2741 and myriad:jobs[pool.submit(abstract.scan_myriad,a,self.block)]='Myriad'
            for job,c in jobs.items():
                try:
                    v=job.result()
                    if c in cs:out['checked']+=1
                    if c==STAKELAND and self.i==1:
                        out['stake']='found' if v else 'empty'
                        if v:
                            try:
                                v['usd']=discovery.stake_quote(int(v['raw']),fetch)
                            except Exception:
                                v['usd']=None
                    if c=='Myriad':
                        out['myriad']=v
                        for src in v['errors']:notes.append('Myriad incomplete · '+src)
                        for x in v['positions']:
                            if x['status']=='market_check_failed':
                                notes.append('Myriad market #'+str(x['market_id'])+' unavailable')
                                continue
                            rows.append(dict(draft=x.get('draft'),outcome=x.get('outcome_id'),kind='Myriad',contract=abstract.MYRIAD,title='Market #'+str(x['market_id']),amount=x.get('simulated_payout','—')+' USDC.e',status=x['status'],guide='Check the same market in Myriad. A successful claim returns USDC.e on Abstract. Bridging is a separate step.'))
                    elif isinstance(v,list):rows.extend(v)
                    elif v:
                        if c in verified:v.setdefault('protocol',source(c))
                        rows.append(v)
                except Exception as e:
                    notes.append(c+' · '+str(e)[:100])
                    if c in verified and c in cs and c not in stakes:
                        rows.append(portfolio.row(source(c),c,'Details unavailable',str(verified[c])+' raw',
                            'Balance confirmed in base units. Retry for details before interacting.',partial=True))
        for item in rows:
            if (self.i==42161 and item.get('contract')==portfolio.ARB_PAIR
                    and item.get('protocol')=='Arbswap' and item.get('kind')=='V2 LP'
                    and tuple(item.get('tokens',[]))==portfolio.ARB_ASSETS):
                item.update(title='WETH / USDC.e',exitCheck=True,
                            guide='Check the current allowance and simulate the next step on Arbitrum One.')
        if self.current:
            out['backup']=True
        portfolio.attempt(notes,'Quotes',lambda:portfolio.prices(self.i,rows,fetch))
        notes[:]=list(dict.fromkeys(notes))
        rows.sort(key=lambda r:r['kind']=='Token')
        return out
