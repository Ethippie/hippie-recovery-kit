import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from engine import Network


class Failover(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    @patch('engine.fetch')
    def test_403_mid_scan(self, fetch):
        def answer(url, payload):
            method = payload['method']
            if method == 'eth_getBalance' and 'publicnode' in url:
                raise HTTPError(url,403,'Forbidden',{},None)
            return {'id':1,'result':{'eth_chainId':'0xa','eth_blockNumber':'0xff','eth_getBalance':'0x2'}[method]}
        fetch.side_effect = answer
        n = Network(10)
        self.assertEqual(n.rpc('eth_getBalance',['wallet',n.block]), '0x2')
        self.assertEqual(fetch.call_args_list[-2].args[1]['method'],'eth_chainId')
        self.assertEqual(fetch.call_args.args[1]['params'][1],'0xff')

    @patch.dict(os.environ, {'RPC_10':'https://custom.invalid'})
    @patch('engine.fetch',return_value={'id':1,'result':'0x1'})
    def test_override_wrong_chain(self, fetch):
        with self.assertRaisesRegex(ConnectionError,'Wrong chain'):
            Network(10)
        self.assertEqual(fetch.call_count,1)

    @patch('engine.fetch')
    def test_no_retry_revert(self, fetch):
        fetch.side_effect = [{'id':1,'result':'0xa'},{'id':1,'result':'0x1'},
                             {'id':1,'error':{'message':'execution reverted'}}]
        with self.assertRaisesRegex(RuntimeError,'reverted'):
            Network(10).call('0x1','')
        self.assertEqual(fetch.call_count,3)
