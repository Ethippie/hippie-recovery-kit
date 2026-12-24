from playwright.sync_api import sync_playwright
import subprocess,time,os
from portfolio import ARB_PAIR,ARB_ROUTER,ARB_ASSETS,pad,word,addr
W=addr(11)
H='0x'+'b'*64
DATA='0x095ea7b3'+pad(ARB_ROUTER)+word(100)
REMDATA='0xbaa2abde'+''.join(map(pad,ARB_ASSETS))+word(100)+word(9)+word(19)+pad(W)
def fixture(approved=False):
    deadline=int(time.time()+600)
    data=REMDATA+word(deadline) if approved else DATA
    fields=dict(tokenA=ARB_ASSETS[0],tokenB=ARB_ASSETS[1],liquidity='100',amountAMin='9',amountBMin='19',to=W,deadline=str(deadline)) if approved else dict(spender=ARB_ROUTER,amount='100')
    return dict(block=123,router=ARB_ROUTER,pair=ARB_PAIR,owner=W,lp='0.0000000000000001',allowance='0.0000000000000001' if approved else '0',estimated=['0.00000000000000001','0.00002'],receive=['0.00000000000000001','0.00002'],state='remove' if approved else 'approve',fields=fields,target=ARB_ROUTER if approved else ARB_PAIR,deadline=deadline,expires=int(time.time()+180),lp_raw='100',allowance_raw='100' if approved else '0',tx=dict(to=ARB_ROUTER if approved else ARB_PAIR,data=data,**{'from':W},value='0x0'))
server=subprocess.Popen(['python','app.py','--no-browser'])
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH'),args=['--no-sandbox'])
  for variant in ('success','eip6963','wrong_chain','wrong_account','changed_balance','reject','unknown','no_wallet'):
   page=b.new_page(viewport={'width':375 if variant=='success' else 1200,'height':900})
   errors=[]
   page.on('pageerror',lambda e: errors.append(str(e)))
   if variant!='no_wallet':
    page.add_init_script('''(() => {
     const opts=VARIANT, owner=OWNER
     window.sent=[]; window.approved=false
     const hex=n=>BigInt(n).toString(16).padStart(64,'0')
     const mock={isRabby:true,on(){},removeListener(){},async request({method,params}){
      if(method==='eth_accounts'||method==='eth_requestAccounts')return [opts==='wrong_account'?'0x'+'e'.repeat(40):owner]
      if(method==='eth_chainId')return opts==='wrong_chain'?'0x1':'0xa4b1'
      if(method==='wallet_switchEthereumChain')throw Error('Network switch rejected')
      if(method==='eth_call'){
       const code=params[0].data.slice(0,10)
       if(code==='0x70a08231')return '0x'+hex(opts==='changed_balance'?101:100)
       if(code==='0xdd62ed3e')return '0x'+hex(window.approved?100:0)
       return code==='0x095ea7b3'?'0x'+hex(1):'0x'+hex(10)+hex(20)
      }
      if(method==='eth_sendTransaction'){
       window.sent.push(params[0])
       if(opts==='reject')throw Object.assign(Error('Rejected'),{code:4001})
       if(opts==='unknown')throw Error('Connection lost')
       window.approved=true;return '0x'+(window.sent.length===1?'b':'c').repeat(64)
      }
      throw Error('Unexpected '+method)
     }}
     if(opts==='eip6963')window.addEventListener('eip6963:requestProvider',()=>window.dispatchEvent(new CustomEvent('eip6963:announceProvider',{detail:{info:{name:'Rabby'},provider:mock}})))
     else window.ethereum=mock
    })()'''.replace('VARIANT',repr(variant)).replace('OWNER',repr(W)))
   quotes=[]
   page.route('**/scan',lambda route:route.fulfill(json=dict(explorer='https://arbiscan.io/address/',block=123,checked=6,contracts=8,eth='0.012',currency='ETH',notes=[],rows=[dict(exitCheck=True,kind='V2 LP',protocol='Arbswap',title='WETH / USDC.e',amount='a + b',status='Estimated share',parts=['0.01','0.02'],contract=ARB_PAIR)])))
   def quote(route):
    q=fixture(bool(quotes));quotes.append(q)
    route.fulfill(json=q)
   page.route('**/arbswap-exit',quote)
   def verify(route):
    h=route.request.post_data_json['hash']
    approval=h==H
    route.fulfill(json=dict(state='confirmed',step='approve' if approval else 'remove',data=quotes[0 if approval else 1]['tx']['data'],received=['0.01','0.02']))
   page.route('**/arbswap-receipt',verify)
   page.goto('http://127.0.0.1:8765/')
   for box in page.locator('#nets input:checked').all()[::-1]:
    if box.get_attribute('value')!='42161':box.uncheck()
   page.fill('#wallets',W)
   page.click('#run')
   page.get_by_role('button',name='Recover funds').click()
   if variant=='no_wallet':
    page.get_by_text('No compatible wallet detected',exact=False).wait_for()
   else:
    page.get_by_role('button',name='Connect Rabby').click()
    if variant=='wrong_chain':
     page.get_by_text('Network switch rejected',exact=False).wait_for()
     assert page.evaluate('window.sent.length')==0
    elif variant=='wrong_account':
     page.get_by_text('Select the scanned address',exact=False).wait_for()
     assert page.evaluate('window.sent.length')==0
    else:
     page.get_by_role('button',name='Approve exact ALP amount').click()
     if variant in ('success','eip6963'):
      page.get_by_role('button',name='Remove liquidity',exact=True).wait_for(timeout=10000)
      assert page.evaluate('window.sent.length')==1
      page.get_by_role('button',name='Remove liquidity',exact=True).click()
      page.get_by_text('Withdrawal confirmed by on-chain transfer events',exact=False).wait_for(timeout=10000)
      assert page.evaluate('window.sent')==[q['tx'] for q in quotes]
      print('success: separate prompts, exact ALP, direct recipient, receipt')
     elif variant=='changed_balance':
      page.get_by_text('LP balance or allowance changed',exact=False).wait_for()
      assert page.evaluate('window.sent.length')==0
     elif variant=='reject':
      page.get_by_text('Request rejected',exact=False).wait_for()
      assert page.evaluate('window.sent.length')==1
     elif variant=='unknown':
      page.get_by_text('Submission status is unknown',exact=False).wait_for()
      assert page.get_by_role('button',name='Approve exact ALP amount').count()==0
   assert not errors,errors
   assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
   print(variant,'passed')
   page.close()
  b.close()
finally:
 server.terminate()
 server.wait()
