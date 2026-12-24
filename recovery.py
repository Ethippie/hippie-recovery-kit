"""Read-only receipt verification for the supported Arbitrum One exit."""
import re
from abstract import words, units
from portfolio import ARB_PAIR, ARB_ROUTER, ARB_ASSETS, pad

HASH = re.compile(r'0x[0-9a-f]{64}')
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
APPROVAL = '0x8c5be1e5ebec7d5bd14f71427d1e84f3dd0314c0f7b2291e5b200ac8c7c3b925'


def verify_receipt(n, owner, tx_hash):
    if n.i != 42161 or not HASH.fullmatch(tx_hash):
        raise ValueError('Invalid chain or transaction hash')
    tx = n.rpc('eth_getTransactionByHash', [tx_hash])
    receipt = n.rpc('eth_getTransactionReceipt', [tx_hash])
    if not tx or not receipt:
        return {'state': 'pending'}
    if (tx['hash'].lower() != tx_hash or receipt['transactionHash'].lower() != tx_hash
            or tx['from'].lower() != owner or receipt['from'].lower() != owner
            or tx['to'].lower() != receipt['to'].lower()
            or tx['blockHash'] != receipt['blockHash'] or tx['blockNumber'] != receipt['blockNumber']
            or int(tx['value'], 16) != 0):
        raise ValueError('Transaction does not match this wallet')
    data = tx['input'].lower()
    values = words('0x' + data[10:])
    target = tx['to'].lower()
    if (target == ARB_PAIR and data[:10] == '0x095ea7b3' and len(values) == 2
            and values[0] == int(ARB_ROUTER, 16) and values[1] > 0):
        step = 'approve'
    elif (target == ARB_ROUTER and data[:10] == '0xbaa2abde' and len(values) == 7
          and values[:2] == [int(a, 16) for a in ARB_ASSETS] and all(values[2:5])
          and values[5] == int(owner, 16)):
        step = 'remove'
    else:
        raise ValueError('Transaction is outside the supported recovery route')

    status = int(receipt['status'], 16)
    if status == 0:
        return dict(state='reverted', step=step, data=data)
    if status != 1:
        raise ValueError('Unknown receipt status')
    logs = receipt['logs']
    def total(token, event, sender, recipient):
        amount = 0
        topics = [event, '0x' + pad(sender), '0x' + pad(recipient)]
        for log in logs:
            if log.get('removed') or log.get('address', '').lower() != token:
                continue
            if [x.lower() for x in log.get('topics', [])] == topics:
                v, = words(log['data'])
                amount += v
        return amount

    if step == 'approve':
        if total(ARB_PAIR, APPROVAL, owner, ARB_ROUTER) != values[1]:
            return dict(state='unverified', step=step, data=data)
        return dict(state='confirmed', step=step, data=data, block=int(receipt['blockNumber'],16))
    lp_sent = total(ARB_PAIR, TRANSFER, owner, ARB_PAIR)
    lp_burned = total(ARB_PAIR, TRANSFER, ARB_PAIR, '0x'+'0'*40)
    received = [total(t, TRANSFER, ARB_PAIR, owner) for t in ARB_ASSETS]
    if lp_sent != values[2] or lp_burned < values[2] or any(x < m for x,m in zip(received, values[3:5])):
        return dict(state='unverified', step=step, data=data)
    return dict(state='confirmed', step=step, data=data, block=int(receipt['blockNumber'],16),
                received=[units(received[0]), units(received[1],6)])
