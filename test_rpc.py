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

    @patch.dict(os.environ, {}, clear=True)
    @patch('engine.fetch')
    def test_soneium_403_then_400_then_success(self, fetch):
        seen = []
        def answer(url, payload):
            method = payload['method']
            seen.append((url,method))
            if 'publicnode' in url:
                raise HTTPError(url,403,'Forbidden',{},None)
            if 'rpc.soneium.org' in url and method == 'eth_blockNumber':
                raise HTTPError(url,400,'Bad Request',{},None)
            return {'id':1,'result':{'eth_chainId':'0x74c','eth_blockNumber':'0xff','eth_getBalance':'0x2'}[method]}
        fetch.side_effect = answer
        n = Network(1868)
        self.assertEqual(n.current,2)
        self.assertEqual(n.rpc('eth_getBalance',['wallet',n.block]),'0x2')
        self.assertEqual(seen[-1],('https://soneium.drpc.org','eth_getBalance'))
        self.assertEqual(len(seen),6)

    @patch.dict(os.environ, {}, clear=True)
    @patch('engine.fetch')
    def test_bob_all_four_and_wrong_chain(self, fetch):
        def answer(url, payload):
            if url.endswith('rpc.gobob.xyz'):
                raise HTTPError(url,400,'Bad Request',{},None)
            if 'thirdweb' in url:
                return {'id':1,'result':'0x1'}
            if 'sentio' in url:
                raise HTTPError(url,403,'Forbidden',{},None)
            return {'id':1,'result':{'eth_chainId':'0xed88','eth_blockNumber':'0xff'}[payload['method']]}
        fetch.side_effect = answer
        n = Network(60808)
        self.assertEqual(n.current,3)
        self.assertEqual(fetch.call_count,5)

    @patch.dict(os.environ, {}, clear=True)
    @patch('engine.fetch')
    def test_all_endpoints_fail_once(self, fetch):
        fetch.side_effect = lambda url,payload: (_ for _ in ()).throw(HTTPError(url,403,'Forbidden',{},None))
        with self.assertRaisesRegex(ConnectionError,r'failed on 4 RPC\(s\).*HTTP 403'):
            Network(60808)
        self.assertEqual(fetch.call_count,4)
        self.assertEqual(len(set(c.args[0] for c in fetch.call_args_list)),4)

    @patch.dict(os.environ, {}, clear=True)
    @patch('engine.fetch')
    def test_log_range_fallback_keeps_preferred_rpc(self, fetch):
        def answer(url, payload):
            method = payload['method']
            if method == 'eth_getLogs' and 'publicnode' in url:
                raise HTTPError(url,400,'Bad Request',{},None)
            return {'id':1,'result':{'eth_chainId':'0x74c','eth_blockNumber':'0xff','eth_getLogs':[]}[method]}
        fetch.side_effect = answer
        n = Network(1868)
        self.assertEqual(n.rpc('eth_getLogs',[{}]),[])
        self.assertEqual(n.current,0)
