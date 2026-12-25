import unittest
from unittest.mock import Mock,patch

import portfolio as p
from engine import Network

W=p.addr(11)
T=p.addr(12)
D=p.addr(13)


class Portfolio(unittest.TestCase):
    def test_multicall_partial_revert(self):
        n=Mock()
        n.call.return_value=[32,2,64,192,1,64,32,8,0,64,0]
        self.assertEqual(p.batch(n,[(T,'12345678'),(D,'12345678')],[]),[[8],None])

    def test_rpc_failure_is_visible(self):
        n=Mock()
        n.call.side_effect=ConnectionError()
        notes=[]
        self.assertEqual(p.batch(n,[(T,'12345678')],notes),[None])
        self.assertTrue(notes)

    def test_factory_discovery(self):
        n=Mock()
        n.value.return_value=2
        report={}
        with patch.object(p,'batch',side_effect=[[[12],[13]],[[0],[99]]]) as calls:
            self.assertEqual(p.arbswap(n,W,[],report),{D:99})
            self.assertEqual(calls.call_args.args[1][-1],(D,'70a08231'+p.pad(W)))
        self.assertEqual(report['Arbswap pairs'],2)

    @patch.object(p,'REG',{'130':{'reul':T}})
    def test_reward(self):
        n=Mock(i=130)
        for amount in (0,10**18):
            n.value.return_value=amount
            rows,_,_=p.classify(n,W,None,[],False,None)
            self.assertEqual(len(rows),int(bool(amount)))
            if amount:
                self.assertTrue(rows[0]['reward'])
                self.assertNotIn('draft',rows[0])

    @patch.object(p,'REG',{})
    @patch.object(p,'balances',return_value={T:4,D:6})
    def test_supply_and_debt(self,_):
        market={'tokens':{T:dict(debt=D,symbol='A',decimals=6)}}
        rows,_,known=p.classify(Mock(i=130),W,market,[],False,None)
        self.assertEqual(known,{T:4})
        self.assertTrue(rows[0]['liability'])

    def test_pendle_wrong_chain(self):
        n=Mock(i=1)
        fetch=Mock(return_value={'positions':[{'chainId':5000,'openPositions':[{}]}]})
        report={}
        p.pendle(n,W,[],[],fetch,report)
        n.call.assert_not_called()
        self.assertEqual(report['Pendle markets'],0)

    @patch.object(p,'indexed_protocols',return_value=[])
    @patch.object(p,'classify',return_value=([],{ 'Aave reserves':1 },{T:777}))
    def test_details_failure_keeps_lp(self,*_):
        n=Network.__new__(Network)
        n.i,n.num,n.name,n.explorer,n.current,n.block=42161,1,'Arbitrum','example.org',0,'0x1'
        n.rpc=Mock(return_value='0x0')
        n.v3=Mock(return_value=[])
        n.inspect=Mock(side_effect=ConnectionError())
        result=n.scan(W,[],[],False,False)
        self.assertEqual(result['rows'][0]['protocol'],'Arbswap')
        self.assertEqual(result['rows'][0]['amount'],'777 raw')
        self.assertTrue(result['notes'])
        n.inspect.assert_any_call(T,W,777)

    def test_pair_share(self):
        n=Network.__new__(Network)
        symbols=[[int.from_bytes(x.ljust(32,b'\0'),'big')] for x in (b'AAA',b'BBB')]
        with patch.object(p,'batch',side_effect=[
                [[12],[13],[100],[400,600,0]],[[2],symbols[0],[1],symbols[1]]]):
            r=p.pair_details(n,W,50)
        self.assertEqual(r['title'],'AAA / BBB')
        self.assertEqual(r['parts'],['2','30'])
        self.assertNotIn('draft',r)


