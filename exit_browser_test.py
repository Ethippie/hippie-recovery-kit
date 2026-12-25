"""Optional end-to-end UI test; the injected wallet is entirely mocked."""
from playwright.sync_api import sync_playwright
import subprocess,time,os
from engine import STAKELAND,word,addr
from exits import MEME
W=addr(11); H='0x'+'b'*64
TX={'from':W,'to':STAKELAND,'data':'0xe1c8455d'+word(100)+word(64)+word(0),'value':'0x0'}
server=subprocess.Popen(['python','app.py','--no-browser'])
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox'])
  for variant in ('success','wrong_account','changed_balance','wrong_data','reject','unknown'):
   page=b.new_page(viewport={'width':390 if variant=='success' else 1200,'height':920})
   errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.add_init_script('''(() => {
    const variant=VARIANT, owner=OWNER
    window.sent=[]
    window.ethereum={isRabby:true,async request({method,params}){
      if(method==='eth_accounts'||method==='eth_requestAccounts')return [variant==='wrong_account'?'0x'+'e'.repeat(40):owner]
      if(method==='eth_chainId')return '0x1'
      if(method==='eth_call')return params[0].data.startsWith('0x70a08231')?'0x'+BigInt(variant==='changed_balance'?101:100).toString(16).padStart(64,'0'):'0x'
      if(method==='eth_sendTransaction'){window.sent.push(params[0]);if(variant==='reject')throw Object.assign(Error('Rejected'),{code:4001});if(variant==='unknown')throw Error('Connection lost');return '0x'+'b'.repeat(64)}
      throw Error('Unexpected mocked RPC '+method)
    }}
   })()'''.replace('VARIANT',repr(variant)).replace('OWNER',repr(W)))
   page.route('**/scan',lambda route:route.fulfill(json=dict(explorer='https://etherscan.io/address/',block=123,checked=6,contracts=8,eth='0.012',currency='ETH',notes=[],rows=[dict(kind='StakeLand',protocol='StakeLand',title='Staked MEME (sMEME)',amount='0.0000000000000001 MEME',usd='0.01',status='Deposit balance verified',guide='Manual instructions',contract=STAKELAND)])))
   def quote(route):
    tx=dict(TX)
    if variant=='wrong_data':tx['data']='0x095ea7b3'+word(1)+word(2)
    route.fulfill(json=dict(route='stakeland',chainId=1,owner=W,contract=STAKELAND,asset=MEME,amount_raw='100',expected_raw='100',expected='0.0000000000000001 MEME',output='0x',tx=tx,label='Unstake MEME (principal only)',warning='Rewards not included',block=123,expires=int(time.time())+120,fee='0.00002'))
   page.route('**/exit-quote',quote)
   page.route('**/exit-receipt',lambda route:route.fulfill(json={'state':'confirmed','received_raw':'100'}))
   page.goto('http://127.0.0.1:8765/')
   page.locator('#all').click()
   page.locator('#nets input[value="1"]').check()
   page.fill('#wallets',W);page.click('#run')
   page.get_by_role('button',name='Simulate withdrawal').click()
   assert page.evaluate('window.sent.length')==0
   if variant=='wrong_data':
    page.get_by_text('Quote calldata or output mismatch',exact=False).wait_for()
   else:
    page.get_by_role('button',name='Connect Rabby').click()
    if variant=='wrong_account':
     page.get_by_text('Select the scanned wallet before connecting',exact=False).wait_for()
     assert page.evaluate('window.sent.length')==0
    else:
     page.get_by_role('button',name='Review in wallet').click()
     if variant=='success':
      page.get_by_role('button',name='Check transaction').wait_for()
      assert page.evaluate('window.sent')==[TX]
      page.get_by_role('button',name='Check transaction').click()
      page.get_by_text('Confirmed receipt with expected token transfer',exact=False).wait_for()
     elif variant=='changed_balance':
      page.get_by_text('Position balance changed',exact=False).wait_for()
      assert page.evaluate('window.sent.length')==0
     elif variant=='reject':
      page.get_by_text('Wallet request rejected',exact=False).wait_for()
     elif variant=='unknown':
      page.get_by_text('Submission status unknown',exact=False).first.wait_for()
      assert page.get_by_role('button',name='Review in wallet').count()==0
   assert not errors,errors
   assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
   print(variant,'passed',flush=True)
   if variant=='success':page.screenshot(path='/tmp/hippie-ui-test.png',full_page=True)
   page.close()
  b.close()
finally:
 server.terminate();server.wait()
