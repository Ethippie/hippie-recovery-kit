'use strict'
const $=s=>document.querySelector(s), form=$('form'), bar=$('progress'), statusText=$('#status')
const networks=[[1, "Ethereum"], [42161, "Arbitrum"], [43114, "Avalanche C-Chain"], [5000, "Mantle"], [534352, "Scroll"], [8453, "Base"], [2741, "Abstract"], [10, "Optimism"], [56, "BNB Chain"], [137, "Polygon"], [59144, "Linea"], [324, "zkSync Era"], [100, "Gnosis"], [130, "Unichain"], [143, "Monad"], [146, "Sonic"], [999, "HyperEVM"], [1088, "Metis"], [1868, "Soneium"], [4326, "MegaETH"], [9745, "Plasma"], [42220, "Celo"], [57073, "Ink"], [60808, "BOB"], [80094, "Berachain"]]
const add=(el,tag,text='',cls='')=>{
 const n=document.createElement(tag); n.textContent=text;n.className=cls;el.append(n);return n
}
for(const [id,name] of networks){
 const label=add($('#nets'),'label'), box=add(label,'input')
 box.type='checkbox';box.value=id;box.checked=true;label.append(' '+name)
}
const boxes=[...document.querySelectorAll('#nets input')]
function update(){ $('#all').textContent=boxes.every(b=>b.checked)?'Clear all':'Select all' }
$('#nets').onchange=update
$('#all').onclick=()=>{const v=!boxes.every(b=>b.checked);boxes.forEach(b=>b.checked=v);update()}
function parse(id,max){
 const values=[...new Set($(id).value.toLowerCase().split(/[\s,;]+/).filter(Boolean))]
 if(values.length>max||values.some(v=>!/^0x[0-9a-f]{40}$/.test(v)||/^0x0+$/.test(v)))throw Error('Check '+id.slice(1)+' · up to '+max+' public addresses, 0x and 40 hex digits each.')
 return values
}
function link(el,url,name,cls=''){const l=add(el,'a',name,cls);l.href=url;l.target='_blank';l.rel='noreferrer noopener'}
const mode=$('#mode')
function describe(){
 $('#modehint').textContent=mode.value==='deep'?
 'Includes direct checks, wallet history, liquidity pools, staking candidates, rewards and NFTs. May take several minutes. Coverage is not exhaustive.':
 'Direct protocol checks. For other tokens and older deposits, use Deep scan.'
}
mode.onchange=describe
describe()
function debug(el,data,label='Technical details'){
 const d=add(el,'details')
 add(d,'summary',label)
 add(d,'pre',typeof data==='string'?data:JSON.stringify(data,null,2))
}
// Links are explicitly curated, never taken from unknown token metadata or index responses.
const protocolLinks={
 'StakeLand':['https://www.stakeland.com/','Open StakeLand'],
 'Aave V3':['https://app.aave.com/','Open Aave'],
 'Uniswap V2':['https://app.uniswap.org/positions','Open Uniswap'],
 'Uniswap V3':['https://app.uniswap.org/positions','Open Uniswap'],
 'Pendle V2':['https://app.pendle.finance/trade/pools','Open Pendle'],
 'Symbiotic':['https://app.symbiotic.fi/','Open Symbiotic'],
 'Veranta':['https://www.veranta.xyz/staking','Open Veranta'],
 'Stargate':['https://stargate.finance/','Open Stargate'],
 'Euler':['https://app.euler.finance/','Open Euler'],
 'ether.fi':['https://app.ether.fi/','Open ether.fi'],
 'Lido':['https://stake.lido.fi/','Open Lido'],
 'Sky · sUSDS':['https://app.sky.money/','Open Sky'],
 'Myriad':['https://myriad.markets/','Open Myriad'],
 'Fuel':['https://docs.fuel.network/','Fuel documentation']
}
function position(el,r,row){
 const d=add(el,'details','','position-card'), name=row.protocol||row.kind, route=ExitFlow.route(r,row)
 const s=add(d,'summary','','position-summary')
 const info=add(s,'div','','position-info')
 add(info,'strong',name)
 add(info,'span',row.title,'asset-label')
 const value=add(s,'div','','position-value')
 add(value,'strong',row.usd?(row.usd==='<0.01'?'< $0.01':'$'+row.usd):row.amount)
 if(row.usd)add(value,'span',row.amount,'asset-label')
 const chip=add(s,'span',row.exitCheck||route?'Recovery route':row.wallet_receipt?'Wallet receipt':row.candidate?'Unverified':row.kind==='Token'?'Wallet token':row.liability?'Debt':'Manual exit','position-chip')
 if(row.exitCheck||route)chip.classList.add('route-available')
 if(row.protocol==='StakeLand'||row.exitCheck)d.open=true
 add(d,'p',row.status.replaceAll('_',' '),'position-status')
 if(row.exitCheck){
  arbswapCard(d,r,row)
 }else if(row.kind!=='Token'){
  add(d,'b','How to exit')
  if(!route)add(d,'p',row.guide)
  else add(d,'p','Review the recovery amount and simulate the current withdrawal before connecting your wallet.')
  if(row.reward_amount)add(d,'p','Rewards: '+row.reward_amount+(row.reward_status?' · '+row.reward_status:''))
  else if(row.pending_raw)add(d,'p','Pending reward in raw units: '+row.pending_raw)
  if(row.market)link(d,r.explorer+row.market,'Market ↗')
  if(!row.candidate&&Object.hasOwn(protocolLinks,name)){
   const [url,label]=protocolLinks[name];link(d,url,label+' ↗','action')
  }
  if(name==='Arbswap')add(d,'p','Use verified contract instructions rather than the old Arbswap website.','notice')
  if(route)ExitFlow.mount(d,r,row,route)
  else if(!row.liability&&!row.wallet_receipt)add(d,'p',row.draft?'Simulation details available; in-app signing not enabled for this route.':'No verified in-app withdrawal route yet. Use the protocol interface or verified contract instructions.','notice')
 }else add(d,'p','Token names can be forged. Verify the contract.')
 const contract=add(d,'details','','contract-details')
 add(contract,'summary','Contract address')
 link(contract,r.explorer+row.contract,row.contract+' ↗')
 if(row.protocol==='StakeLand')add(d,'p',row.usd?'Estimate using the MEME quote from DefiLlama. Rewards excluded.':'Fresh USD price unavailable.')
 if(row.reason)add(d,'p',row.reason,'warn')
 if(row.draft)add(d,'p','Simulation only. Nothing was sent. Check the recipient and balance changes independently.','warn')
 debug(d,row)
}
function render(r){
 const el=add($('section'),'article'), head=add(el,'div','','line')
 add(head,'h2',networks.find(n=>n[0]===r.id)[1])
 if(r.source){
  add(el,'p','Possible AGW · ownership unverified. Found via '+(r.source==='transfer'?'transfer':'delegation')+' · '+r.parent,'notice')
 }else if(r.manual)add(el,'p','Manually added Abstract address')
 if(r.id===42161&&Recovery.hasPending(r.wallet)&&!r.rows?.some(x=>x.exitCheck)){
  const tracking=add(el,'div','','exit')
  add(tracking,'h3','Arbswap transaction tracking')
  Recovery.resume(tracking,r.wallet,()=>add(tracking,'p','Run a new scan to refresh the position.'))
 }
 if(r.error){
  add(el,'small',r.wallet)
  add(el,'p','Network unavailable. Retry later or use another RPC.','notice')
  add(el,'p',r.error,'warn');return
 }
 const positions=r.rows.filter(x=>x.kind!=='Token'&&!x.liability&&!x.candidate&&x.status!=='Unverified farm interface'), tokens=r.rows.filter(x=>x.kind==='Token')
 const other=r.rows.filter(x=>x.liability||x.candidate||x.status==='Unverified farm interface')
 add(head,'span','Positions'+' · '+positions.length,'tag')
 link(el,r.explorer+r.wallet,r.wallet+' ↗')
 const balance=add(el,'div','In wallet · excludes deposits','balance')
 add(balance,'strong',(r.eth??'—')+' '+r.currency)
 if(r.stake==='empty')add(el,'p','StakeLand · zero sMEME at this block')
 if(r.stake==='unavailable')add(el,'p','StakeLand · could not verify balance','notice')
 if(r.nfts?.length){
  const n=add(el,'details')
  add(n,'summary','NFTs held'+' · '+r.nfts.length)
  for(const x of r.nfts){
   const item=add(n,'p',x.kind+' #'+x.token_id+' × '+x.amount+' · ')
   link(item,r.explorer+x.contract,x.contract+' ↗')
  }
 }
 if(r.notes.length)add(el,'p','Partial scan. Some positions may be missing.','notice')
 add(el,'h3','DeFi positions')
 if(!positions.length)add(el,'p','No confirmed positions in supported checks. Other deposits may exist.')
 for(const row of positions)position(el,r,row)
 for(const x of other){
  add(el,'h3',x.liability?'Debt':'Possible position · verify manually')
  position(el,r,x)
 }
 if(r.indexed?.length){
  const feed=add(el,'details');feed.open=true
  add(feed,'summary','DeBank · '+r.indexed.length)
  add(feed,'p','External index results are not independently verified and may overlap with positions above.')
  for(const x of r.indexed){
   add(feed,'b',x.name+' · '+x.type+(Number.isFinite(x.net_usd)?' ≈ $'+x.net_usd.toFixed(4):''))
   add(feed,'p',x.assets.map(t=>t.type+' '+t.amount+' '+t.symbol).join(' · '))
  }
 }
 if(tokens.length){
  const d=add(el,'details');d.open=true;add(d,'summary','Wallet tokens'+' · '+tokens.length)
  for(const row of tokens)position(d,r,row)
 }
 if(r.history?.length){const d=add(el,'details');add(d,'summary','Past contract interactions (not confirmed deposits)'+' · '+r.history.length);for(const x of r.history){const p=add(d,'p',x.label+' · ');link(p,r.explorer+x.contract,x.contract)}}
 if(r.myriad)add(el,'p','Myriad · '+r.myriad.candidate_markets+' markets checked · '+r.myriad.confirmed_payout+' USDC.e traced in simulation')
 add(el,'small','Token checks'+' '+r.checked+'/'+r.contracts+' · Block '+r.block+(r.backup?' · Backup RPC':''))
 if(r.index_enabled===false)add(el,'small','Optional DeBank index not enabled on this network. Direct checks still run.')
 if(r.coverage)debug(el,r.coverage,'Protocol checks attempted')
 if(r.notes.length)debug(el,r.notes.join('\n'),'What was missed')
}
update()
let report,controller
$('#stop').onclick=()=>controller.abort()
$('#save').onclick=()=>{
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}))
 a.download='hippie-'+Date.now()+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
