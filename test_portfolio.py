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
