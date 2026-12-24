'use strict'
const $=s=>document.querySelector(s), form=$('form'), bar=$('progress'), statusText=$('#status')
const networks=[[1, "Ethereum"], [42161, "Arbitrum"], [43114, "Avalanche C-Chain"], [5000, "Mantle"], [534352, "Scroll"], [8453, "Base"], [2741, "Abstract"], [10, "Optimism"], [56, "BNB Chain"], [137, "Polygon"], [59144, "Linea"], [324, "zkSync Era"], [100, "Gnosis"], [130, "Unichain"], [143, "Monad"], [146, "Sonic"], [999, "HyperEVM"], [1088, "Metis"], [1868, "Soneium"], [4326, "MegaETH"], [9745, "Plasma"], [42220, "Celo"], [57073, "Ink"], [60808, "BOB"], [80094, "Berachain"]]
const add=(el,tag,text='',cls='')=>{
 const n=document.createElement(tag); n.textContent=text;n.className=cls;el.append(n);return n
}
for(const [id,name] of networks){
 const label=add($('#nets'),'label'), box=add(label,'input')
 box.type='checkbox';box.value=id;box.checked=[1,42161,43114,5000,534352,8453,2741,130].includes(id);label.append(' '+name)
}
const boxes=[...document.querySelectorAll('#nets input')]
function update(){ $('#all').textContent=boxes.every(b=>b.checked)?tr('Clear all','Снять выбор'):tr('Select all','Выбрать все') }
$('#nets').onchange=update
$('#all').onclick=()=>{const v=!boxes.every(b=>b.checked);boxes.forEach(b=>b.checked=v);update()}
function parse(id,max){
 const values=[...new Set($(id).value.toLowerCase().split(/[\s,;]+/).filter(Boolean))]
 if(values.length>max||values.some(v=>!/^0x[0-9a-f]{40}$/.test(v)||/^0x0+$/.test(v)))throw Error(ru?'Проверь адреса. Нужен 0x и 40 шестнадцатеричных символов. Максимум '+max:'Check '+id.slice(1)+' · up to '+max+' public addresses, 0x and 40 hex digits each.')
 return values
}
function link(el,url,name,cls=''){const l=add(el,'a',name,cls);l.href=url;l.target='_blank';l.rel='noreferrer noopener'}
const ru=location.hash==='#ru'||(!location.hash&&navigator.language.startsWith('ru'))
const tr=(en,rus)=>ru?rus:en
document.documentElement.lang=ru?'ru':'en'
$('#lang').textContent=ru?'English':'Русский'
$('#lang').onclick=()=>{if(report&&!confirm(tr('Changing language clears the results. Continue?','При смене языка результаты исчезнут. Продолжить?')))return
 location.hash=ru?'en':'ru';location.reload()}
