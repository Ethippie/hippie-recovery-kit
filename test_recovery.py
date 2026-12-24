import unittest
from unittest.mock import Mock
from abstract import word
from portfolio import ARB_PAIR,ARB_ROUTER,ARB_ASSETS,pad,addr
from recovery import verify_receipt,APPROVAL,TRANSFER

W=addr(11)
H='0x'+'b'*64
BLOCK='0x123'
BH='0x'+'c'*64
LP=100
ZERO='0x'+'0'*40
def log(token,event,src,dst,amount):
    return dict(address=token,topics=[event,'0x'+pad(src),'0x'+pad(dst)],data='0x'+word(amount))

class Receipt(unittest.TestCase):
    def setUp(self):
        self.n=Mock(i=42161)
        self.tx=dict(hash=H,**{'from':W},to=ARB_PAIR,value='0x0',blockHash=BH,blockNumber=BLOCK,
                     input='0x095ea7b3'+pad(ARB_ROUTER)+word(LP))
        self.rec=dict(transactionHash=H,**{'from':W},to=ARB_PAIR,blockHash=BH,blockNumber=BLOCK,
                      status='0x1',logs=[log(ARB_PAIR,APPROVAL,W,ARB_ROUTER,LP)])
        self.n.rpc.side_effect=lambda method,params: self.tx if method=='eth_getTransactionByHash' else self.rec

    def removal(self):
        self.tx.update(to=ARB_ROUTER,input='0xbaa2abde'+''.join(map(pad,ARB_ASSETS))+word(LP)+word(10)+word(20)+pad(W)+word(999))
        self.rec.update(to=ARB_ROUTER,logs=[
            log(ARB_PAIR,TRANSFER,W,ARB_PAIR,LP),log(ARB_PAIR,TRANSFER,ARB_PAIR,ZERO,LP),
            log(ARB_ASSETS[0],TRANSFER,ARB_PAIR,W,11),log(ARB_ASSETS[1],TRANSFER,ARB_PAIR,W,21)])

    def test_approval(self):
        self.assertEqual(verify_receipt(self.n,W,H)['state'],'confirmed')

    def test_pending(self):
        self.rec=None
        self.assertEqual(verify_receipt(self.n,W,H)['state'],'pending')

    def test_approval_missing_event(self):
        self.rec['logs']=[]
        self.assertEqual(verify_receipt(self.n,W,H)['state'],'unverified')

    def test_receipt_revert(self):
        self.rec['status']='0x0'
        self.assertEqual(verify_receipt(self.n,W,H)['state'],'reverted')

    def test_removal_transfers(self):
        self.removal()
        r=verify_receipt(self.n,W,H)
        self.assertEqual(r['state'],'confirmed')
        self.assertEqual(r['received'],['0.000000000000000011','0.000021'])

    def test_removal_wrong_recipient(self):
        self.removal()
        self.tx['input']=self.tx['input'][:-128]+pad(addr(12))+word(999)
        with self.assertRaises(ValueError):verify_receipt(self.n,W,H)

    def test_fake_or_missing_transfer(self):
        self.removal()
        self.rec['logs'][-1]=log(ARB_ASSETS[1],TRANSFER,ARB_PAIR,addr(12),21)
        self.assertEqual(verify_receipt(self.n,W,H)['state'],'unverified')

    def test_other_sender_or_value(self):
        self.tx['value']='0x1'
        with self.assertRaises(ValueError):verify_receipt(self.n,W,H)
