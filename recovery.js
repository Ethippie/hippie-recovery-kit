'use strict';
// Local wallet integration. The server never receives a signature or broadcasts a transaction.
const Recovery = (() => {
 const CHAIN='0xa4b1', PAIR='0x6e8aee8ed658fdcbbb7447743fdd98152b3453a0',
  ROUTER='0xd01319f4b65b79124549de409d36f25e04b3e551',
  ASSETS=['0x82af49447d8a07e3bd95bd0d56f35241523fbab1','0xff970a61a04b1ca14834a43f5de4533ebddb5cc8']
 const addr=v=>typeof v==='string'&&/^0x[0-9a-f]{40}$/i.test(v)
 const hash=v=>typeof v==='string'&&/^0x[0-9a-f]{64}$/i.test(v)
 const uint=v=>{
  if(typeof v!=='string'||!/^\d{1,78}$/.test(v)||BigInt(v)>=2n**256n)throw Error('Invalid amount')
  return BigInt(v)
 }
 const word=v=>v.toString(16).padStart(64,'0')
 const aw=v=>{if(!addr(v))throw Error('Invalid address');return word(BigInt(v))}
 const providers=new Map(), listeners=new Set(), pending=new Map(), connections=new Map(), memoryOnly=new Set()
 let busy=false
 function register(provider,name){
  if(typeof provider?.request!=='function'||providers.has(provider))return
  providers.set(provider,String(name||'Browser wallet').slice(0,60))
  for(const cb of listeners)cb()
 }
 window.addEventListener('eip6963:announceProvider',e=>{
  register(e.detail?.provider,e.detail?.info?.name)
 })
 function discover(){
  window.dispatchEvent(new Event('eip6963:requestProvider'))
  const injected=window.ethereum
  for(const p of Array.isArray(injected?.providers)?injected.providers:[injected]){
   if(p)register(p,p.isRabby?'Rabby':p.isMetaMask?'MetaMask':'Browser wallet')
  }
 }
 const key=a=>'hippie:pending:42161:'+a+':'+PAIR
 function saved(a){
  if(memoryOnly.has(a))return pending.get(a)||null
  try{
   const item=JSON.parse(localStorage.getItem(key(a)))
   if(item&&(hash(item.hash)||item.unknown===true)){pending.set(a,item);return item}
   pending.delete(a)
  }catch{}
  return pending.get(a)||null
 }
 function persist(a,item){
  pending.set(a,item)
  // If storage is unavailable, the current page still tracks the submission.
  try{localStorage.setItem(key(a),JSON.stringify(item));memoryOnly.delete(a)}catch{memoryOnly.add(a)}
 }
 function clear(a){pending.delete(a);try{localStorage.removeItem(key(a));memoryOnly.delete(a)}catch{memoryOnly.add(a)}}
 function validQuote(q,owner){
  if(!addr(owner)||q.owner!==owner||q.pair!==PAIR||q.router!==ROUTER||
     !Number.isSafeInteger(q.expires)||Date.now()>=q.expires*1000)throw Error('Check expired or route mismatch')
  const lp=uint(q.lp_raw), allowance=uint(q.allowance_raw), f=q.fields
  if(!lp||!f)throw Error('No current LP balance')
  let data,to,minimums
  if(q.state==='approve'){
   if(allowance!==0n||f.spender!==ROUTER||uint(f.amount)!==lp)throw Error('Approval mismatch')
   to=PAIR;data='0x095ea7b3'+aw(ROUTER)+word(lp)
  }else if(q.state==='remove'){
   minimums=[uint(f.amountAMin),uint(f.amountBMin)]
   if(allowance<lp||f.tokenA!==ASSETS[0]||f.tokenB!==ASSETS[1]||f.to!==owner||
      uint(f.liquidity)!==lp||!minimums.every(x=>x>0n)||
      uint(f.deadline)<=BigInt(Math.floor(Date.now()/1000)))throw Error('Withdrawal mismatch')
   to=ROUTER;data='0xbaa2abde'+ASSETS.map(aw).join('')+word(lp)+minimums.map(word).join('')+aw(owner)+word(uint(f.deadline))
  }else throw Error('Unsupported step')
  if(q.target!==to||q.tx?.to!==to||q.tx?.from!==owner||q.tx?.data!==data||q.tx?.value!=='0x0')
   throw Error('Transaction does not match the reviewed fields')
  return {tx:{from:owner,to,data,value:'0x0'},minimums}
 }
 async function post(path,payload){
  const res=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)})
  const j=await res.json()
  if(!res.ok||j.error)throw Error(j.error||'Network check failed')
  return j
 }
 async function identity(p,owner){
  const accounts=await p.request({method:'eth_accounts'})
  const chain=await p.request({method:'eth_chainId'})
  if(!addr(accounts?.[0])||accounts[0].toLowerCase()!==owner)throw Error('Select the scanned address in your wallet')
  if(typeof chain!=='string'||BigInt(chain)!==42161n)throw Error('Switch your wallet to Arbitrum One')
 }
 function abiWords(v){
  if(typeof v!=='string'||!/^0x(?:[a-f0-9]{64})+$/i.test(v))throw Error('Wallet simulation returned invalid data')
  return v.slice(2).match(/.{64}/g).map(s=>BigInt('0x'+s))
 }
 async function recheck(p,q,owner,unchanged){
  const {tx,minimums}=validQuote(q,owner)
  await identity(p,owner)
  const balances=await Promise.all([
   p.request({method:'eth_call',params:[{to:PAIR,data:'0x70a08231'+aw(owner)},'latest']}),
   p.request({method:'eth_call',params:[{to:PAIR,data:'0xdd62ed3e'+aw(owner)+aw(ROUTER)},'latest']})
  ])
  const [balance,allowance]=balances.map(x=>{const [v,...rest]=abiWords(x);if(rest.length)throw Error('Invalid balance response');return v})
  if(balance!==uint(q.lp_raw)||allowance!==uint(q.allowance_raw))throw Error('LP balance or allowance changed. Refresh the check.')
  const response=abiWords(await p.request({method:'eth_call',params:[tx,'latest']}))
  if(q.state==='approve'?(response.length!==1||response[0]!==1n):
      (response.length!==2||response.some((v,i)=>v<minimums[i])))throw Error('Latest wallet simulation did not pass')
  await identity(p,owner)
  if(!unchanged())throw Error('Wallet or network changed. Refresh the check.')
  validQuote(q,owner)
  return tx
 }
 function mount(box,owner,quote,refresh,finished){
  if(!addr(owner))return
  const area=add(box,'div','','wallet-recovery'), status=add(area,'p','','wallet-status')
  const recoveryButtons=add(area,'div','','line')
  status.setAttribute('role','status')
  const button=(label,action,parent=recoveryButtons)=>{
   const b=add(parent,'button',label);b.type='button';b.onclick=action;return b
  }
  let provider,version=0,quoteVersion=0,active=false,closed=false,receiptBusy=false
  const say=s=>{status.textContent=s}
  let expiryTimer
  const storageChanged=e=>{if(e.key===key(owner)&&!active&&!receiptBusy)draw()}
  const connected=()=>{
   version++
   if(!active&&!closed&&!saved(owner)){
    say('Wallet connection changed. Check the address and refresh before signing.')
    draw()
   }
  }
  function detach(){
   closed=true
   clearTimeout(expiryTimer)
   listeners.delete(draw)
   window.removeEventListener('storage',storageChanged)
   if(provider?.removeListener)for(const e of ['accountsChanged','chainChanged','disconnect'])provider.removeListener(e,connected)
  }
  function draw(){
   if(closed||!area.isConnected){detach();return}
   recoveryButtons.replaceChildren()
   const item=saved(owner)
   if(item){
    if(hash(item.hash)){
     link(recoveryButtons,'https://arbiscan.io/tx/'+item.hash,'View transaction ↗')
     const check=button('Check transaction',()=>verify(false))
     check.disabled=receiptBusy||active
    }else{
     add(recoveryButtons,'p','Check your wallet activity for a possibly submitted transaction. No automatic retry.')
    }
    const input=add(recoveryButtons,'input')
    input.type='text';input.placeholder='Replacement transaction hash';input.setAttribute('aria-label','Transaction hash')
    const track=button('Track hash',()=>{
     const h=input.value.trim().toLowerCase()
     if(!hash(h)){say('Enter a valid transaction hash.');return}
     persist(owner,{hash:h,expected:item.expected});draw();void verify(false)
    })
    track.disabled=receiptBusy||active
    const reset=button('Clear tracking',()=>{
     if(confirm('Clear only after independently checking your wallet activity and confirming no matching transaction remains pending. Clear tracking?')){
      clear(owner);detach();refresh()
     }
    })
    reset.disabled=receiptBusy||active
    return
   }
   if(active)return
   if(quote&&Date.now()>=quote.expires*1000){
    say('Check expired. Refresh before signing.');button('Refresh check',()=>{detach();refresh()});return
   }
   if(!provider){
    if(!providers.size){
     if(!status.textContent)say('No compatible wallet detected. Open this local page in the browser with Rabby or MetaMask. Scanning and manual instructions still work.')
     button('Find wallets',discover)
    }else{
     if(!status.textContent)say('Connect the wallet that owns this LP position.')
     for(const [p,name] of providers)button('Connect '+name,()=>connect(p))
    }
   }else if(version!==quoteVersion){
    button('Refresh check',()=>{detach();refresh()})
   }else{
    button(quote.state==='approve'?'Approve exact ALP amount':'Remove liquidity',()=>submit())
   }
  }
  async function connect(p){
   if(closed||active||busy)return
   active=true;busy=true;draw()
   try{
    await p.request({method:'eth_requestAccounts'})
    const accounts=await p.request({method:'eth_accounts'})
    if(!addr(accounts?.[0])||accounts[0].toLowerCase()!==owner)throw Error('Select the scanned address in your wallet, then connect again.')
    if(BigInt(await p.request({method:'eth_chainId'}))!==42161n)
     await p.request({method:'wallet_switchEthereumChain',params:[{chainId:CHAIN}]})
    await identity(p,owner)
    validQuote(quote,owner)
    provider=p;connections.set(owner,p);quoteVersion=version
    if(p.on)for(const e of ['accountsChanged','chainChanged','disconnect'])p.on(e,connected)
    say('Connected · Arbitrum One · '+owner)
   }catch(e){say('Unable to connect. '+(e?.message||'Check wallet'))}
   finally{active=false;busy=false;draw()}
  }
  async function submit(){
   if(navigator.locks?.request){
    await navigator.locks.request(key(owner),{ifAvailable:true},async lock=>{
     if(!lock){say('Another tab is processing this position. Check its status first.');return}
     await submitLocked()
    })
   }else await submitLocked()
  }
  async function submitLocked(){
   if(closed||active||busy||saved(owner)||version!==quoteVersion)return
   busy=true;active=true;draw()
   let attempted=false
   try{
    say('Checking the selected account and simulating at the latest block…')
    const v=version
    const tx=await recheck(provider,quote,owner,()=>!closed&&area.isConnected&&version===v)
    say('Review the exact amounts, recipient and fee in your wallet.')
    // Record before requesting the wallet, to prevent blind retries if a response is lost.
    persist(owner,{unknown:true,expected:tx.data})
    attempted=true
    const h=await provider.request({method:'eth_sendTransaction',params:[tx]})
    if(!hash(h))throw Error('Wallet did not return a valid transaction hash')
    persist(owner,{hash:h.toLowerCase(),expected:tx.data})
    say('Submitted. Waiting for confirmation on Arbitrum One…')
   }catch(e){
    if(attempted&&(e?.code===4001||e?.code==='4001')){clear(owner);say('Request rejected. Nothing was accepted by the wallet.')}
    else if(attempted)say('Submission status is unknown. Check your wallet activity before retrying.')
    else say('Stopped before requesting a transaction. '+(e?.message||'Check failed'))
   }finally{active=false;busy=false;draw()}
   if(hash(saved(owner)?.hash))void verify(true)
  }
  async function verify(poll){
   if(receiptBusy||active)return
   receiptBusy=true;draw()
   try{
    for(let i=0;i<(poll?12:1);i++){
     const item=saved(owner)
     if(!hash(item?.hash))return
     const r=await post('/arbswap-receipt',{id:42161,wallet:owner,hash:item.hash})
     if(r.state==='pending'){
      say('Transaction pending. You can check again without signing.')
      if(poll&&i<11&&!closed){await new Promise(resolve=>setTimeout(resolve,3000));continue}
      return
     }
     if(item.expected&&r.data!==item.expected){say('Confirmed transaction differs from the reviewed call. Check wallet activity.');return}
     if(r.state==='reverted'){clear(owner);recoveryButtons.replaceChildren();say('Transaction reverted. No recovery confirmed. Refresh before retrying.');detach();button('Refresh check',refresh);return}
     if(r.state==='unverified'){say('Transaction included, but the expected transfer or approval events could not be verified. Inspect it on Arbiscan.');return}
     if(r.state!=='confirmed')throw Error('Unknown receipt state')
     clear(owner);detach()
     if(r.step==='approve'){
      say('Approval confirmed. Refresh to simulate removal. You will need to confirm the withdrawal separately.')
      recoveryButtons.replaceChildren();button('Simulate withdrawal',refresh)
      if(area.isConnected)refresh()
     }else{
      say('Withdrawal confirmed by on-chain transfer events. Received '+r.received[0]+' WETH + '+r.received[1]+' USDC.e.')
      recoveryButtons.replaceChildren();link(recoveryButtons,'https://arbiscan.io/tx/'+item.hash,'View confirmed withdrawal ↗')
      if(area.isConnected)finished?.(r)
     }
     return
    }
   }catch(e){say('Confirmation unavailable. Check again or view your transaction. '+(e?.message||''))}
   finally{receiptBusy=false;draw()}
  }
  listeners.add(draw)
  window.addEventListener('storage',storageChanged)
  discover()
  draw()
  if(hash(saved(owner)?.hash))void verify(true)
  else if(!saved(owner)&&quote&&connections.has(owner)){
   const previous=connections.get(owner)
   active=true;draw()
   identity(previous,owner).then(()=>{
    if(closed)return
    validQuote(quote,owner)
    provider=previous;quoteVersion=version
    if(provider.on)for(const e of ['accountsChanged','chainChanged','disconnect'])provider.on(e,connected)
    say('Connected · Arbitrum One · '+owner)
   }).catch(()=>{connections.delete(owner);say('Reconnect the correct wallet to continue.')})
   .finally(()=>{active=false;draw()})
  }
  if(quote)expiryTimer=setTimeout(draw,Math.max(0,quote.expires*1000-Date.now()))
  return detach
 }
 function resume(box,owner,refresh,finished){
  if(saved(owner))return mount(box,owner,null,refresh,finished)
 }
 return {mount,resume,validQuote,recheck,hasPending:a=>!!saved(a)}
})()
