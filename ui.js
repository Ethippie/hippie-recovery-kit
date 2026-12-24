'use strict'
const $=s=>document.querySelector(s), form=$('form'), bar=$('progress'), statusText=$('#status')
const networks=[[2741,'Abstract'],[1,'Ethereum'],[324,'zkSync Era'],[8453,'Base'],[42161,'Arbitrum'],[10,'Optimism'],[59144,'Linea'],[137,'Polygon'],[56,'BNB Chain']]
const add=(el,tag,text='',cls='')=>{
 const n=document.createElement(tag); n.textContent=text;n.className=cls;el.append(n);return n
}
for(const [id,name] of networks){
 const label=add($('#nets'),'label'), box=add(label,'input')
 box.type='checkbox';box.value=id;box.checked=id===2741;label.append(' '+name)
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
function link(el,url,name){const l=add(el,'a',name);l.href=url;l.target='_blank';l.rel='noreferrer noopener'}
function render(r){
 const el=add($('section'),'article'), head=add(el,'div','','line')
 add(head,'h2',networks.find(n=>n[0]===r.id)[1])
 if(r.error){add(el,'small',r.wallet);add(el,'p',r.error,'warn');return}
 add(head,'span',(r.eth??'—')+' '+r.currency,'tag')
 link(el,r.explorer+r.wallet,r.wallet+' ↗')
 add(el,'p','Block '+r.block+' · '+r.contracts+' token contracts · '+r.rows.length+' results')
 if(r.myriad)add(el,'p','Myriad · '+r.myriad.candidate_markets+' markets checked · '+r.myriad.confirmed_payout+' USDC.e traced in simulation')
 for(const row of r.rows){
  const d=add(el,'details'), s=add(d,'summary',(row.protocol||row.kind)+'  /  '+row.title)
  add(s,'span',row.amount+'  ·  '+row.status.replaceAll('_',' '))
  link(d,r.explorer+row.contract,row.contract+' ↗')
  add(d,'p',row.guide)
  if(row.reason)add(d,'p',row.reason,'warn')
  if(row.kind==='Uniswap V3'||row.protocol==='Uniswap V2')link(d,'https://app.uniswap.org/positions','Uniswap Positions ↗')
  if(row.draft)add(d,'p','Unsigned simulation data. Check chain, target, amount, recipient and balance changes independently. Re-simulate before use.','warn')
  add(d,'pre',JSON.stringify(row,null,2))
 }
 if(!r.rows.length)add(el,'p','No supported positions detected in the checked contracts.')
 if(r.notes.length){const d=add(el,'details');add(d,'summary','Partial coverage · '+r.notes.length+' notices','warn');add(d,'pre',r.notes.join('\n'))}
}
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
  if(!tasks.length)throw Error('Choose a network and enter at least one wallet.')
 }catch(err){statusText.textContent=err.message;return}
 controller=new AbortController()
 const signal=controller.signal
 report={started:new Date().toISOString(),requested:tasks.length,results:[],state:'Running'}
 const lock=v=>{for(const n of form.elements)n.disabled=v&&n.id!=='stop';$('#stop').hidden=!v}
 lock(true);$('section').replaceChildren();bar.max=tasks.length;bar.value=0;bar.hidden=false;$('#save').hidden=true
 function progress(){statusText.textContent=report.state+' · '+report.results.length+' / '+tasks.length+' checks · '+report.results.filter(r=>r.error).length+' failed'}
 progress()
 let next=0
 async function worker(){
  while(!signal.aborted&&next<tasks.length){
   const t=tasks[next++];let r
   try{
    const response=await fetch('/scan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(t),signal})
    r={...await response.json(),wallet:t.wallet,id:t.id}
   }catch{if(signal.aborted)return;r={wallet:t.wallet,id:t.id,error:'Local server unavailable'}}
   report.results.push(r);bar.value++;$('#save').hidden=false;progress();render(r)
  }
 }
 try{await Promise.all([worker(),worker()]);report.state=signal.aborted?'Stopped':'Finished'}
 catch{report.state='Display error';controller.abort()}
 finally{progress();lock(false);bar.hidden=true}
}
