"""Fresh read-only quotes for explicitly supported single-call recovery routes.

No arbitrary calldata, external API transaction targets, approvals or signing.
The browser reconstructs and rechecks every call before asking the wallet.
"""
import time
from engine import AAVE, STAKELAND, VAULT, addr, aw, one, word
import portfolio as p

MEME='0xb131f4a55907b10d1f0a50d8ab8fa09ec342cd74'
STARGATE_AVAX_ROUTER='0x45a01e4e04f14f7a4a6702c74187c5f6222033cd'
STARGATE_AVAX_POOLS={
    '0x1205f31718499dbf1fca446663b532ef87481fe1':1,
}
KNOWN_VAULTS={1:VAULT,8453:p.VERANTA}
ROUTES={'stakeland','fuel','symbiotic','aave','vault','veranta-reward','stargate-avax'}


def quote(n,owner,route,contract,asset=None):
    if route not in ROUTES:
        raise ValueError('No verified exit adapter for this position')
    i=n.i
    def balance(c):
        return n.value(c,'70a08231'+aw(owner))
    def positive(v):
        if not isinstance(v,int) or not 0<v<2**256:
            raise ValueError('No available amount to recover')
        return v
    def token(c):
        return addr(n.value(c,'38d52e0f'))
    target=contract
    output=None
    expected=None
    if route=='stakeland' and i==1 and contract==STAKELAND:
        amount=positive(balance(contract))
        # Confirmed deployed unstake(uint256,tuple[]) with an empty reward proof array.
        # This is principal only, not a reward claim.
        data='e1c8455d'+word(amount)+word(64)+word(0)
        asset=MEME
        expected=amount
        label='Unstake MEME (principal only)'
        warning='No reward proofs are included. Check unclaimed rewards on StakeLand before unstaking.'
    elif route=='fuel' and i==1 and contract==p.FUEL_PREDEPOSIT and asset in p.FUEL_ASSETS:
        amount=positive(n.value(contract,'d4fac45d'+aw(owner)+aw(asset)))
        data='7bdbd122'+aw(asset)+aw(owner)+word(amount)
        expected=amount
        label='Withdraw legacy Fuel deposit'
        warning='This is an Ethereum Phase 1 deposit, not a FuelVM bridge. No bridge or transfer to a different wallet.'
    elif route=='symbiotic' and i==1:
        if n.value(p.SYMBIOTIC_COLLATERAL,'14887c58'+aw(contract))!=1:
            raise ValueError('Not a registered Symbiotic default collateral contract')
        amount=positive(balance(contract))
        asset=token(contract)
        data='f3fef3a3'+aw(owner)+word(amount)
        expected=amount
        label='Withdraw Symbiotic default collateral'
        warning='Default collateral only. Active vaults and queued withdrawals need separate routes.'
    elif route=='aave' and contract in AAVE.get(str(i),{}).get('tokens',{}):
        market=AAVE[str(i)]
        meta=market['tokens'][contract]
        asset=meta['asset']; target=meta.get('pool',market['pool'])
        if addr(n.value(contract,'b16a19de'))!=asset:
            raise ValueError('Aave underlying asset mismatch')
        account=n.call(target,'bf92857c'+aw(owner))
        if len(account)!=6 or account[1]:
            raise ValueError('Aave account has debt or health check unavailable. Use the protocol interface.')
        amount=positive(balance(contract))
        data='69328dec'+aw(asset)+word(amount)+aw(owner)
        expected=amount
        label='Withdraw Aave supply'
        warning='No debt at the checked block. Recheck account health and supply balance before signing.'
    elif route=='vault' and KNOWN_VAULTS.get(i)==contract:
        amount=positive(min(balance(contract),n.value(contract,'d905777e'+aw(owner))))
        asset=token(contract)
        expected=positive(n.value(contract,'4cdad506'+word(amount)))
        data='ba087652'+word(amount)+aw(owner)*2
        label='Redeem available vault shares'
        warning='Limited to currently redeemable shares. The preview can change; queued or locked shares are not included.'
    elif route=='veranta-reward' and i==8453 and contract==p.VERANTA_STAKING:
        stake=balance(contract)
        supply=n.value(contract,'18160ddd')
        stored=n.value(contract,'7e90d7ef'+aw(owner))
        pending=n.value(contract,'c4b3f43a'+aw(owner)+word(stake)+word(supply))
        amount=positive(stored+pending)
        asset=p.AVNT
        data='9a99b4f0'+aw(owner)+word(amount)
        expected=amount
        label='Claim Veranta AVNT rewards'
        warning='Rewards only. The staked principal is not withdrawn.'
    elif route=='stargate-avax' and i==43114 and contract in STARGATE_AVAX_POOLS:
        amount=positive(balance(contract))
        target=STARGATE_AVAX_ROUTER
        pool_id=STARGATE_AVAX_POOLS[contract]
        # Official Avalanche V1 USDC pool, ID 1.
        asset=addr(n.value(contract,'fc0c546a'))
        expected=positive(n.value(contract,'f6cd35ee'+word(amount)))
        data='c4de93a5'+word(pool_id)+word(amount)+aw(owner)
        label='Redeem Stargate V1 LP locally'
        warning='Local-chain redemption only. Pool liquidity can limit the payout; check the wallet simulation.'
    else:
        raise ValueError('Unsupported contract or network for this route')
    tx=dict(from_=owner,to=target,data='0x'+data,value='0x0')
    tx['from']=tx.pop('from_')
    output=n.rpc('eth_call',[tx,n.block])
    if route in ('aave','vault'):
        if output!='0x'+word(expected):
            raise ValueError('Withdrawal return does not match expected amount')
    elif route=='stargate-avax':
        # The router returns shared-decimal amount; reject zero and partial redemptions.
        if n.value(asset,'313ce567')!=6 or output!='0x'+word(expected):
            raise ValueError('Stargate complete redemption not confirmed')
    elif output!='0x':
        raise ValueError('Unexpected return from withdrawal function')
    if asset==p.ZERO:
        decimals,symbol=18,'ETH'
    else:
        decimals=n.value(asset,'313ce567')
        if not 0<=decimals<=36:raise ValueError('Invalid asset decimals')
        symbol=n.symbol(asset)
    fee=None
    try:
        gas=int(n.rpc('eth_estimateGas',[tx]),16)
        price=int(n.rpc('eth_gasPrice',[]),16)
        if gas>0 and price>0:fee=p.units(gas*price,18)
    except Exception:
        pass
    return dict(route=route,chainId=i,owner=owner,contract=contract,asset=asset,
                amount_raw=str(amount),expected_raw=str(expected),expected=p.units(expected,decimals)+' '+symbol,
                output=output,tx=tx,label=label,warning=warning,block=n.num,
                expires=int(time.time())+120,fee=fee)


