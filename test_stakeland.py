import unittest
from unittest.mock import Mock,patch
from engine import Network, STAKELAND
class StakeLandTests(unittest.TestCase):
    def test_deposit(self):
        n=Network.__new__(Network);n.i=1;n.value=Mock(return_value=123);n.amount=Mock(return_value='123')
        r=n.inspect(STAKELAND,'0x'+'1'*40)
        self.assertEqual(r['protocol'],'StakeLand');self.assertEqual(r['amount'],'123 MEME');self.assertNotIn('draft',r)
    def test_zero(self):
        n=Network.__new__(Network);n.i=1;n.value=Mock(return_value=0)
        self.assertIsNone(n.inspect(STAKELAND,'0x'+'1'*40))
    def test_history_failure(self):
        n=Network.__new__(Network);n.i=1;n.index='example.invalid';notes=[]
        with patch('engine.fetch',side_effect=OSError):self.assertEqual(n.history('0x'+'1'*40,notes),[])
        self.assertTrue(notes)
