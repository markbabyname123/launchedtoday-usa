(function(){
var root=document.getElementById('x-investors');if(!root)return;
var DATA=[],view=[],state={q:'',stg:'',ent:''};
var $=function(id){return document.getElementById(id)};
function el(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e}
function prep(r){r._q=[r.name,r.firm,r.handle,r.url,r.type,r.focus,(r.stages||[]).join(' ')].join(' ').toLowerCase()}
function pass(r){
  if(state.q){var t=state.q.toLowerCase().split(/\s+/);for(var i=0;i<t.length;i++)if(t[i]&&r._q.indexOf(t[i])<0)return false}
  if(state.ent&&r.entity!==state.ent)return false;
  if(state.stg&&(r.stages||[]).indexOf(state.stg)<0)return false;
  return true;
}
function card(r){
  var c=el('li','inv-card');
  var h=el('div','inv-h');h.appendChild(el('h3','',r.name));h.appendChild(el('span','tag t-type',r.type||(r.entity==='Firm'?'Firm':'Investor')));c.appendChild(h);
  var role=[];if(r.firm&&r.firm!==r.name)role.push(r.firm);if(r.focus)role.push(r.focus);
  if(role.length)c.appendChild(el('p','inv-role',role.join('. ')));
  var tg=el('div','inv-tags');(r.stages||[]).forEach(function(s){tg.appendChild(el('span','tag t-stg',s))});c.appendChild(tg);
  var b=el('div','inv-btns');
  var a=document.createElement('a');a.className='btn-s xiv-url';a.href=r.url;a.target='_blank';a.rel='noopener noreferrer nofollow';a.textContent=r.url;b.appendChild(a);
  c.appendChild(b);
  return c;
}
function render(){
  view=DATA.filter(pass).sort(function(a,b){return a.name.localeCompare(b.name)||a.handle.localeCompare(b.handle)});
  if($('xiv-count'))$('xiv-count').textContent=view.length+' of '+DATA.length+' investors match';
  var list=$('xiv-list');if(!list)return;
  list.textContent='';
  var fr=document.createDocumentFragment();
  for(var i=0;i<view.length;i++)fr.appendChild(card(view[i]));
  list.appendChild(fr);
  if($('xiv-empty'))$('xiv-empty').hidden=view.length>0;
}
function stages(){
  var m={};
  DATA.forEach(function(r){(r.stages||[]).forEach(function(s){if(s)m[s]=(m[s]||0)+1})});
  var order=['Pre-seed','Seed','Series A','Series B+'];
  var keys=Object.keys(m).sort(function(a,b){var ia=order.indexOf(a),ib=order.indexOf(b);if(ia<0)ia=99;if(ib<0)ib=99;return ia-ib||a.localeCompare(b)});
  return keys.map(function(k){return [k,m[k]]});
}
function init(){
  DATA.forEach(prep);
  var sel=$('xiv-stg');
  if(sel){
    sel.textContent='';
    sel.appendChild(new Option('All stages',''));
    stages().forEach(function(v){
      sel.appendChild(new Option(v[0]+' ('+v[1]+')',v[0]));
    });
  }
  if($('xiv-q'))$('xiv-q').addEventListener('input',function(){state.q=this.value.trim();render()});
  if($('xiv-stg'))$('xiv-stg').addEventListener('change',function(){state.stg=this.value;render()});
  if($('xiv-ent'))$('xiv-ent').addEventListener('change',function(){state.ent=this.value;render()});
  if($('xiv-reset'))$('xiv-reset').onclick=function(){
    state.q='';state.stg='';state.ent='';
    if($('xiv-q'))$('xiv-q').value='';
    if($('xiv-stg'))$('xiv-stg').value='';
    if($('xiv-ent'))$('xiv-ent').value='';
    render();
  };
  render();
  root.classList.add('ready');
}
function start(j){DATA=(j&&j.items)||[];init()}
var tag=$('xiv-data');
if(tag&&tag.textContent){
  try{start(JSON.parse(tag.textContent));}
  catch(e){if($('xiv-count'))$('xiv-count').textContent='Could not read the inlined X investor list ('+e.message+'). Please reload.';}
}else{
  fetch(root.dataset.src||'/investors/x-investors.json',{credentials:'same-origin',cache:'no-store'}).then(function(r){if(!r.ok)throw new Error(r.status);return r.json()}).then(start).catch(function(e){if($('xiv-count'))$('xiv-count').textContent='Could not load the X investor list ('+e.message+'). Please reload.';});
}
window.__xiv={state:state,get view(){return view}};
})();
