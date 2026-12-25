'use strict';
// Verified single-call routes only. No external API transaction data, approvals or signatures.
const ExitFlow=(()=>{
 const STAKE='0xc059a531b4234d05e9ef4ac51028f7e6156e2cce', MEME='0xb131f4a55907b10d1f0a50d8ab8fa09ec342cd74',
 FUEL='0x19b5cc75846bf6286d599ec116536a333c4c2c14', SYM='0x1bc8fcfbe6aa17e4a7610f51b888f34583d202ec',
 VERANTA='0xd546040f08e6b3a4f1d21683b9bd9935d73bd9e9', AVNT='0x696f9436b67233384889472cd7cd58a6fb5df4f1',
 VAULTS={1:'0xa3931d71877c0e7a3148cb7eb4463524fec27fbd',8453:'0x944766f715b51967e56afde5f0aa76ceacc9e7f9'},
 STARGATE='0x1205f31718499dbf1fca446663b532ef87481fe1', STARGATE_ROUTER='0x45a01e4e04f14f7a4a6702c74187c5f6222033cd',
 ZERO='0x'+'0'.repeat(40), TRANSFER='0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
 const address=x=>typeof x==='string'&&/^0x[0-9a-f]{40}$/.test(x), hash=x=>typeof x==='string'&&/^0x[0-9a-f]{64}$/i.test(x)
 const require=(v,msg)=>{if(!v)throw Error(msg)}
 const uint=x=>{require(typeof x==='string'&&/^\d{1,78}$/.test(x)&&BigInt(x)<2n**256n,'Invalid amount');return BigInt(x)}
 const w=x=>x.toString(16).padStart(64,'0'), aw=x=>{require(address(x),'Invalid address');return w(BigInt(x))}
 const wallets=new Map()
 let busy=false,registry
 function discover(){
  window.dispatchEvent(new Event('eip6963:requestProvider'))
  const e=window.ethereum
  for(const p of Array.isArray(e?.providers)?e.providers:[e])if(p?.request&&!wallets.has(p))wallets.set(p,p.isRabby?'Rabby':p.isMetaMask?'MetaMask':'Browser wallet')
 }
 window.addEventListener('eip6963:announceProvider',e=>{const p=e.detail?.provider;if(p?.request)wallets.set(p,String(e.detail?.info?.name||'Browser wallet').slice(0,60))})
 function route(r,row){
  if(row.candidate||row.liability||row.wallet_receipt||row.exitCheck)return null
  const i=r.id,c=row.contract
  if(i===1&&c===STAKE&&row.protocol==='StakeLand')return 'stakeland'
  if(i===1&&c===FUEL&&row.protocol==='Fuel')return 'fuel'
  if(i===1&&row.protocol==='Symbiotic'&&row.title.startsWith('Default collateral · '))return 'symbiotic'
  if(row.protocol==='Aave V3'&&row.kind==='Lending')return 'aave'
  if(VAULTS[i]===c&&row.kind==='ERC-4626')return 'vault'
  if(i===8453&&c===VERANTA&&row.protocol==='Veranta'&&BigInt(row.pending_raw||'0')>0n)return 'veranta-reward'
  if(i===43114&&c===STARGATE&&row.protocol==='Stargate')return 'stargate-avax'
  return null
 }
 async function registryData(){
  if(!registry){const resp=await fetch('/aave.json');require(resp.ok,'Aave registry unavailable');registry=await resp.json()}
  return registry
 }
 async function validate(q,r,row,kind){
  const c=row.contract,a=r.wallet,i=r.id
  require(address(c)&&address(a)&&a!==ZERO&&q.route===kind&&q.chainId===i&&q.owner===a&&q.contract===c&&
    Number.isSafeInteger(q.expires)&&Date.now()<q.expires*1000&&q.expires*1000<Date.now()+180000,'Quote expired or position mismatch')
  const amt=uint(q.amount_raw),expected=uint(q.expected_raw)
  require(amt>0n&&expected>0n&&address(q.asset),'Invalid recovery amount')
  let to=c,data,asset=q.asset,output='0x'
  if(kind==='stakeland'){
   require(i===1&&c===STAKE&&asset===MEME&&expected===amt,'StakeLand route mismatch')
   data='e1c8455d'+w(amt)+w(64n)+w(0n)
  }else if(kind==='fuel'){
   require(i===1&&c===FUEL&&row.tokens?.[0]===asset&&expected===amt,'Fuel asset mismatch')
   data='7bdbd122'+aw(asset)+aw(a)+w(amt)
  }else if(kind==='symbiotic'){
   require(i===1&&row.tokens?.[0]===asset&&asset!==ZERO&&expected===amt,'Symbiotic asset mismatch')
   data='f3fef3a3'+aw(a)+w(amt)
  }else if(kind==='aave'){
   const m=(await registryData())[i],t=m?.tokens?.[c]
   require(t&&t.asset===asset&&expected===amt,'Aave asset mismatch')
   to=t.pool||m.pool;require(address(to),'Aave pool mismatch')
   data='69328dec'+aw(asset)+w(amt)+aw(a);output='0x'+w(expected)
  }else if(kind==='vault'){
   require(VAULTS[i]===c&&row.tokens?.[0]===asset&&asset!==ZERO,'Vault asset mismatch')
   data='ba087652'+w(amt)+aw(a)+aw(a);output='0x'+w(expected)
  }else if(kind==='veranta-reward'){
   require(i===8453&&c===VERANTA&&asset===AVNT&&expected===amt,'Veranta reward mismatch')
   data='9a99b4f0'+aw(a)+w(amt)
  }else if(kind==='stargate-avax'){
   require(i===43114&&c===STARGATE&&row.tokens?.[0]===asset&&asset!==ZERO,'Stargate pool mismatch')
   to=STARGATE_ROUTER;data='c4de93a5'+w(1n)+w(amt)+aw(a);output='0x'+w(expected)
  }else throw Error('Unsupported route')
  const tx={from:a,to,data:'0x'+data,value:'0x0'}
  require(q.output===output&&Object.entries(tx).every(([k,v])=>q.tx?.[k]===v),'Quote calldata or output mismatch')
  return {tx,amt,expected,asset,output}
 }
 async function identity(p,r){
  const accounts=await p.request({method:'eth_accounts'})
  require(accounts?.[0]?.toLowerCase()===r.wallet,'Select exactly the scanned wallet address')
  require(BigInt(await p.request({method:'eth_chainId'}))===BigInt(r.id),'Switch to the scanned network')
 }
 function words(x){
  require(typeof x==='string'&&/^0x(?:[0-9a-f]{64})+$/i.test(x),'Invalid RPC result')
  return x.slice(2).match(/.{64}/g).map(v=>BigInt('0x'+v))
 }
 async function recheck(p,q,r,row,kind){
  const {tx,amt,expected,asset,output}=await validate(q,r,row,kind),c=row.contract,a=r.wallet
  await identity(p,r)
  const call=(to,data)=>p.request({method:'eth_call',params:[{to,data:'0x'+data},'latest']})
  const read=async(to,data)=>{const vals=words(await call(to,data));require(vals.length===1,'Invalid balance response');return vals[0]}
  const balance=()=>read(c,'70a08231'+aw(a))
  if(kind==='fuel')require(await read(c,'d4fac45d'+aw(a)+aw(asset))===amt,'Fuel deposit changed')
  else if(kind==='veranta-reward'){
   const [stake,supply,stored]=await Promise.all([balance(),read(c,'18160ddd'),read(c,'7e90d7ef'+aw(a))])
   const pending=await read(c,'c4b3f43a'+aw(a)+w(stake)+w(supply))
   require(stored+pending>=amt,'Rewards changed')
  }else if(kind==='vault'){
   const [b,max]=await Promise.all([balance(),read(c,'d905777e'+aw(a))])
   require((b<max?b:max)===amt,'Redeemable shares changed')
   require(await read(c,'38d52e0f')===BigInt(asset)&&await read(c,'4cdad506'+w(amt))===expected,'Vault preview changed')
  }else{
   require(await balance()===amt,'Position balance changed')
   if(kind==='symbiotic')require(await read(SYM,'14887c58'+aw(c))===1n&&await read(c,'38d52e0f')===BigInt(asset),'Symbiotic registry or asset mismatch')
   if(kind==='aave'){
    const account=words(await call(tx.to,'bf92857c'+aw(a)))
    require(account.length===6&&account[1]===0n&&await read(c,'b16a19de')===BigInt(asset),'Aave debt or asset mismatch')
   }
   if(kind==='stargate-avax')require(await read(c,'fc0c546a')===BigInt(asset)&&await read(c,'f6cd35ee'+w(amt))===expected,'Stargate estimate changed')
  }
  require((await p.request({method:'eth_call',params:[tx,'latest']})).toLowerCase()===output,'Latest wallet simulation differs')
  await identity(p,r)
  await validate(q,r,row,kind)
  return tx
 }
 function mount(parent,r,row,kind){
  const box=add(parent,'div','','exit recovery-panel'),heading=add(box,'h3','Recover in this app'),status=add(box,'p','Simulate first. No transaction is sent.')
  status.setAttribute('role','status')
  const body=add(box,'div'),actions=add(box,'div','','line')
  const key='hippie:exit:'+r.id+':'+r.wallet+':'+row.contract+':'+kind+':'+(kind==='fuel'?row.tokens[0]:'')
  let quote=null,provider=null,working=false
  function save(v){localStorage.setItem(key,JSON.stringify(v))}
  function pending(){try{return JSON.parse(localStorage.getItem(key))}catch{return null}}
  function button(label,fn){const b=add(actions,'button',label);b.type='button';b.disabled=working;b.onclick=fn;return b}
  function say(s){status.textContent=s}
  function draw(){
   actions.replaceChildren()
   const item=pending()
   if(item){
    if(hash(item.hash)){link(actions,r.explorer.replace(/address\/$/,'tx/')+item.hash,'View submitted transaction ↗');button('Check transaction',verify)}
    else add(actions,'p','Submission status unknown. Check wallet activity; do not retry blindly.')
    button('Clear tracking',()=>{
     if(confirm('Check wallet activity and confirm there is no matching pending transaction before clearing tracking. Continue?')){
      localStorage.removeItem(key);quote=null;provider=null;body.replaceChildren();say('Run a fresh simulation before retrying.');draw()
     }
    });return
   }
   if(!quote||Date.now()>=quote.expires*1000){button(kind==='veranta-reward'?'Simulate claim':'Simulate withdrawal',simulate);return}
   if(!provider){
    discover()
    if(!wallets.size)button('Find wallet',()=>{discover();draw()})
    for(const [p,name] of wallets)button('Connect '+name,()=>connect(p))
   }else{
    button('Review in wallet',send)
    button('Refresh simulation',simulate)
   }
  }
  async function simulate(){
   if(working||pending())return
   working=true;quote=null;provider=null;body.replaceChildren();draw();say('Checking current on-chain balance and simulating…')
   try{
    const response=await fetch('/exit-quote',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:r.id,wallet:r.wallet,route:kind,contract:row.contract,...(kind==='fuel'?{asset:row.tokens[0]}:{})})})
    const q=await response.json();require(response.ok&&!q.error,q.error||'Simulation unavailable')
    await validate(q,r,row,kind)
    quote=q;add(body,'b',q.label);add(body,'p','Expected payout · '+q.expected)
    add(body,'p','Recipient · '+r.wallet);add(body,'p','Asset · '+q.asset)
    add(body,'p','Target · '+q.tx.to);if(q.fee)add(body,'p','Estimated network fee · '+q.fee+' '+r.currency)
    add(body,'p',q.warning,'notice');add(body,'p','Block '+q.block+' · call passed; actual payout is not proven. Review the wallet’s balance-change simulation.','warn')
    say('Read-only call passed. Connect the scanned wallet to continue.')
   }catch(e){say('Withdrawal not verified. '+(e?.message||'Retry later.'))}
   finally{working=false;draw()}
  }
  async function connect(p){
   if(working||busy||pending())return
   working=busy=true;draw()
   try{
    await p.request({method:'eth_requestAccounts'})
    const accounts=await p.request({method:'eth_accounts'})
    require(accounts?.[0]?.toLowerCase()===r.wallet,'Select the scanned wallet before connecting')
    if(BigInt(await p.request({method:'eth_chainId'}))!==BigInt(r.id))await p.request({method:'wallet_switchEthereumChain',params:[{chainId:'0x'+r.id.toString(16)}]})
    await identity(p,r);await validate(quote,r,row,kind);provider=p
    say('Connected. Review estimated payout, destination and gas in your wallet before confirming.')
   }catch(e){say(e?.message||'Connection failed')}
   finally{working=busy=false;draw()}
  }
  async function verify(){
   const item=pending()
   if(working||!hash(item?.hash))return
   working=true;draw();say('Checking transaction receipt…')
   try{
    const response=await fetch('/exit-receipt',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({id:r.id,wallet:r.wallet,hash:item.hash,tx:item.tx,asset:item.asset,expected_raw:item.expected_raw})})
    const q=await response.json();require(response.ok&&!q.error,q.error||'Receipt check failed')
    if(q.state==='pending')say('Pending. Check again without signing.')
    else if(q.state==='reverted'){say('Transaction reverted. No recovery confirmed.');localStorage.removeItem(key)}
    else if(q.state==='confirmed'){
     say('Confirmed receipt with expected token transfer event(s). Rescan to update balances.');localStorage.removeItem(key);body.replaceChildren()
     link(body,r.explorer.replace(/address\/$/,'tx/')+item.hash,'View confirmed transaction ↗')
    }else if(q.state==='unverified')say('Transaction included; payout not verified. '+q.reason)
    else throw Error('Unknown receipt state')
   }catch(e){say('Receipt unavailable. '+(e?.message||'Check wallet activity.'))}
   finally{working=false;draw()}
  }
  async function send(){
   if(working||busy||pending())return
   const run=async()=>{
    if(working||busy||pending())return
    working=busy=true;draw();let attempted=false
    try{
     require(box.isConnected,'Scan changed')
     say('Rechecking exact call through your wallet RPC…')
     const tx=await recheck(provider,quote,r,row,kind)
     require(box.isConnected,'Scan changed')
     // Fail closed if persistent duplicate-submission protection is unavailable.
     save({unknown:true,tx,asset:quote.asset,expected_raw:quote.expected_raw});attempted=true
     say('Review the wallet simulation. Do not sign if the expected payout or recipient is wrong.')
     const h=await provider.request({method:'eth_sendTransaction',params:[tx]})
     require(hash(h),'Wallet returned no valid transaction hash')
     save({hash:h.toLowerCase(),tx,asset:quote.asset,expected_raw:quote.expected_raw});say('Submitted. A hash is not proof of recovery. Check confirmation and received assets in your wallet.')
    }catch(e){
     if(attempted&&(e?.code===4001||e?.code==='4001')){localStorage.removeItem(key);say('Wallet request rejected. Nothing was accepted.')}
     else if(attempted)say('Submission status unknown. Check wallet activity before retrying.')
     else say('Stopped before requesting a transaction. '+(e?.message||'Check failed'))
    }finally{working=busy=false;quote=null;provider=null;draw()}
   }
   if(navigator.locks?.request)await navigator.locks.request('hippie:exit:'+r.id+':'+r.wallet,{ifAvailable:true},async lock=>{if(lock)await run();else say('Another tab is processing this wallet.')})
   else await run()
  }
  draw()
 }
 return {route,mount,validate,recheck}
})()
