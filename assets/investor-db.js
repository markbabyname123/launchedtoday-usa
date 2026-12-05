(function(){
var gate=document.getElementById('inv-gate'),msg=document.getElementById('inv-gate-msg'),app=document.getElementById('inv-app'),plans=document.getElementById('plans'),bm=document.getElementById('inv-buy-msg');
if(!gate||!app)return;
var here=encodeURIComponent('/investor-database/');
function setMsg(html){msg.innerHTML=html}
function buy(plan,btn){bm.textContent='';btn.disabled=true;
fetch('/api/billing/checkout',{method:'POST',credentials:'same-origin',headers:{'content-type':'application/json'},body:JSON.stringify({plan:plan,interval:'month'})})
.then(function(r){return r.json().then(function(d){return [r,d]})}).then(function(x){var r=x[0],d=x[1];btn.disabled=false;
if(r.status===401){location.href='/register/?next='+here;return}
if(d.url){location.href=d.url}else bm.textContent=d.error||'Checkout is not available right now.'}).catch(function(){btn.disabled=false;bm.textContent='Checkout is not available right now.'})}
document.querySelectorAll('[data-buy]').forEach(function(b){b.onclick=function(){buy(b.dataset.buy,b)}});
var q=new URLSearchParams(location.search);
fetch('/api/investors/access',{credentials:'same-origin',cache:'no-store'}).then(function(r){return r.json()}).then(function(a){
window.__invAccess=a;
if(!a.signed_in){setMsg('<strong>Sign in to use the Investor Database.</strong> <a href="/login/?next='+here+'">Sign in</a> or <a href="/register/?next='+here+'">create a free account</a>, then choose a plan below. The free directory is at <a href="/investors/">/investors/</a>.');return}
if(a.level<1){setMsg('Signed in as '+a.email.replace(/[<>&]/g,'')+'. <strong>Choose a plan below to unlock the database.</strong>'+(q.get('checkout')==='success'?' Payment received; access can take a few seconds. <a href="">Refresh</a>.':''));return}
var name=a.plans[a.plan]?a.plans[a.plan].name:'';
setMsg('Signed in as '+a.email.replace(/[<>&]/g,'')+' · Plan: <strong>'+name+'</strong>. <a href="#" id="inv-portal">Manage billing</a>.'+(a.level<2?' Emails show as &ldquo;on file&rdquo;. <a href="#plans">Upgrade to Contacts</a> for emails and CSV export.':' Emails and CSV export are unlocked.'));
var pl=document.getElementById('inv-portal');if(pl)pl.onclick=function(e){e.preventDefault();fetch('/api/billing/portal',{method:'POST',credentials:'same-origin',headers:{'content-type':'application/json'},body:JSON.stringify({scope:'investors'})}).then(function(r){return r.json()}).then(function(d){if(d.url)location.href=d.url;else alert(d.error||'Billing portal is not available right now.')}).catch(function(){alert('Billing portal is not available right now.')})};
app.hidden=false;var ex=document.getElementById('inv-export');if(ex&&a.level>=2)ex.hidden=false;
if(a.level>=2&&plans)plans.hidden=true;
if(window.__invLoad)window.__invLoad();
}).catch(function(){setMsg('Could not check your access. Please reload.')});
})();