form.onsubmit=async e=>{
 e.preventDefault()
 let tasks
 try{
  const ws=parse('#wallets',100),extra=parse('#extra',15).join(' '),stakes=parse('#stakes',5).join(' '),myriad=$('#myriad').checked
  tasks=ws.flatMap(wallet=>boxes.filter(b=>b.checked).map(b=>({wallet,id:+b.value,extra,stakes,myriad})))
  const agws=parse('#agw',100);for(const wallet of agws)if(!tasks.some(t=>t.wallet===wallet&&t.id===2741))tasks.push({wallet,id:2741,extra,stakes,myriad,manual:true})
  if(!tasks.length)throw Error('Choose a network and enter at least one wallet.')
 }catch(err){statusText.textContent=err.message;return}
 controller=new AbortController()
 const signal=controller.signal
 report={mode:mode.value,started:new Date().toISOString(),requested:tasks.length,results:[],state:'Running'}
 const lock=v=>{for(const n of form.elements)n.disabled=v&&n.id!=='stop';$('#stop').hidden=!v}
 lock(true);$('aside').replaceChildren();$('section').replaceChildren();bar.max=tasks.length;bar.value=0;bar.hidden=false;$('#save').hidden=true
 function progress(){
  const failures=report.results.filter(r=>r.error).length
  const matches=report.results.reduce((n,r)=>n+(r.rows||[]).filter(x=>x.kind!=='Token'&&!x.liability&&!x.candidate&&x.status!=='Unverified farm interface').length,0)
  statusText.textContent='Positions: '+matches+' · '+report.state+' · '+report.results.length+' / '+tasks.length+' · Failed '+failures
 }

 progress()
 const seen=new Set(tasks.filter(t=>t.id===2741).map(t=>t.wallet))
 report.related=[]
 async function discover(t){
  try{
   const response=await fetch('/related',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:2741,wallet:t.wallet}),signal})
   const data=await response.json()
   if(signal.aborted)return
   if(!response.ok||!Array.isArray(data.accounts))throw Error()
   report.related.push({parent:t.wallet,...data})
   for(const candidate of data.accounts){
    if(seen.has(candidate.wallet))continue
    seen.add(candidate.wallet)
    if(data.accounts.indexOf(candidate)<3){
     tasks.push({...t,wallet:candidate.wallet,parent:t.wallet,source:candidate.source})
     bar.max=report.requested=tasks.length
    }else{
     add($('aside'),'p','Additional AGW candidate, scan manually: '+candidate.wallet,'notice')
    }
   }
   if(data.notes.length){
    add($('aside'),'p',t.wallet.slice(0,8)+'… · Abstract wallet lookup incomplete. '+data.notes.join(' ')+' Add the portal address if needed.','notice')
   }else if(!data.self&&!data.accounts.length){
    add($('aside'),'small',t.wallet.slice(0,8)+'… · No linked Abstract wallet found. If you use Abstract Portal, add its address manually.')
   }
   progress()
  }catch{
   if(signal.aborted)return
   report.related.push({parent:t.wallet,error:'AGW search unavailable'})
   add($('aside'),'p','AGW lookup failed. Enter the portal address manually.','notice')
  }
 }
 let next=0
 async function worker(){
  while(!signal.aborted&&next<tasks.length){
   const t=tasks[next++];let r
   const lookup=t.id===2741&&!t.source&&!t.manual?discover(t):null
   try{
    const response=await fetch('/scan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...t,mode:mode.value}),signal})
    r={...await response.json(),wallet:t.wallet,id:t.id}
   }catch{if(signal.aborted)return;r={wallet:t.wallet,id:t.id,error:'Local server unavailable'}}
   if(signal.aborted)return
   Object.assign(r,{parent:t.parent,source:t.source,manual:t.manual})
   report.results.push(r);bar.value++;$('#save').hidden=false;progress();render(r);await lookup
  }
 }
 try{await Promise.all([worker(),worker()]);report.state=signal.aborted?'Stopped':'Finished'}
 catch{report.state='Display error';controller.abort()}
 finally{progress();lock(false);bar.hidden=true}
}