def receipt(n,owner,tx_hash,expected_tx,asset,expected_raw):
    """Match the submitted call; report token Transfer evidence, not a balance guarantee."""
    from recovery import HASH, TRANSFER
    from abstract import words
    if not isinstance(tx_hash,str) or not HASH.fullmatch(tx_hash):
        raise ValueError('Invalid transaction hash')
    if not isinstance(expected_tx,dict) or expected_tx.get('from')!=owner or expected_tx.get('value')!='0x0':
        raise ValueError('Invalid tracked transaction')
    if (asset!=p.ZERO and not p.address(asset)) or not isinstance(expected_raw,str) or not expected_raw.isdigit() or not 0<int(expected_raw)<2**256:
        # Native ETH is allowed only as the explicit zero-address sentinel.
        raise ValueError('Invalid tracked asset or amount')
    tx=n.rpc('eth_getTransactionByHash',[tx_hash])
    rec=n.rpc('eth_getTransactionReceipt',[tx_hash])
    if not tx or not rec:return {'state':'pending'}
    if (tx['hash'].lower()!=tx_hash or rec['transactionHash'].lower()!=tx_hash
            or tx['from'].lower()!=owner or rec['from'].lower()!=owner
            or tx['to'].lower()!=expected_tx.get('to') or rec['to'].lower()!=expected_tx.get('to')
            or tx['input'].lower()!=expected_tx.get('data') or int(tx['value'],16)!=0
            or tx['blockHash']!=rec['blockHash'] or tx['blockNumber']!=rec['blockNumber']):
        raise ValueError('Transaction does not match the reviewed recovery call')
    status=int(rec['status'],16)
    if status==0:return {'state':'reverted'}
    if status!=1:raise ValueError('Invalid receipt status')
    if asset==p.ZERO:return {'state':'unverified','reason':'Native ETH payout not verified by ERC-20 transfer events. Check wallet balance changes.'}
    total=0
    for log in rec.get('logs',[]):
        topics=[v.lower() for v in log.get('topics',[])]
        if (log.get('removed') or log.get('address','').lower()!=asset or len(topics)!=3 or topics[0]!=TRANSFER):
            continue
        v,=words(log['data'])
        if topics[2]=='0x'+aw(owner):total+=v
        if topics[1]=='0x'+aw(owner):total-=v
    if total<int(expected_raw):
        return {'state':'unverified','reason':'Expected token transfer not established. Review actual wallet balance changes.'}
    return {'state':'confirmed','received_raw':str(total),'block':int(rec['blockNumber'],16)}