class ArbswapExit(unittest.TestCase):
    def setUp(self):
        self.n=Mock(i=42161,num=123)
        self.n.rpc.side_effect=['0x10000','0x10']
        self.n.call.return_value=[1]
        self.data=[[int(c,16)] for c in (p.FACTORY,p.FACTORY,p.ARB_PAIR,*p.ARB_ASSETS)]
        self.data.extend([[18],[18],[6],[100],[0],[1000],[100000,50000,1]])
        mock=patch.object(p,'batch',return_value=self.data)
        mock.start()
        self.addCleanup(mock.stop)

    def test_exact_approval(self):
        result=p.arbswap_exit(self.n,W)
        self.assertEqual(result['state'],'approve')
        self.assertEqual(result['fields'],dict(spender=p.ARB_ROUTER,amount='100'))
        self.n.call.assert_called_once_with(p.ARB_PAIR,'095ea7b3'+p.pad(p.ARB_ROUTER)+p.word(100),W)
        self.assertIn('fee',result)

    def test_router_mismatch(self):
        self.data[0]=[1]
        with self.assertRaises(ValueError):p.arbswap_exit(self.n,W)
        self.n.call.assert_not_called()

    def test_partial_permission(self):
        self.data[9]=[50]
        result=p.arbswap_exit(self.n,W)
        self.assertEqual(result['state'],'partial')
        self.assertNotIn('fields',result)
        self.n.call.assert_not_called()

    def test_remove_to_owner(self):
        self.data[9]=[100]
        self.n.call.return_value=[10000,5000]
        self.n.rpc.side_effect=ConnectionError()
        result=p.arbswap_exit(self.n,W)
        self.assertEqual(result['state'],'remove')
        self.assertEqual(result['fields']['to'],W)
        self.assertEqual(result['fields']['amountAMin'],'9950')
        self.assertEqual(result['fields']['amountBMin'],'4975')
        self.assertNotIn('fee',result)
        target,code,sender=self.n.call.call_args.args
        self.assertEqual((target,code[:8],sender),(p.ARB_ROUTER,'baa2abde',W))
        self.assertEqual(code[-128:-64],p.pad(W))

    def test_failed_checks(self):
        self.n.i=1
        with self.assertRaises(ValueError):p.arbswap_exit(self.n,W)
        self.n.i=42161
        self.n.call.return_value=[0]
        with self.assertRaises(ValueError):p.arbswap_exit(self.n,W)
        self.data[9]=[100]
        self.n.call.return_value=[9949,5000]
        with self.assertRaises(ValueError):p.arbswap_exit(self.n,W)
        self.data[3]=None
        with self.assertRaises(ValueError):p.arbswap_exit(self.n,W)


class FuelPredeposit(unittest.TestCase):
    @patch.object(p,'batch')
    def test_native_deposit_and_own_recipient(self,batch):
        n=Mock(i=1,block='0xa')
        n.rpc.return_value='0x'
        rows,notes,report=[],[],{}
        batch.return_value=[[10**16]]+[[0]]*(len(p.FUEL_ASSETS)-1)
        p.fuel_predeposits(n,W,notes,rows,report)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['amount'],'0.01 ETH')
        self.assertEqual(rows[0]['withdrawal_parameters']['to'],W)
        self.assertEqual(rows[0]['status'],'Withdraw call passed · payout unverified')
        self.assertEqual(batch.call_args.args[1][0],(p.FUEL_PREDEPOSIT,'d4fac45d'+p.pad(W)+p.word(0)))
        self.assertEqual(n.rpc.call_args.args,('eth_call',[{'from':W,'to':p.FUEL_PREDEPOSIT,'data':'0x7bdbd122'+p.word(0)+p.pad(W)+p.word(10**16)},'0xa']))
        self.assertEqual(report['Fuel predeposit assets'],len(p.FUEL_ASSETS))

    @patch.object(p,'batch')
    def test_zero_and_partial_results(self,batch):
        n=Mock(i=1)
        batch.return_value=[[0],None]+[[0]]*(len(p.FUEL_ASSETS)-2)
        rows,notes,report=[],[],{}
        p.fuel_predeposits(n,W,notes,rows,report)
        self.assertEqual(rows,[])
        self.assertTrue(notes)
        n.rpc.assert_not_called()

    @patch.object(p,'batch')
    def test_token_kept_if_withdraw_reverts(self,batch):
        n=Mock(i=1,block='0xa')
        n.rpc.side_effect=RuntimeError('Contract reverted')
        assets=list(p.FUEL_ASSETS)
        i=assets.index('0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48')
        batch.return_value=[[10**6 if j==i else 0] for j in range(len(assets))]
        rows=[]
        p.fuel_predeposits(n,W,[],rows,{})
        self.assertEqual(rows[0]['amount'],'1 USDC')
        self.assertEqual(rows[0]['status'],'Deposit balance verified')
        self.assertIn('simulation',rows[0]['reason'])

    @patch.object(p,'batch')
    def test_other_network_ignored(self,batch):
        p.fuel_predeposits(Mock(i=8453),W,[],[],{})
        batch.assert_not_called()


