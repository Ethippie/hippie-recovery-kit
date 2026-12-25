import unittest
from unittest.mock import Mock
import exits as e
import portfolio as p
from engine import AAVE, STAKELAND, addr, aw, word
from recovery import TRANSFER

OWNER=addr(11)
BLOCK='0x12'
HASH='0x'+'b'*64
BH='0x'+'c'*64
class ExitQuotes(unittest.TestCase):
    def net(self,chain,values,output='0x'):
        n=Mock(i=chain,num=18,block=BLOCK)
        n.value.side_effect=values
        n.rpc.side_effect=lambda method,params: output if method=='eth_call' else '0x1'
        n.symbol.return_value='TOKEN'
        return n

    def test_stake_exact_no_reward_proofs(self):
        n=self.net(1,[100,18])
        q=e.quote(n,OWNER,'stakeland',STAKELAND)
        self.assertEqual(q['tx'],{'from':OWNER,'to':STAKELAND,'data':'0xe1c8455d'+word(100)+word(64)+word(0),'value':'0x0'})
        self.assertEqual(q['asset'],e.MEME)

    def test_reject_unknown_and_wrong_chain(self):
        for kind,chain,c in [('stakeland',8453,STAKELAND),('stakeland',1,addr(99)),('unknown',1,STAKELAND),('vault',1,addr(99))]:
            n=self.net(chain,[])
            with self.assertRaises(ValueError):e.quote(n,OWNER,kind,c)
            n.rpc.assert_not_called()

    def test_fuel_native_recipient(self):
        n=self.net(1,[10**16])
        q=e.quote(n,OWNER,'fuel',p.FUEL_PREDEPOSIT,p.ZERO)
        self.assertEqual(q['expected'],'0.01 ETH')
        self.assertEqual(q['tx']['data'],'0x7bdbd122'+word(0)+aw(OWNER)+word(10**16))

    def test_symbiotic_registered_only(self):
        n=self.net(1,[1,84*10**18,int(addr(22),16),18])
        q=e.quote(n,OWNER,'symbiotic',addr(21))
        self.assertEqual(q['tx']['data'],'0xf3fef3a3'+aw(OWNER)+word(84*10**18))
        n=self.net(1,[0])
        with self.assertRaises(ValueError):e.quote(n,OWNER,'symbiotic',addr(21))
        n.rpc.assert_not_called()

    def test_aave_health_and_recipient(self):
        c,meta=next(iter(AAVE['1']['tokens'].items()))
        n=self.net(1,[int(meta['asset'],16),100,18],'0x'+word(100))
        n.call.return_value=[0]*6
        q=e.quote(n,OWNER,'aave',c)
        self.assertEqual(q['tx']['data'],'0x69328dec'+aw(meta['asset'])+word(100)+aw(OWNER))
        n=self.net(1,[int(meta['asset'],16)])
        n.call.return_value=[0,1,0,0,0,0]
        with self.assertRaises(ValueError):e.quote(n,OWNER,'aave',c)
        n.rpc.assert_not_called()

    def test_vault_redeemable_not_entire_balance(self):
        n=self.net(1,[100,40,int(addr(22),16),42,18],'0x'+word(42))
        q=e.quote(n,OWNER,'vault',e.VAULT)
        self.assertEqual(q['tx']['data'],'0xba087652'+word(40)+aw(OWNER)*2)
        self.assertEqual(q['expected_raw'],'42')

    def test_veranta_rewards_only(self):
        n=self.net(8453,[1,100,20,3,18])
        q=e.quote(n,OWNER,'veranta-reward',p.VERANTA_STAKING)
        self.assertEqual(q['tx']['data'],'0x9a99b4f0'+aw(OWNER)+word(23))

    def test_stargate_no_partial_payout(self):
        c=next(iter(e.STARGATE_AVAX_POOLS))
        n=self.net(43114,[12,int(addr(25),16),13,6,6],'0x'+word(13))
        q=e.quote(n,OWNER,'stargate-avax',c)
        self.assertEqual(q['tx']['data'],'0xc4de93a5'+word(1)+word(12)+aw(OWNER))
        n=self.net(43114,[12,int(addr(25),16),13,6],'0x'+word(12))
        with self.assertRaises(ValueError):e.quote(n,OWNER,'stargate-avax',c)

    def test_revert_and_wrong_return_block(self):
        n=self.net(1,[100],'0x'+word(1))
        with self.assertRaises(ValueError):e.quote(n,OWNER,'stakeland',STAKELAND)
        n=self.net(1,[0])
        with self.assertRaises(ValueError):e.quote(n,OWNER,'stakeland',STAKELAND)


class ExitReceipt(unittest.TestCase):
    def setup(self):
        self.target=STAKELAND
        self.tx={'from':OWNER,'to':self.target,'data':'0x1234','value':'0x0'}
        self.actual=dict(hash=HASH,**{'from':OWNER},to=self.target,value='0x0',blockHash=BH,blockNumber=BLOCK,input='0x1234')
        self.rec=dict(transactionHash=HASH,**{'from':OWNER},to=self.target,blockHash=BH,blockNumber=BLOCK,status='0x1',
                      logs=[dict(address=e.MEME,topics=[TRANSFER,'0x'+aw(self.target),'0x'+aw(OWNER)],data='0x'+word(100))])
        self.n=Mock()
        self.n.rpc.side_effect=lambda method,params:self.actual if method=='eth_getTransactionByHash' else self.rec

    def test_erc20_receipt(self):
        self.setup()
        self.assertEqual(e.receipt(self.n,OWNER,HASH,self.tx,e.MEME,'100')['state'],'confirmed')
        self.rec['logs']=[]
        self.assertEqual(e.receipt(self.n,OWNER,HASH,self.tx,e.MEME,'100')['state'],'unverified')

    def test_native_unverified(self):
        self.setup()
        self.assertEqual(e.receipt(self.n,OWNER,HASH,self.tx,p.ZERO,'100')['state'],'unverified')

    def test_wrong_calldata_and_revert(self):
        self.setup()
        self.actual['input']='0x5678'
        with self.assertRaises(ValueError):e.receipt(self.n,OWNER,HASH,self.tx,e.MEME,'100')
        self.actual['input']='0x1234'
        self.rec['status']='0x0'
        self.assertEqual(e.receipt(self.n,OWNER,HASH,self.tx,e.MEME,'100')['state'],'reverted')