const mode=$('#mode')
function describe(){
 $('#modehint').textContent=mode.value==='deep'?
 tr('Includes Quick checks, history, NFT ownership, Euler vaults and farm candidates. May take several minutes.','Включает быструю проверку, историю, NFT, хранилища Euler и поиск ферм. Может занять несколько минут.'):
 tr('Direct protocol checks. For other tokens and older deposits, use Deep scan.','Прямая проверка протоколов. Для остальных токенов и старых депозитов выбери глубокий поиск.')
}
mode.onchange=describe
describe()
if(ru){
 $('#modeTitle').textContent='Режим поиска'
 mode.options[0].textContent='Быстрый'
 mode.options[1].textContent='Глубокий'
 $('main>p').textContent='Найди депозиты в DeFi и проверь способы вывода. Подключать кошелёк и подписывать транзакции не нужно.'
 $('form b').textContent='Публичные адреса кошельков'
 $('#wallets').placeholder='0x…  ·  По одному адресу в строке, до 100'
 $('#agwlabel').textContent='Внутренний кошелёк Abstract (необязательно)'
 $('#agwhint').textContent='Ищем AGW по переводам и привязкам. Если знаешь адрес из портала, можешь добавить его вручную.'
 $('#chains').textContent='Сети'
 $('form summary').textContent='Добавить известные контракты'
 $('details p').textContent='Если знаешь адрес контракта, укажи его здесь и выбери только нужную сеть.'
 document.querySelectorAll('details label').forEach((el,i)=>{
  const t=[...el.childNodes].find(x=>x.nodeType===3)
  t.textContent=['Токены, хранилища или пары V2 · до 15','Стейкинг StakingRewards · до 5',' Проверить рынки Myriad в Abstract'][i]
 })
 $('form>p').textContent='Вводи только публичные адреса. Никогда не вводи сид-фразу или приватный ключ. RPC, обозреватели и API протоколов видят запросы.'
 $('#run').textContent='Проверить кошельки →'
 $('#stop').textContent='Остановить'
 $('form .tag').textContent='Только чтение'
 $('#save').textContent='Скачать JSON ↓'
 $('footer').textContent='Сканер охватывает часть протоколов. Даже успешная симуляция не гарантирует выплату. Проверь сеть, контракт, получателя и изменения баланса перед подписью.'
}
function debug(el,data,label=tr('Technical details','Технические данные')){
 const d=add(el,'details')
 add(d,'summary',label)
 add(d,'pre',typeof data==='string'?data:JSON.stringify(data,null,2))
}
function position(el,r,row){
 const d=add(el,'details'), name=row.protocol||row.kind
 const s=add(d,'summary',name+' · '+row.title)
 if(row.protocol==='StakeLand')d.open=true
 add(s,'span',row.amount+(row.usd?(row.usd==='<0.01'?' < $0.01':' ≈ $'+row.usd):'')+'  ·  '+(ru?({
 'Balance verified':'Баланс подтверждён','Unverified farm interface':'Возможный фарминг', 'Deposit balance verified':'Депозит подтверждён', 'Debt outstanding':'Есть долг', 'Withdraw simulation passed':'Симуляция вывода прошла',
 'Withdrawal unconfirmed':'Вывод не подтверждён','Ownership verified':'Владение NFT подтверждено',
 'Redeem simulation passed':'Симуляция погашения прошла','Router simulation passed':'Симуляция вывода прошла',
 'Allowance insufficient':'Недостаточный лимит LP','Preview only':'Предварительная оценка',
 'No redeemable shares':'Погашение пока недоступно','Balance only':'На кошельке',
 'Estimated share':'Оценка доли','Route unconfirmed':'Способ вывода не подтверждён',
 'payout_confirmed_in_simulation':'Выплата видна в симуляции'
 }[row.status]||row.status):row.status.replaceAll('_',' ')))
 if(row.kind!=='Token'){
  add(d,'b',tr('How to exit','Как вывести'))
  const guides={
   Portfolio:row.partial?'Баланс подтверждён в минимальных единицах. Повтори проверку для детализации.':row.reward?'Токены уже на кошельке. Проверь условия разблокировки rEUL в Euler.':row.liability?'Это задолженность. Проверь обеспечение и условия погашения.':row.pool_id!==undefined?'Проверь номер пула, блокировку и условия получения наград. Вывод не симулировался.':name==='Stargate'?'Проверь доступную ликвидность в исходной сети. Оценка конвертации LP не гарантирует вывод.':name==='Pendle V2'?'Сверь адрес рынка и дату погашения в Pendle. Вывод не симулировался.':'Проверь залог, долг и доступную ликвидность в Euler. Вывод не симулировался.',
   Lending:row.status==='Debt outstanding'?'Есть долг. Снятие залога может привести к ликвидации. Проверь Health Factor в Aave. Полный вывод не моделировался.':'В Aave выбери эту сеть, затем Your supplies → Withdraw. Проверь доступную сумму и получателя.',
   'Uniswap V3':'Открой позицию по номеру NFT в Uniswap. Проверь ликвидность и комиссии. Вывод не моделировался.',
   'V2 LP':row.protocol?'Сверь пару и роутер. Проверь лимит LP, минимальные суммы обоих токенов, срок и получателя перед removeLiquidity.':'Роутер не подтверждён. Сначала сверь фабрику и адрес пары с документацией протокола.',
   'ERC-4626':row.status==='No redeemable shares'?'Сейчас погашение недоступно. Проверь срок блокировки и лимиты.':'Проверь эмитента хранилища, базовый токен и лимит maxRedeem. Метод redeem погашает доли. Сверь владельца и получателя.',
   StakeLand:'Открой официальный StakeLand и выбери Unstake. Сумма подтверждается балансом sMEME; вывод не симулировался.',
   Staking:'Первая сумма в стейкинге, вторая — награды. Проверь период блокировки и правила вывода.',
   Myriad:'Открой этот рынок в Myriad и проверь доступность Claim в сети Abstract. Выплата в USDC.e.'
  }
  add(d,'p',ru?guides[row.kind]||row.guide:row.guide)
  if(name==='Arbswap')add(d,'p',tr('Pair and pool details are shown below. No withdrawal simulated.','Данные пары и пула указаны ниже. Вывод не симулировался.'))
  if(row.pending_raw)add(d,'p',tr('Pending reward in raw units: ','Награда в минимальных единицах: ')+row.pending_raw)
  if(row.market)link(d,r.explorer+row.market,tr('Market ↗','Контракт рынка ↗'))
  if(name==='StakeLand')link(d,'https://www.stakeland.com/',tr('Open StakeLand ↗','Открыть StakeLand ↗'),'action')
  if(name==='Aave V3')link(d,'https://app.aave.com/',tr('Open Aave ↗','Открыть Aave ↗'),'action')
  if(['Uniswap V2','Uniswap V3'].includes(name))link(d,'https://app.uniswap.org/positions',tr('Open Uniswap ↗','Открыть Uniswap ↗'),'action')
 }else add(d,'p',tr('Token names can be forged. Verify the contract.','Название токена можно подделать. Проверь контракт.'))
 add(d,'p',tr('Contract','Контракт'))
 link(d,r.explorer+row.contract,row.contract+' ↗')
 if(row.protocol==='StakeLand')add(d,'p',row.usd?tr('Estimate using the MEME quote from DefiLlama. Rewards excluded.','Оценка по цене MEME от DefiLlama без учёта наград.'):tr('Fresh USD price unavailable.','Свежая цена в долларах недоступна.'))
 if(row.reason)add(d,'p',row.reason,'warn')
 if(row.draft)add(d,'p',tr('Simulation only. Nothing was sent. Check the recipient and balance changes independently.','Это симуляция. Ничего не отправлено. Отдельно проверь получателя и изменения баланса.'),'warn')
 debug(d,row)
}
function render(r){
 const el=add($('section'),'article'), head=add(el,'div','','line')
 add(head,'h2',networks.find(n=>n[0]===r.id)[1])
 if(r.source){
  add(el,'p',tr('Possible AGW · ownership unverified. Found via ','Возможный AGW · владение не подтверждено. Основание — ')+(r.source==='transfer'?tr('transfer','перевод'):tr('delegation','делегирование'))+' · '+r.parent,'notice')
 }else if(r.manual)add(el,'p',tr('Manually added Abstract address','Адрес Abstract добавлен вручную'))
 if(r.error){
  add(el,'small',r.wallet)
  add(el,'p',tr('Network unavailable. Retry later or use another RPC.','Сеть недоступна. Повтори позже или укажи другой RPC.'),'notice')
  add(el,'p',r.error,'warn');return
 }
 const positions=r.rows.filter(x=>x.kind!=='Token'&&!x.liability&&x.status!=='Unverified farm interface'), tokens=r.rows.filter(x=>x.kind==='Token')
 const other=r.rows.filter(x=>x.liability||x.status==='Unverified farm interface')
 add(head,'span',tr('Positions','Позиции')+' · '+positions.length,'tag')
 link(el,r.explorer+r.wallet,r.wallet+' ↗')
 const balance=add(el,'div',tr('In wallet · excludes deposits','На кошельке · без депозитов'),'balance')
 add(balance,'strong',(r.eth??'—')+' '+r.currency)
 if(r.stake==='empty')add(el,'p',tr('StakeLand · zero sMEME at this block','StakeLand · баланс sMEME в этом блоке равен нулю'))
 if(r.stake==='unavailable')add(el,'p',tr('StakeLand · could not verify balance','StakeLand · проверить баланс не удалось'),'notice')
 if(r.nfts?.length){
  const n=add(el,'details')
  add(n,'summary',tr('NFTs held','NFT на адресе')+' · '+r.nfts.length)
  for(const x of r.nfts){
   const item=add(n,'p',x.kind+' #'+x.token_id+' × '+x.amount+' · ')
   link(item,r.explorer+x.contract,x.contract+' ↗')
  }
 }
 if(r.notes.length)add(el,'p',tr('Partial scan. Some positions may be missing.','Проверка неполная. Часть позиций могла не отобразиться.'),'notice')
 add(el,'h3',tr('DeFi positions','Позиции в протоколах'))
 if(!positions.length)add(el,'p',tr('No confirmed positions in supported checks. Other deposits may exist.','Поддерживаемые проверки не подтвердили позиции. Другие депозиты могут существовать.'))
 for(const row of positions)position(el,r,row)
 for(const x of other){
  add(el,'h3',x.liability?tr('Debt','Долг'):tr('Possible farm · verify manually','Возможная ферма · требуется проверка'))
  position(el,r,x)
 }
 if(r.indexed?.length){
  const feed=add(el,'details')
  add(feed,'summary','DeBank · '+r.indexed.length)
  add(feed,'p',tr('External estimates may overlap with the balances above.','Внешние оценки могут дублировать позиции выше.'))
  for(const x of r.indexed){
   add(feed,'b',x.name+' · '+x.type+(Number.isFinite(x.net_usd)?' ≈ $'+x.net_usd.toFixed(4):''))
   add(feed,'p',x.assets.map(t=>t.type+' '+t.amount+' '+t.symbol).join(' · '))
  }
 }
 if(tokens.length){
  const d=add(el,'details');d.open=true;add(d,'summary',tr('Wallet tokens','Токены на кошельке')+' · '+tokens.length)
  for(const row of tokens)position(d,r,row)
 }
 if(r.history?.length){const d=add(el,'details');add(d,'summary',tr('Past contract interactions (not confirmed deposits)','История контрактов (не подтверждённые депозиты)')+' · '+r.history.length);for(const x of r.history){const p=add(d,'p',x.label+' · ');link(p,r.explorer+x.contract,x.contract)}}
 if(r.myriad)add(el,'p','Myriad · '+r.myriad.candidate_markets+tr(' markets checked · ',' рынков · ')+r.myriad.confirmed_payout+tr(' USDC.e traced in simulation',' USDC.e в симуляции'))
 add(el,'small',tr('Token checks','Проверки токенов')+' '+r.checked+'/'+r.contracts+tr(' · Block ',' · Блок ')+r.block+(r.backup?tr(' · Backup RPC',' · Резервный RPC'):''))
 if(r.coverage)debug(el,r.coverage,tr('Protocol checks attempted','Какие протоколы проверялись'))
 if(r.notes.length)debug(el,r.notes.join('\n'),tr('What was missed','Что не удалось проверить'))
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
  if(!tasks.length)throw Error(tr('Choose a network and enter at least one wallet.','Выбери сеть и введи хотя бы один адрес.'))
 }catch(err){statusText.textContent=err.message;return}
 controller=new AbortController()
 const signal=controller.signal
 report={mode:mode.value,started:new Date().toISOString(),requested:tasks.length,results:[],state:'Running'}
 const lock=v=>{$('#lang').disabled=v;for(const n of form.elements)n.disabled=v&&n.id!=='stop';$('#stop').hidden=!v}
 lock(true);$('aside').replaceChildren();$('section').replaceChildren();bar.max=tasks.length;bar.value=0;bar.hidden=false;$('#save').hidden=true
 function progress(){
  const titles={Running:'Проверяем',Stopped:'Остановлено',Finished:'Готово','Display error':'Ошибка отображения'}
  const failures=report.results.filter(r=>r.error).length
  const matches=report.results.reduce((n,r)=>n+(r.rows||[]).filter(x=>x.kind!=='Token'&&!x.liability&&x.status!=='Unverified farm interface').length,0)
  statusText.textContent=tr('Positions: ','Позиций: ')+matches+' · '+(ru?titles[report.state]:report.state)+' · '+report.results.length+' / '+tasks.length+tr(' · Failed ',' · Ошибок ')+failures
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
     add($('aside'),'p',tr('Additional AGW candidate, scan manually: ','Ещё один возможный AGW для ручной проверки: ')+candidate.wallet,'notice')
    }
   }
   if(data.notes.length||(!data.self&&!data.accounts.length)){
    add($('aside'),'p',t.wallet.slice(0,8)+'… · '+tr('AGW search limited. Add the portal address if missing.','Поиск AGW ограничен. Если кошелька нет в списке, добавь адрес из портала.'),'notice')
   }
   progress()
  }catch{
   if(signal.aborted)return
   report.related.push({parent:t.wallet,error:'AGW search unavailable'})
   add($('aside'),'p',tr('AGW lookup failed. Enter the portal address manually.','Автопоиск AGW недоступен. Укажи адрес из портала вручную.'),'notice')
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
   }catch{if(signal.aborted)return;r={wallet:t.wallet,id:t.id,error:tr('Local server unavailable','Локальный сервер недоступен')}}
   if(signal.aborted)return
   Object.assign(r,{parent:t.parent,source:t.source,manual:t.manual})
   report.results.push(r);bar.value++;$('#save').hidden=false;progress();render(r);await lookup
  }
 }
 try{await Promise.all([worker(),worker()]);report.state=signal.aborted?'Stopped':'Finished'}
 catch{report.state='Display error';controller.abort()}
 finally{progress();lock(false);bar.hidden=true}
}