class ExpandedDiscovery(unittest.TestCase):
    def test_symbiotic_factory_positions(self):
        n=Mock(i=1)
        n.value.side_effect=[2,12]
        n.symbol.return_value='ETHFI'
        n.amount.return_value='84'
        rows,report,notes=[],{},[]
        with patch.object(p,'batch',side_effect=[[[13],[14]],[[84*10**18],[0]]]):
            p.symbiotic(n,W,notes,rows,report,False)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['amount'],'84 ETHFI')
        self.assertEqual(rows[0]['contract'],D)
        self.assertEqual(report['Symbiotic collateral contracts'],2)
        self.assertNotIn('draft',rows[0])

    def test_symbiotic_registry_partial_visible(self):
        n=Mock(i=1)
        n.value.return_value=2
        notes=[]
        with patch.object(p,'batch',return_value=[[13],None]):
            self.assertEqual(p.registry_entities(n,p.SYMBIOTIC_COLLATERAL,notes,{},'Factory',2),[D])
        self.assertTrue(notes)

    def test_veranta_rewards_only(self):
        n=Mock(i=8453)
        rows,report=[],{}
        with patch.object(p,'batch',side_effect=[[[0],[100],[10**18]],[[0]]]):
            p.veranta_staking(n,W,[],rows,report)
        self.assertEqual(rows[0]['reward_amount'],'1 AVNT')
        self.assertEqual(rows[0]['staked_raw'],'0')
        self.assertEqual(rows[0]['parts'],['1 AVNT rewards'])
        self.assertNotIn('draft',rows[0])

    def test_veranta_stake_plus_accrued(self):
        rows=[]
        n=Mock(i=8453)
        with patch.object(p,'batch',side_effect=[[[10**18],[10**20],[2*10**18]],[[10**18]]]):
            p.veranta_staking(n,W,[],rows,{})
        self.assertEqual(rows[0]['parts'],['1 AVNT','3 AVNT rewards'])
        self.assertEqual(rows[0]['tokens'],[p.AVNT,p.AVNT])

    def test_liquid_staking_dust(self):
        token=next(iter(p.LIQUID_STAKING))
        rows=[]
        with patch.object(p,'balances',return_value={token:1}):
            p.liquid_staking(Mock(i=1),W,[],rows,{})
        self.assertEqual(rows[0]['amount'],'0.000000000000000001 eETH')
        self.assertTrue(rows[0]['wallet_receipt'])

    def test_pendle_lp_share_and_rewards(self):
        n=Mock(i=5000)
        market=p.addr(20)
        n.call.side_effect=[[12,13,14],[400,200,100],[32,1,15],[32,1,7]]
        n.value.side_effect=RuntimeError()
        n.symbol.side_effect=lambda t:'PT' if t==D else 'SY'
        n.amount.side_effect=lambda t,v:str(v)
        rows=[]
        fetch=Mock(return_value={'positions':[{'chainId':5000,'openPositions':[{'marketId':'5000-'+market}]}]})
        with patch.object(p,'balances',return_value={market:10}):
            p.pendle(n,W,[],rows,fetch,{})
        self.assertEqual(rows[0]['parts'],['40 PT','20 SY'])
        self.assertEqual(rows[0]['rewards'][0]['raw'],'7')
        self.assertNotIn('draft',rows[0])
        self.assertEqual(n.call.call_args.args,(market,'9262187b'+p.pad(W),W))

    def test_history_staking_is_only_candidate(self):
        n=Mock(i=1)
        n.amount.side_effect=lambda t,v:str(v)
        n.symbol.return_value='TKN'
        rows=[]
        with patch.object(p,'batch',side_effect=[[[12],[13]],[[53],[10]]]):
            p.history_staking(n,W,[{'contract':p.addr(20)}],[],rows,{})
        self.assertTrue(rows[0]['candidate'])
        self.assertEqual(rows[0]['status'],'Unverified staking interface')
        self.assertNotIn('draft',rows[0])

    def test_history_ordinary_contract_not_staking(self):
        rows=[]
        with patch.object(p,'batch',side_effect=[[None,[13]],[]]):
            p.history_staking(Mock(i=1),W,[{'contract':p.addr(20)}],[],rows,{})
        self.assertEqual(rows,[])
