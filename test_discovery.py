import time
import unittest
from unittest.mock import Mock
from engine import addr, word
from discovery import related, transfers, stake_quote, MEME, REGISTRY


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.n=Mock(i=2741,num=123,index='example.invalid')
        self.wallet=addr(1)
        self.other=addr(2)

    def test_incoming_registered_counterparty(self):
        self.n.value=lambda c,d: int(c==REGISTRY and d.endswith(word(2)))
        tx=dict(isError='0',value='123',to=self.wallet)
        items=[dict(tx,**{'from':addr(k)}) for k in (2,3,2)]
        data=related(self.n,self.wallet,Mock(return_value=dict(status='1',result=items)))
        self.assertEqual(data['accounts'],[dict(wallet=self.other,source='transfer')])

    def test_non_recursive(self):
        self.n.value.return_value=1
        fetch=Mock()
        self.assertTrue(related(self.n,self.wallet,fetch)['self'])
        fetch.assert_not_called()

    def test_broken_provider(self):
        self.n.value.side_effect=ConnectionError()
        data=related(self.n,self.wallet,Mock(side_effect=OSError()))
        self.assertFalse(data['accounts'])
        self.assertTrue(data['notes'])

    def test_past_nft_not_owned(self):
        self.n.value.return_value=2
        event=dict(contractAddress=self.other,tokenID='12',to=self.wallet)
        fetch=Mock(return_value=dict(status='1',result=[event]))
        self.assertEqual(transfers(self.n,self.wallet,fetch,[])[1],[])
        self.n.value.return_value=1
        self.assertEqual(transfers(self.n,self.wallet,fetch,[])[1][0]['token_id'],'12')

    def test_stale_price(self):
        quote=dict(symbol='MEME',price='1.25',timestamp=time.time())
        fetch=Mock(return_value={'coins':{MEME:quote}})
        self.assertEqual(stake_quote(2*10**18,fetch),'2.50')
        quote['timestamp']=0
        with self.assertRaises(ValueError):
            stake_quote(2*10**18,fetch)
