"""Read-only EVM discovery. All JSON amounts use strings."""
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
import os,json,urllib.request,re,time
import abstract
from abstract import word,words,units,ADDRESS
CHAINS={
56:('BNB Chain','bsc-rpc.publicnode.com','bsc.blockscout.com','bscscan.com'),
137:('Polygon','polygon-bor-rpc.publicnode.com','polygon.blockscout.com','polygonscan.com'),
59144:('Linea','rpc.linea.build','explorer.linea.build','lineascan.build'),
1:('Ethereum','ethereum-rpc.publicnode.com','eth.blockscout.com','etherscan.io'),
324:('zkSync Era','mainnet.era.zksync.io','block-explorer-api.mainnet.zksync.io','explorer.zksync.io'),
2741:('Abstract','api.mainnet.abs.xyz','block-explorer-api.mainnet.abs.xyz','explorer.mainnet.abs.xyz'),
10:('Optimism','mainnet.optimism.io','optimism.blockscout.com','optimistic.etherscan.io'),
8453:('Base','base-rpc.publicnode.com','base.blockscout.com','basescan.org'),
42161:('Arbitrum','arbitrum-one-rpc.publicnode.com','arbitrum.blockscout.com','arbiscan.io')}
ROUTES={
1:('5c69bee701ef814a2b6a3edd4b1652cb9cc5aa6f','7a250d5630b4cf539739df2c5dacb4c659f2488d'),
10:('0c3c1c532f1e39edf36be9fe0be1410313e074bf','4a7b5da61326a6379179b40d00f57e5bbdc962c2'),
8453:('8909dc15e40173ff4699343b6eb8132c65e18ec6','4752ba5dbc23f44d87826276bf6fd6b1c372ad24'),
42161:('f1d7cc64fb4452f05c498126312ebe29f30fbcf9','4752ba5dbc23f44d87826276bf6fd6b1c372ad24'),
324:('0700fb51560cfc8f896b2c812499d17c5b0bf6a7','be7d1fd1f6748bbdefc4fbacafbb11c6fc506d1d')}
VAULT='0xa3931d71877c0e7a3148cb7eb4463524fec27fbd'
SEEDS={1:['0xb4e16d0168e52d35cacd2c6185b44281ec28c9dc',VAULT],
324:['0xd0ce094412898760c2a5e37abec39b0e785b45ae'],
2741:[abstract.USDC_E,'0x9ebe3a824ca958e4b3da772d2065518f009cba62']}
V3={i:'0xc36442b4a4522e871399cd717abdd847ab11fe88' for i in [1,10,42161]}
V3[8453]='0x03a520b32c04bf3beef7beb72e919cf822ed34f1'
def fetch(url,payload=None):
    req=urllib.request.Request(url,None if payload is None else json.dumps(payload).encode(),
        {'Content-Type':'application/json','User-Agent':'HippieKit/1.0'})
    with urllib.request.urlopen(req,timeout=14) as r:return json.loads(r.read(6000000))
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
        self.url=os.getenv('RPC_'+str(i),'https://'+self.host)
        if int(self.rpc('eth_chainId',[]),16)!=i:raise ValueError('Wrong chain ID')
        self.block=self.rpc('eth_blockNumber',[])
        self.num=int(self.block,16)
    def rpc(self,m,p):
        if m not in ('eth_chainId','eth_blockNumber','eth_getBalance','eth_call','eth_getLogs'):raise ValueError('Read only')
        r=fetch(self.url,dict(id=1,jsonrpc='2.0',method=m,params=p))
        if 'error'in r:raise RuntimeError(str(r['error'].get('message','RPC error'))[:130])
        return r['result']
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
    def symbol(self,c):
        try:
            w=self.call(c,'95d89b41')
            raw=b''.join(x.to_bytes(32,'big') for x in w)
            s=(raw[64:64+w[1]] if len(w)>1 and w[0]==32 else raw).rstrip(b'\0').decode()
            if re.fullmatch(r'[A-Za-z0-9 ._+:/-]{1,24}',s):return s
        except Exception:pass
        return short(c)
    def discover(self,a,notes):
        try:
            url='https://'+self.index
            if self.i in (324,2741):
                r=fetch(url+'/api?'+urlencode(dict(module='account',action='addresstokenbalance',address=a,page=1,offset=100)))
                if r.get('status')!='1':raise RuntimeError('Index unavailable')
                if len(r['result'])>=100:notes.append('Index capped at 100 tokens')
                return [x['TokenAddress'] for x in r['result'] if x.get('TokenDivisor') not in ('',None) and x['TokenAddress'].lower()!=abstract.NATIVE]
            out=[];q={'type':'ERC-20'}
            for _ in range(3):
                r=fetch(url+'/api/v2/addresses/'+a+'/tokens?'+urlencode(q))
                for x in r['items']:
                    t=x['token'];out.append(t.get('address_hash') or t.get('address'))
                q=r.get('next_page_params')
                if not q:return out
            notes.append('Index capped at 3 pages')
            return out
        except Exception:
            notes.append('Token index unavailable. Checking registry, manual contracts and recent inbound transfers.')
            try:
                logs=self.rpc('eth_getLogs',[dict(fromBlock=hex(max(0,self.num-999)),toBlock=self.block,
                  topics=['0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef',None,'0x'+aw(a)])])
                return [x['address'] for x in logs if len(x['topics'])==3]
            except Exception:
                notes.append('Recent logs unavailable')
                return []
    def pair(self,c,a,b,t0,t1):
        if t0==t1:raise ValueError('Invalid pair')
        supply=self.value(c,'18160ddd')
        reserves=self.call(c,'0902f1ac')
        if len(reserves)!=3 or not 0<b<=supply:raise ValueError('Invalid reserves or supply')
        amounts=[r*b//supply for r in reserves[:2]]
        row=dict(kind='V2 LP',contract=c,tokens=[t0,t1],lp_raw=str(b),status='Estimated share',guide='Verify the factory and withdrawal router independently. No trusted route configured.')
        row['title']=self.symbol(t0)+' / '+self.symbol(t1)
        row['amount']=' + '.join(self.amount(t,n) for t,n in zip([t0,t1],amounts))
        try:
            f=addr(self.value(c,'c45a0155'))
            row['factory']=f
            if addr(self.value(f,'e6a43905'+aw(t0)+aw(t1)))!=c:raise ValueError('Pair mismatch')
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
    def inspect(self,c,a):
        b=self.value(c,'70a08231'+aw(a))
        if not b:return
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
    def scan(self,a,extra,stakes,myriad=True):
        notes=[];rows=[]
        out=dict(currency={56:'BNB',137:'POL'}.get(self.i,'ETH'),chain=self.name,id=self.i,block=self.num,wallet=a,explorer='https://'+self.explorer+'/address/',notes=notes,rows=rows)
        try:out['eth']=units(int(self.rpc('eth_getBalance',[a,self.block]),16))
        except Exception:notes.append('Native balance unavailable')
        found=self.discover(a,notes)
        cs=list(dict.fromkeys(x.lower() for x in extra+SEEDS.get(self.i,[])+found if isinstance(x,str) and ADDRESS.fullmatch(x)))
        if len(cs)>40:notes.append('First 40 contracts checked. Add more individually.')
        out['contracts']=len(cs[:40])
        with ThreadPoolExecutor(5) as pool:
            jobs={pool.submit(self.inspect,c,a):c for c in cs[:40]}
            for c in stakes:jobs[pool.submit(self.staking,c,a)]=c
            if self.i in V3:jobs[pool.submit(self.v3,a,notes)]='V3'
            if self.i==2741 and myriad:jobs[pool.submit(abstract.scan_myriad,a,self.block)]='Myriad'
            for job,c in jobs.items():
                try:
                    v=job.result()
                    if c=='Myriad':
                        out['myriad']=v
                        for src in v['errors']:notes.append('Myriad incomplete · '+src)
                        for x in v['positions']:
                            if x['status']=='market_check_failed':
                                notes.append('Myriad market #'+str(x['market_id'])+' unavailable')
                                continue
                            rows.append(dict(draft=x.get('draft'),outcome=x.get('outcome_id'),kind='Myriad',contract=abstract.MYRIAD,title='Market #'+str(x['market_id']),amount=x.get('simulated_payout','—')+' USDC.e',status=x['status'],guide='Check the same market in Myriad. A successful claim returns USDC.e on Abstract. Bridging is a separate step.'))
                    elif isinstance(v,list):rows.extend(v)
                    elif v:rows.append(v)
                except Exception as e:notes.append(c+' · '+str(e)[:100])
        rows.sort(key=lambda r:r['kind']=='Token')
        return out
