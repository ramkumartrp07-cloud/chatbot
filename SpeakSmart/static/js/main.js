window.SpeakSmart={
 level:localStorage.getItem('speakSmartLevel')||'Beginner',
 async api(url,data={}){const r=await fetch(url,{method:data&&Object.keys(data).length?'POST':'GET',headers:{'Content-Type':'application/json'},body:data&&Object.keys(data).length?JSON.stringify(data):undefined});const d=await r.json().catch(()=>({error:'Invalid server response'}));if(!r.ok)throw new Error(d.error||'Request failed');return d;},
 escape(v){const d=document.createElement('div');d.textContent=v==null?'':String(v);return d.innerHTML;},
 toast(message,type='success'){const a=document.getElementById('toastArea'),e=document.createElement('div');e.className=`toast show text-bg-${type==='danger'?'danger':'primary'}`;e.innerHTML=`<div class="toast-body">${this.escape(message)}</div>`;a.appendChild(e);setTimeout(()=>e.remove(),3500);}
};
document.getElementById('currentLevel').textContent=SpeakSmart.level;
SpeakSmart.api('/api/progress').then(d=>{if(d.english_level){SpeakSmart.level=d.english_level;localStorage.setItem('speakSmartLevel',d.english_level);document.getElementById('currentLevel').textContent=d.english_level;}}).catch(()=>{});
document.querySelectorAll('.nav-links a').forEach(a=>{if(location.pathname===a.pathname)a.classList.add('active');});
document.getElementById('menuToggle').onclick=()=>document.getElementById('sidebar').classList.toggle('open');
