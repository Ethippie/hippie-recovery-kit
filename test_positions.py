import unittest
from unittest.mock import Mock, patch
from engine import AAVE,Network,addr,aw,word


class Discovery(unittest.TestCase):
    def setUp(self):
        self.n = Network.__new__(Network)
        self.n.i = 1
        self.n.index = 'example.invalid'
        self.n.block = '0x1234'
        self.n.num = 4660
        self.wallet = addr(22)
        self.token, self.meta = next(iter(AAVE['1']['tokens'].items()))
        self.n.value = Mock(side_effect=[123,int(self.meta['asset'],16)])

    def test_supply(self):
        self.n.call = Mock(side_effect=[[0]*6,[123]])
        r = self.n.inspect(self.token,self.wallet)
        self.assertEqual(r['draft']['to'],AAVE['1']['pool'])
        self.assertEqual(r['draft']['data'],'0x69328dec'+aw(self.meta['asset'])+word(123)+aw(self.wallet))
        self.assertEqual(r['draft']['recipient'],self.wallet)

    def test_debt(self):
        self.n.call = Mock(return_value=[1,1,0,0,0,0])
        r = self.n.inspect(self.token,self.wallet)
        self.assertNotIn('draft',r)
        self.assertEqual(r['status'],'Debt outstanding')
        self.assertEqual(self.n.call.call_count,1)

    def test_mismatch(self):
        self.n.call = Mock(side_effect=[[0]*6,[122]])
        self.assertNotIn('draft',self.n.inspect(self.token,self.wallet))

    @patch('engine.fetch')
    def test_index_fallback(self,fetch):
        fetch.side_effect=[OSError(),[{'token':{'type':'ERC-20','address_hash':self.token}}]]
        self.assertEqual(self.n.discover(self.wallet,[]),[self.token])

    @patch('engine.fetch')
    def test_partial_index(self,fetch):
        fetch.side_effect=[{'items':[{'token':{'address':self.token}}],'next_page_params':{'page':2}},OSError(),OSError()]
        self.n.rpc=Mock(side_effect=[OSError(),[]])
        self.assertEqual(self.n.discover(self.wallet,[]),[self.token])
        self.assertEqual(self.n.rpc.call_count,2)
