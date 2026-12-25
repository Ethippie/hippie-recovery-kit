'use strict'
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict')
const ctx={window:{addEventListener(){}},console,Date,Map,BigInt,fetch:async()=>({ok:true,json:async()=>JSON.parse(fs.readFileSync('aave.json','utf8'))})}
vm.createContext(ctx)
vm.runInContext(fs.readFileSync('exits.js','utf8')+'\nglobalThis.flow = ExitFlow',ctx)
const f=ctx.flow,owner='0x'+'1'.repeat(40),c='0xc059a531b4234d05e9ef4ac51028f7e6156e2cce',meme='0xb131f4a55907b10d1f0a50d8ab8fa09ec342cd74',w=n=>BigInt(n).toString(16).padStart(64,'0')
const r={wallet:owner,id:1},row={contract:c,protocol:'StakeLand',kind:'StakeLand'}
const tx={from:owner,to:c,data:'0xe1c8455d'+w(100)+w(64)+w(0),value:'0x0'}
const q={route:'stakeland',chainId:1,owner,contract:c,asset:meme,expires:Math.floor(Date.now()/1000)+120,amount_raw:'100',expected_raw:'100',tx,output:'0x'}
function wallet({account=owner,chain='0x1',balance=100,output='0x'}={}){
 return {request:async({method,params})=>{
  if(method==='eth_accounts')return [account]
  if(method==='eth_chainId')return chain
  if(method==='eth_call')return params[0].data.startsWith('0x70a08231')?'0x'+w(balance):output
  throw Error('Unexpected wallet operation: '+method)
 }}
}
;(async()=>{
 assert.equal(f.route(r,row),'stakeland')
 assert.equal(f.route(r,{...row,candidate:true}),null)
 const approved=await f.recheck(wallet(),q,r,row,'stakeland')
 assert.equal(JSON.stringify(approved),JSON.stringify(tx))
 await assert.rejects(f.recheck(wallet({balance:101}),q,r,row,'stakeland'),/balance changed/)
 await assert.rejects(f.recheck(wallet({chain:'0xa4b1'}),q,r,row,'stakeland'),/scanned network/)
 await assert.rejects(f.recheck(wallet({account:'0x'+'2'.repeat(40)}),q,r,row,'stakeland'),/scanned wallet/)
 await assert.rejects(f.recheck(wallet({output:'0x'+w(1)}),q,r,row,'stakeland'),/simulation differs/)
 await assert.rejects(f.validate({...q,tx:{...tx,data:'0x095ea7b3'+w(2)+w(3)}},r,row,'stakeland'),/calldata/)
 await assert.rejects(f.validate({...q,tx:{...tx,to:'0x'+'2'.repeat(40)}},r,row,'stakeland'),/calldata/)
 await assert.rejects(f.validate({...q,expires:1},r,row,'stakeland'),/expired/)
 console.log('Wallet route validation: 9 checks passed')
})().catch(e=>{console.error(e);process.exit(1)})