function arbswapCard(parent,r,row){
 const box=add(parent,'div','','exit')
 add(box,'h3','Remove liquidity · Arbitrum One')
 add(box,'p','Your ALP represents a share of two assets. Removing liquidity returns both to the same wallet. You need ETH on Arbitrum One for gas.')
 add(box,'p','Avoid the old Arbswap website. Never send LP tokens directly to the pool or router.','notice')
 const assets=add(box,'div')
 function amounts(parts){
  assets.replaceChildren()
  for(const [i,symbol] of ['WETH','USDC.e'].entries()){
   const line=add(assets,'div','','line')
   add(line,'span',symbol)
   add(line,'strong',parts[i])
  }
 }
 add(box,'small','Estimated amounts · before gas')
 box.insertBefore(box.lastChild,assets)
 amounts(row.parts)
 add(box,'p','1. Check pool and allowance → 2. Approve only if needed → 3. Simulate removal')
 const run=add(box,'button','Recover funds')
 run.type='button'
 const result=add(box,'div')
 const walletArea=add(box,'div')
 result.setAttribute('aria-live','polite')
 let timer,cleanup
 function expire(){
  result.replaceChildren()
  add(result,'p','This check has expired. Refresh for current values.','notice')
 }
 function finished(){
  clearTimeout(timer)
  result.replaceChildren()
  run.hidden=true
  add(result,'p','Withdrawal confirmed. Scan again to update the position and wallet balances.')
 }
 function mountWallet(data){
  if(cleanup)cleanup()
  walletArea.replaceChildren()
  cleanup=Recovery.mount(walletArea,r.wallet,data,()=>run.click(),finished)
 }
 cleanup=Recovery.resume(walletArea,r.wallet,()=>run.click(),finished)
 run.onclick=async()=>{
  if(cleanup)cleanup()
  walletArea.replaceChildren()
  cleanup=Recovery.resume(walletArea,r.wallet,()=>run.click(),finished)
  if(cleanup)return
  clearTimeout(timer)
  result.replaceChildren()
  run.disabled=true
  run.textContent='Checking Arbitrum One…'
  try{
   const response=await fetch('/arbswap-exit',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({id:r.id,wallet:r.wallet})})
   const data=await response.json()
   if(!response.ok||data.error)throw Error(data.error||'Check failed')
   if(data.owner!==r.wallet||data.pair!==row.contract)throw Error('Wallet or pair mismatch')
   amounts(data.estimated)
   add(result,'p','✓ Factory, router and pair match · Block '+data.block)
   add(result,'p','Balance: '+data.lp+' ALP · Allowance: '+data.allowance+' ALP')
   if(data.state==='partial'){
    add(result,'p','Existing allowance is too small. Review the current router permission in your wallet before changing it. No withdrawal simulated.','notice')
    return
   }
   const approval=data.state==='approve'
   if(!approval&&data.state!=='remove')throw Error('Unknown step')
   add(result,'h3',approval?'Step 2 · Approve ALP':'Step 3 · Remove liquidity')
   add(result,'p',approval?
    'Approval simulation passed. Withdrawal is still untested. Only approve the exact ALP amount below. Never approve WETH or USDC.e for this step.':
    'Removal simulation returned '+data.receive[0]+' WETH + '+data.receive[1]+' USDC.e. Check both incoming transfers in your wallet preview. A router response alone cannot confirm payment.')
   add(result,'p',data.fee?'Estimated gas for this step: '+data.fee+' ETH':'Gas estimate unavailable. Check the fee in your wallet.')
   if(approval){
    add(result,'p','Exact ALP allowance: '+data.lp+' ALP. Spender: '+data.fields.spender)
   }else{
    const fmt=(raw,dec)=>{const s=String(raw).padStart(dec+1,'0');return s.slice(0,-dec)+'.'+s.slice(-dec)}
    add(result,'p','Minimum received: '+fmt(data.fields.amountAMin,18)+' WETH + '+fmt(data.fields.amountBMin,6)+' USDC.e')
    add(result,'p','Recipient: '+data.fields.to)
   }
   mountWallet(data)
   const manual=add(result,'details')
   add(manual,'summary','Manual recovery via Arbiscan')
   add(manual,'p','Only use this fallback if no recovery transaction is pending. Open the '+(approval?'LP token':'router')+' on Arbiscan. Use the same wallet and select '+(approval?'approve':'removeLiquidity')+' under Write Contract. Enter these raw values exactly. Send 0 ETH.')
   add(manual,'small','Contract for this step')
   add(manual,'p',data.target)
   if(!approval)add(manual,'p','Minimums allow 0.5% below the reserve estimate, rounded down. Deadline: '+new Date(data.deadline*1000).toLocaleString('en-US')+'.')
   for(const [name,value] of Object.entries(data.fields)){
    const field=add(manual,'div','','field'),text=add(field,'div')
    add(text,'small',name)
    add(text,'code',value)
    const copy=add(field,'button','Copy')
    copy.type='button'
    copy.onclick=async()=>{
     if(Date.now()>=data.expires*1000)return expire()
     try{await navigator.clipboard.writeText(value);copy.textContent='Copied'}
     catch{copy.textContent='Select value'}
    }
   }
   add(manual,'p',approval?'Verify the spender and amount in Rabby. After approval confirms, run the check again to simulate removal.':'Verify the recipient is your address and both minimums are positive. Stop if your wallet shows unexpected permissions or transfers.','notice')
   link(manual,'https://arbiscan.io/address/'+data.target+'#writeContract',approval?'View ALP on Arbiscan ↗':'View router on Arbiscan ↗','action')
   const ttl=data.expires*1000-Date.now()
   if(ttl<=0)return expire()
   timer=setTimeout(expire,Math.min(ttl,180000))
  }catch(err){
   result.replaceChildren()
   add(result,'p','Check incomplete. Do not sign. '+err.message,'notice')
  }finally{run.disabled=false;run.textContent='Refresh & simulate next step'}
 }
}
