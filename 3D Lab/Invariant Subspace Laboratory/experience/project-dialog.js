(() => {
const id=k=>document.getElementById(k),m=JSON.parse(id('meta').textContent),d=id('project'),action=id('download'),msg=id('message'),prompt=id('prompt'),progress=id('progress');
let file,controller,cache,key,route,opening=false;
const versioned=/\/([^/]+)\/experience\/[0-9a-f]{40}\/(?:(?:index|ipad)\.html)?$/.exec(location.pathname);
function instructions(url){prompt.value='Import "'+m.title+'" in AIPOCH Open-Science. '+(url?'Download '+m.filename+' from '+url+', then import it':'Import the attached '+m.filename)+' and open the research session. If Open-Science is missing, Read https://aipoch.com/open-science/Open-Science-Install.md and follow the instructions to install and Import in the current agent.'}
async function matches(blob){if(blob?.size!==m.bytes)return false;const hash=await crypto.subtle.digest('SHA-256',await blob.arrayBuffer());return Array.from(new Uint8Array(hash),x=>x.toString(16).padStart(2,'0')).join('')===m.hash}
async function open(){
 if(opening)return;opening=true;if(!d.open)d.showModal();id('retry').hidden=true;msg.textContent='Checking local cache…';id('workspace').inert=true;prompt.hidden=false;id('disclose').setAttribute('aria-expanded','true');instructions(null);action.disabled=true;
 try{if(m.offline){route=null}
 else{route=new URL('../'+encodeURIComponent(m.filename),location.href).href;
 if(versioned){const base=new URL('../../../manifest.json',location.href),res=await fetch(base,{signal:AbortSignal.timeout(12000)});if(!res.ok)throw Error('Catalog unavailable');const record=(await res.json()).find(x=>x.name===versioned[1]);if(record?.case?.file_name!==m.filename||!record.case.sha256||!record.case.bytes)throw Error('Catalog package mismatch');m.hash=record.case.sha256;m.bytes=record.case.bytes;id('filename').textContent=m.filename+' · '+(m.bytes/1e6).toFixed(1)+' MB';route=new URL(record.name+'/'+encodeURIComponent(m.filename),base).href;if(location.origin==='https://statics.aipoch.com')instructions(route)}
 key=new URL(route);key.searchParams.set('lab-package-sha256',m.hash);try{cache=await caches.open('open-science-lab-packages-v1');const hit=await cache.match(key);if(hit&&!file){const bytes=await hit.blob();if(await matches(bytes))file=bytes;else await cache.delete(key)}}catch{}}
 action.textContent=file?'Save to device':'Download .science';action.disabled=false;msg.textContent=file?'Package ready to save.':'';
 }catch(e){msg.textContent=e.message;id('retry').hidden=false}finally{opening=false}
}
document.querySelector('[data-lab-import]').onclick=()=>{if(parent!==window&&document.referrer){parent.postMessage({type:'open-science:project'},new URL(document.referrer).origin);return}open()};
id('retry').onclick=open;
window.addEventListener('message',event=>{
 if(parent===window||event.source!==parent||!document.referrer||event.origin!==new URL(document.referrer).origin||event.data?.type!=='open-science:project-visibility')return;
 const shown=event.data.visible??event.data.open;if(typeof shown!=='boolean')return;
 id('workspace').inert=shown;if(!shown)document.querySelector('[data-lab-import]').focus();
});
id('dismiss').onclick=()=>d.close();d.onclose=()=>{controller?.abort();id('workspace').inert=false;document.querySelector('[data-lab-import]').focus()};
id('filename').textContent=m.filename;id('disclose').onclick=e=>{prompt.hidden=!prompt.hidden;e.currentTarget.setAttribute('aria-expanded',String(!prompt.hidden))};
id('copy').onclick=async e=>{try{await navigator.clipboard.writeText(prompt.value);id('copy').textContent='✓ Copied';setTimeout(()=>id('copy').textContent='▢ Copy',1600)}catch{prompt.hidden=false;id('disclose').setAttribute('aria-expanded','true');prompt.select();msg.textContent='Copy the selected instructions.'}};
id('cancel').onclick=()=>controller?.abort();
action.onclick=async()=>{if(file){const a=document.createElement('a');a.href=URL.createObjectURL(file);a.download=m.filename;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000);return}
 action.disabled=true;try{if(m.offline){msg.textContent='Verifying embedded project…';file=await labPayload.blob('project')}
 else{controller=new AbortController();progress.hidden=id('cancel').hidden=false;progress.value=0;const res=await fetch(route,{signal:controller.signal});if(!res.ok)throw Error('Package unavailable');const reader=res.body.getReader(),parts=[];let size=0;while(true){let {done,value}=await reader.read();if(done)break;parts.push(value);size+=value.length;progress.value=100*size/m.bytes;msg.textContent=Math.min(100,Math.floor(progress.value))+'% downloaded'}const blob=new Blob(parts);if(!await matches(blob))throw Error('Package integrity check failed');file=blob;try{await cache?.put(key,new Response(blob))}catch{}}
 msg.textContent='Package ready to save.';action.textContent='Save to device'
 }catch(e){msg.textContent=e.name==='AbortError'?'Download canceled.':e.message}finally{controller=null;action.disabled=false;progress.hidden=id('cancel').hidden=true}}
})();
