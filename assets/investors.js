(function(){
var root=document.getElementById('inv-app');if(!root)return;
var PAGE=25,DATA=[],view=[],shown=PAGE,state={q:'',ent:'',ty:'',rg:'',st:'',pr:'',cs:'',geo:'',sec:{},stg:{},flags:{},sort:'pri'};
var $=function(id){return document.getElementById(id)};
var FLAGS=[['bf','Bootstrapper-friendly'],['sf','Solo-founder-friendly'],['form','Has contact form'],['link','Has contact or pitch link'],['em','Has email'],['x','Has X'],['ph','Has phone']];
var CS=[['','Any check size'],['lt500','Under $500K'],['500-2m','$500K to $2M'],['2-5m','$2M to $5M'],['gt5','Over $5M'],['none','Not stated']];
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function A(href,txt,cls){var a=el('a',cls||'',txt);a.href=href;a.target='_blank';a.rel='noopener noreferrer nofollow';return a}
function csb(r){var m=r.csmax||r.csmin;if(!m)return 'none';if(m<=500000)return 'lt500';if(m<=2000000)return '500-2m';if(m<=5000000)return '2-5m';return 'gt5'}
function hasForm(r){return r.cf.some(function(l){return l.f})}
function prep(r){r._q=[r.n,r.ci,r.st,r.rg,r.ty.join(' '),r.sec.join(' '),r.stg.join(' '),r.geo.join(' '),r.cs].join(' ').toLowerCase();r._cs=csb(r);r._form=hasForm(r)}
function pass(r){var s=state;
if(s.q){var t=s.q.toLowerCase().split(/\s+/);for(var i=0;i<t.length;i++)if(t[i]&&r._q.indexOf(t[i])<0)return false}
if(s.ent&&r.e!==s.ent)return false;if(s.ty&&r.ty.indexOf(s.ty)<0)return false;
if(s.rg&&r.rg!==s.rg)return false;if(s.st&&r.st!==s.st)return false;if(s.pr&&r.pr!==s.pr)return false;
if(s.cs&&r._cs!==s.cs)return false;if(s.geo&&r.geo.indexOf(s.geo)<0)return false;
var k,any=false;for(k in s.sec)if(s.sec[k]){any=true;break}
if(any){var ok=false;for(k in s.sec)if(s.sec[k]&&r.sec.indexOf(k)>=0){ok=true;break}if(!ok)return false}
any=false;for(k in s.stg)if(s.stg[k]){any=true;break}
if(any){var ok2=false;for(k in s.stg)if(s.stg[k]&&r.stg.indexOf(k)>=0){ok2=true;break}if(!ok2)return false}
var f=s.flags;
if(f.bf&&!r.bf)return false;if(f.sf&&!r.sf)return false;if(f.form&&!r._form)return false;if(f.link&&!r.cf.length)return false;
if(f.em&&!r.em.length)return false;if(f.x&&!r.x)return false;if(f.ph&&!r.ph)return false;return true}
function sorter(){if(state.sort==='az')return function(a,b){return a.n.localeCompare(b.n)};
if(state.sort==='st')return function(a,b){return (a.st||'~').localeCompare(b.st||'~')||a.n.localeCompare(b.n)};
return function(a,b){return b.pri-a.pri||a.n.localeCompare(b.n)}}
function tag(t,c){return el('span','tag '+(c||''),t)}
function copyText(txt,btn){var done=function(){var o=btn.textContent;btn.textContent='Copied';setTimeout(function(){btn.textContent=o},1400)};
if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(txt).then(done,function(){fb()})}else fb();
function fb(){var t=document.createElement('textarea');t.value=txt;document.body.appendChild(t);t.select();try{document.execCommand('copy');done()}catch(e){}document.body.removeChild(t)}}
function card(r){var c=el('li','inv-card');c.dataset.id=r.id;
var h=el('div','inv-h');h.appendChild(el('h3','',r.n));h.appendChild(tag(r.ty[0]||'Investor','t-type'));c.appendChild(h);
var loc=[r.ci,r.st].filter(Boolean).join(', ');
var meta=el('p','inv-meta small',(loc||'Location unknown')+(r.rg&&r.rg!=='Unknown'?' · '+r.rg:'')+(r.e==='Person'?' · Individual':''));c.appendChild(meta);
var tg=el('div','inv-tags');r.sec.slice(0,6).forEach(function(s){tg.appendChild(tag(s,'t-sec'))});
if(r.sec.length>6)tg.appendChild(tag('+'+(r.sec.length-6)));
if(!r.sec.length)tg.appendChild(tag('Sector: Unknown','t-unk'));
if(r.stg.length)r.stg.forEach(function(s){tg.appendChild(tag(s,'t-stg'))});else tg.appendChild(tag('Stage: Unknown','t-unk'));
if(r.bf)tg.appendChild(tag('Bootstrapper-friendly','t-good'));if(r.sf)tg.appendChild(tag('Solo-founder-friendly','t-good'));
c.appendChild(tg);
var f=el('p','inv-facts small');var bits=[];
bits.push('Pre-revenue: '+r.pr);bits.push('Check size: '+(r.cs||'Unknown'));if(r.geo.length)bits.push('Geographic focus: '+r.geo.join(', '));
f.textContent=bits.join(' · ');c.appendChild(f);
var ev=[];['pr','cs','bf'].forEach(function(k){if(r.ev&&r.ev[k])ev.push([k,r.ev[k]])});
if(ev.length){var d=el('details','inv-ev');d.appendChild(el('summary','','What the firm says'));
ev.forEach(function(p){var q=el('p','small');q.appendChild(el('span','',({pr:'Stage / revenue: ',cs:'Check size: ',bf:'Founder fit: '})[p[0]]+'\u201c'+p[1][1]+'\u201d '));q.appendChild(A(p[1][0],'source'));d.appendChild(q)});c.appendChild(d)}
var b=el('div','inv-btns');
if(r.w)b.appendChild(A(r.w,'Website','btn-s'));
var seen={};r.cf.forEach(function(l){if(seen[l.u])return;seen[l.u]=1;var lab=l.f?(/pitch|submit|deck|apply/i.test(l.l+l.u)?'Pitch form':'Contact form'):(/apply|pitch|submit/i.test(l.l+l.u)?'Pitch page':'Contact page');
var a=A(l.u,lab,'btn-s'+(l.f?' btn-form':''));a.title=l.l||lab;b.appendChild(a)});
if(r.x)b.appendChild(A('https://x.com/'+r.x,'X @'+r.x,'btn-s'));
r.em.forEach(function(m){var a=el('a','btn-s','Email');a.href='mailto:'+m;a.title=m;b.appendChild(a);var cb=el('button','btn-s','Copy email');cb.type='button';cb.setAttribute('aria-label','Copy email '+m);cb.onclick=function(){copyText(m,cb)};b.appendChild(cb)});
if(r.ph){var pa=el('a','btn-s','Call '+r.ph);pa.href='tel:'+r.ph.replace(/[^0-9+]/g,'');b.appendChild(pa);var pb=el('button','btn-s','Copy phone');pb.type='button';pb.onclick=function(){copyText(r.ph,pb)};b.appendChild(pb)}
c.appendChild(b);
var s=el('p','inv-src small');var parts=[];
if(r.em.length&&r.emsrc){s.appendChild(document.createTextNode('Email found on '));s.appendChild(A(r.emsrc,'the firm\u2019s own page'));s.appendChild(document.createTextNode('. '))}
if(r.ph&&r.e==='Firm'&&r.id.charAt(0)!=='c'&&r.id.charAt(0)!=='p')s.appendChild(document.createTextNode('Phone is the main-office number the firm reports to the SEC. '));
s.appendChild(document.createTextNode('Checked '+r.ver+'. Sources: '));
r.src.slice(0,3).forEach(function(p,i){if(i)s.appendChild(document.createTextNode(', '));s.appendChild(A(p[1],p[0]))});
c.appendChild(s);return c}
function render(){view=DATA.filter(pass).sort(sorter());
$('inv-count').textContent=view.length+' of '+DATA.length+' investors match';
var list=$('inv-list');list.textContent='';var n=Math.min(shown,view.length);
var fr=document.createDocumentFragment();for(var i=0;i<n;i++)fr.appendChild(card(view[i]));list.appendChild(fr);
$('inv-more').hidden=n>=view.length;$('inv-more').textContent='Show more ('+(view.length-n)+' left)';
$('inv-empty').hidden=view.length>0;
document.querySelectorAll('[data-seg]').forEach(function(b){b.setAttribute('aria-pressed',segActive(b.dataset.seg)?'true':'false')});}
function change(){shown=PAGE;render()}
function opts(sel,vals,label){sel.appendChild(new Option(label,''));vals.forEach(function(v){sel.appendChild(new Option(v[0]+(v[1]!=null?' ('+v[1]+')':''),v[0]))})}
function counts(fn){var m={};DATA.forEach(function(r){var v=fn(r);(Array.isArray(v)?v:[v]).forEach(function(x){if(x&&x!=='Unknown')m[x]=(m[x]||0)+1})});return Object.keys(m).sort(function(a,b){return m[b]-m[a]||a.localeCompare(b)}).map(function(k){return [k,m[k]]})}
function chips(box,vals,key){vals.forEach(function(v){var b=el('button','chip',v[0]+' ('+v[1]+')');b.type='button';b.setAttribute('aria-pressed','false');
b.onclick=function(){var obj=state[key];obj[v[0]]=!obj[v[0]];b.setAttribute('aria-pressed',obj[v[0]]?'true':'false');change()};b.dataset.v=v[0];box.appendChild(b)})}
var SEG={proptech:function(){state.sec['Real estate / Proptech']=true},legal:function(){state.sec['Legal tech']=true},solo:function(){state.flags.sf=true},boot:function(){state.flags.bf=true},preseed:function(){state.stg['Pre-seed']=true},angels:function(){state.ent='Person'}};
function segActive(k){if(k==='proptech')return state.sec['Real estate / Proptech'];if(k==='legal')return state.sec['Legal tech'];if(k==='solo')return state.flags.sf;if(k==='boot')return state.flags.bf;if(k==='preseed')return state.stg['Pre-seed'];if(k==='angels')return state.ent==='Person';return false}
function syncUI(){$('f-q').value=state.q;['ent','ty','rg','st','pr','cs','geo','sort'].forEach(function(k){$('f-'+k).value=state[k]});
document.querySelectorAll('#f-sec .chip').forEach(function(b){b.setAttribute('aria-pressed',state.sec[b.dataset.v]?'true':'false')});
document.querySelectorAll('#f-stg .chip').forEach(function(b){b.setAttribute('aria-pressed',state.stg[b.dataset.v]?'true':'false')});
FLAGS.forEach(function(f){$('f-'+f[0]).checked=!!state.flags[f[0]]})}
function init(){DATA.forEach(prep);
opts($('f-ty'),counts(function(r){return r.ty}),'All types');opts($('f-rg'),counts(function(r){return r.rg}),'All regions');
opts($('f-st'),counts(function(r){return r.st}).sort(function(a,b){return a[0].localeCompare(b[0])}),'All states');
opts($('f-geo'),counts(function(r){return r.geo}),'Any stated geographic focus');
CS.forEach(function(c){$('f-cs').appendChild(new Option(c[1],c[0]))});
chips($('f-sec'),counts(function(r){return r.sec}),'sec');chips($('f-stg'),counts(function(r){return r.stg}),'stg');
var fl=$('f-flags');FLAGS.forEach(function(f){var l=el('label','chk');var i=document.createElement('input');i.type='checkbox';i.id='f-'+f[0];i.onchange=function(){state.flags[f[0]]=i.checked;change()};l.appendChild(i);l.appendChild(document.createTextNode(' '+f[1]));fl.appendChild(l)});
$('f-q').addEventListener('input',function(){state.q=this.value.trim();change()});
['ent','ty','rg','st','pr','cs','geo','sort'].forEach(function(k){$('f-'+k).addEventListener('change',function(){state[k]=this.value;change()})});
document.querySelectorAll('[data-seg]').forEach(function(b){b.onclick=function(){var on=segActive(b.dataset.seg);if(on){unseg(b.dataset.seg)}else{SEG[b.dataset.seg]()}syncUI();change()}});
$('f-reset').onclick=function(){reset();syncUI();change()};
$('inv-more').onclick=function(){shown+=PAGE;render()};
syncUI();render();root.classList.add('ready')}
function unseg(k){if(k==='proptech')delete state.sec['Real estate / Proptech'];if(k==='legal')delete state.sec['Legal tech'];if(k==='solo')delete state.flags.sf;if(k==='boot')delete state.flags.bf;if(k==='preseed')delete state.stg['Pre-seed'];if(k==='angels')state.ent=''}
function reset(){state.q='';state.ent=state.ty=state.rg=state.st=state.pr=state.cs=state.geo='';state.sec={};state.stg={};state.flags={};state.sort='pri'}
fetch('/investors/data.json').then(function(r){return r.json()}).then(function(j){DATA=j.items;init()}).catch(function(){$('inv-count').textContent='Could not load the investor data. Please reload.'});
window.__inv={state:state,get view(){return view}};
})();
