"""Exercise actual workspace helpers using Node VM with controlled DOM/fetch doubles."""
import subprocess
from pathlib import Path

def test_workspace_request_and_form():
 root=Path(__file__).resolve().parents[1]
 result=subprocess.run(['node','-e',r'''
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict');
const source=fs.readFileSync('workspace-v09.js','utf8');
const request=source.slice(source.indexOf('async function request('),source.indexOf('function el(tag'));
const form=source.slice(source.indexOf('function form(fields,submit)'),source.indexOf('const masterState='));
let fetchImpl, messages=[], opens=[];
function el(tag,text){return {tag,textContent:text,children:[],disabled:false,isConnected:true,append(...x){this.children.push(...x)},setAttribute(k,v){this[k]=v},removeAttribute(k){delete this[k]},reset(){this.resetCount=(this.resetCount||0)+1}}}
const ctx=vm.createContext({fetch:(...a)=>fetchImpl(...a),csrf:'token',el,FormData:class{*[Symbol.iterator](){yield ['score','5']}},msg:x=>messages.push(x),open:async x=>opens.push(x),current:'grades',me:{id:1}});
vm.runInContext(request+form,ctx);
(async()=>{
fetchImpl=async(url,options)=>{assert.equal(url,'/students');assert.equal(options.headers['X-CSRF-Token'],'token');return {ok:true,json:async()=>[1]}};assert.equal((await ctx.request('students'))[0],1);
fetchImpl=async()=>({ok:false,status:422,json:async()=>({detail:[{loc:['body','score'],msg:'invalid'}]})});await assert.rejects(ctx.request('students'),/score: invalid/);
for(const status of [401,403,404,409,429]){fetchImpl=async()=>({ok:false,status,json:async()=>({})});await assert.rejects(ctx.request('students'),e=>e.status===status)}
fetchImpl=async()=>{throw Error('network')};await assert.rejects(ctx.request('students'),/Koneksi/);
fetchImpl=async()=>({ok:true,json:async()=>{throw Error('invalid')}});await assert.rejects(ctx.request('students'),/bukan JSON/);
let resolve, count=0;const f=ctx.form([['score','Score','number']],data=>{assert.equal(data.score,5);count++;return new Promise(r=>resolve=r)});const b=f.children.at(-1),event={preventDefault(){}};const pending=f.onsubmit(event);assert.equal(b.disabled,true);await f.onsubmit(event);assert.equal(count,1);resolve();await pending;assert.equal(b.disabled,false);assert.equal(f.resetCount,1);assert.deepEqual(opens,['grades']);
const stale=f.onsubmit(event);ctx.current='students';resolve();await stale;assert.equal(opens.length,1);assert.equal(f.resetCount,1);assert.equal(b.disabled,false);
ctx.current='grades';const fail=ctx.form([],async()=>{throw Error('rejected')});await fail.onsubmit(event);assert.equal(fail.children.at(-1).disabled,false);assert.equal(messages.at(-1),'rejected');assert.equal(fail.resetCount,undefined);
console.log('PASS request errors, CSRF, duplicate submit, stale navigation, failed submit');
})().catch(e=>{console.error(e);process.exitCode=1});
'''],cwd=root,capture_output=True,text=True)
 assert result.returncode==0,result.stdout+result.stderr
