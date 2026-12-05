"""Targeted public CMS output encoding checks, using actual JS renderer in Node.
DOM stub captures generated markup; this is not browser execution.
"""
import subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_public_page_output_encoding():
    script=r'''
const vm=require('node:vm'), fs=require('node:fs'), assert=require('node:assert/strict');
const host={innerHTML:''};
const context={URL,location:{origin:'https://school.example',pathname:'/unit-page.html'},document:{title:'',querySelector:()=>host,querySelectorAll:()=>[],createElement:()=>({setAttribute(){}}),head:{append(){}},documentElement:{style:{setProperty(){}}}}};
vm.createContext(context);
const source=fs.readFileSync('page-view.js','utf8').split('(async()=>')[0];
vm.runInContext(source,context);
const payload='<img src=x onerror="alert(1)">';
context.data={title:payload,description:payload,blocks:[{type:'hero',heading:payload,body:payload,image_url:'javascript:alert(1)',button_url:'javascript:alert(1)',button_label:payload},{type:'features',heading:payload,items:[payload]},{type:'cta',heading:'safe',button_url:'https://school.example/?q=" onmouseover="alert(1)',button_label:payload}]};
vm.runInContext('render(data)',context);
assert(!host.innerHTML.includes('<img src=x'));
assert(!host.innerHTML.includes('href="javascript:'));
assert(!host.innerHTML.includes('src="javascript:'));
assert(host.innerHTML.includes('&lt;img'));
assert(host.innerHTML.includes('&quot;'));
assert(host.innerHTML.includes('href="https://school.example/'));
for (const url of ['javascript:alert(1)','data:text/html,test','java\nscript:alert(1)']) {context.url=url;assert.equal(vm.runInContext('allowed(url)',context),false);}
'''
    subprocess.run(['node','-e',script],cwd=ROOT,check=True,capture_output=True,text=True)
