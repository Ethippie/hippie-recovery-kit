import unittest
from engine import *
class Checks(unittest.TestCase):
    def test_address(self):
        self.assertEqual(split(VAULT+' '+VAULT,1),[VAULT])
        for x in ('0x'+'0'*40,'0x'+'1'*64,'words'):
            with self.assertRaises(ValueError):split(x,1)
    def test_readonly(self):
        with self.assertRaises(ValueError):Network.__new__(Network).rpc('eth_sendTransaction',[])
    def test_vault(self):
        n=Network.__new__(Network)
        n.i=1
        n.symbol=lambda c:'Token'
        n.value=lambda c,d: {'70a08231':10,'0dfe1681':0,'38d52e0f':1,'d905777e':8,'4cdad506':12,'313ce567':6}[d[:8]]
        for x in [12,0,9]:
            n.call=lambda *args:[x]
            row=n.inspect(VAULT,addr(2))
            self.assertEqual('draft' in row,x==12)
            if x==12:self.assertEqual(row['draft']['data'],'0xba087652'+word(8)+word(2)*2)
