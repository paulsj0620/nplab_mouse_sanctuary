(function(root){
'use strict';
const F=typeof module!=='undefined'?require('./chart.js'):root.Figure;
const categories=['Body weight','FACS','Histology','qPCR','Metabolic outcomes','Other measurements'];
const sort=(a,b)=>String(a??'').localeCompare(String(b??''),undefined,{numeric:true});
function build(data){
 const mice=new Map(data.mice.map(m=>[m.mouse_id,m])),metrics=new Map(data.metrics.map(m=>[m.id,m]));
 const paths=new Map();
 for(const c of F.metricChoices(data,data.metrics))if(!paths.has(c.metric.id))paths.set(c.metric.id,c.path);
 const definitions=new Map();
 for(const m of data.metrics){
  let labels={};try{labels=JSON.parse(m.identity||'{}')||{};}catch{}
  const path=paths.get(m.id)||[];
  const category=F.isWeight(m)?'Body weight':m.gate?'FACS':path[0]==='Histology'||/^(PSR|HE\b|H&E|lipid droplet)/i.test(m.name)?'Histology':labels.pathway||/qPCR/i.test(m.name)?'qPCR':path[0]==='Metabolic outcome'||/weight|cholesterol|ldl|hdl|triglyceride|glucose|^(OGTT|ITT)\b/i.test(m.name)?'Metabolic outcomes':'Other measurements';
  definitions.set(m.id,{category,organ:m.organ||'',panel:category==='FACS'?(labels.panel||path[2]||'Unspecified panel'):category==='qPCR'?(labels.pathway||'Unspecified pathway'):''});
 }
 const byMouse=new Map(data.mice.map(m=>[m.mouse_id,[]]));
 for(const r of data.measurements){if(!byMouse.has(r.mouse_id))byMouse.set(r.mouse_id,[]);byMouse.get(r.mouse_id).push(r);}
 const label=id=>{const m=metrics.get(id);return m?[m.name,m.organ,m.gate,m.parent_gate?'parent: '+m.parent_gate:'',m.unit?`(${m.unit}${m.denominator?' / '+m.denominator:''})`:'',`#${m.id}`].filter(Boolean).join(' · '):`Metric #${id}`;};
 const mouseText=m=>[m.mouse_id,m.experiment,m.diet,m.group_name,m.weeks,m.strain,m.note].join(' ').toLowerCase();
 const rowText=r=>[mouseText(mice.get(r.mouse_id)||{}),label(r.metric_id),definitions.get(r.metric_id)?.category,definitions.get(r.metric_id)?.panel,r.timepoint,r.replicate,r.missing_reason].join(' ').toLowerCase();
 return {data,mice,metrics,definitions,byMouse,label,mouseText,rowText};
}
function select(model,state,query=''){
 const q=query.trim().toLowerCase();
 const baseMice=model.data.mice.filter(m=>(!state.experiment||m.experiment===state.experiment)&&(!state.diet||(m.diet||m.group_name||'')===state.diet));
 const visibleMice=baseMice.filter(m=>!q||model.mouseText(m).includes(q)||(model.byMouse.get(m.mouse_id)||[]).some(r=>model.rowText(r).includes(q)));
 const ids=new Set(baseMice.map(m=>m.mouse_id));
 const scopeRows=model.data.measurements.filter(r=>ids.has(r.mouse_id)&&(!state.mouse||r.mouse_id===state.mouse)&&(!q||model.rowText(r).includes(q)));
 const rows=scopeRows.filter(r=>{const d=model.definitions.get(r.metric_id)||{};return (!state.category||d.category===state.category)&&(!state.organ||d.organ===state.organ)&&(!state.panel||d.panel===state.panel)&&(!state.metric||String(r.metric_id)===state.metric)&&(!state.time||r.timepoint===state.time);});
 return {visibleMice,scopeRows,rows};
}
function create({onChange}){
 const host=document.querySelector('#data-browser'),raw=document.querySelector('#data-raw'),kind=document.querySelector('#table-kind');
 const state={mode:'mouse',mouse:'',category:'',organ:'',panel:'',metric:'',time:'',experiment:'',diet:''};
 let model=null,page=0,lastQuery='',openBranches=new Set();
 const t=(en,ko)=>document.documentElement.lang==='ko'?ko:en,esc=F.esc;
 const categoryLabel=c=>c==='Other measurements'?t(c,'기타 측정'):c==='Metabolic outcomes'?t(c,'대사 지표'):c;
 const resetFeatures=()=>{for(const k of ['category','organ','panel','metric','time'])state[k]='';page=0;};
 const update=()=>onChange();
 document.querySelector('#data-modes').onclick=e=>{const b=e.target.closest('[data-data-mode]');if(!b)return;state.mode=b.dataset.dataMode;state.mouse='';resetFeatures();update();};
 host.onclick=e=>{
  const b=e.target.closest('[data-browse-mouse],[data-category],[data-browse-back],[data-browse-page],[data-browse-clear]');if(!b)return;
  if(b.hasAttribute('data-browse-mouse')){state.mode='mouse';state.mouse=b.dataset.browseMouse;resetFeatures();}
  else if(b.hasAttribute('data-category')){state.category=b.dataset.category;for(const k of ['organ','panel','metric','time'])state[k]='';page=0;}
  else if(b.hasAttribute('data-browse-back')){state.mouse='';resetFeatures();}
  else if(b.hasAttribute('data-browse-clear')){state.experiment='';state.diet='';state.mouse='';document.querySelector('#search').value='';resetFeatures();}
  else page+=Number(b.dataset.browsePage);
  update();
 };
 host.onchange=e=>{
  const key=e.target.dataset.browseFilter;if(!key)return;state[key]=e.target.value;page=0;
  if(key==='experiment'){state.diet='';state.mouse='';for(const k of ['organ','panel','metric','time'])state[k]='';}
  if(key==='diet'){state.mouse='';for(const k of ['organ','panel','metric','time'])state[k]='';}
  if(key==='organ'){state.panel='';state.metric='';state.time='';}
  if(key==='panel'){state.metric='';state.time='';}
  if(key==='metric')state.time='';
  update();
 };
 const selectHTML=(key,label,values)=>{if(state[key]&&!values.some(v=>(Array.isArray(v)?v[0]:v)===state[key]))values=[...values,[state[key],(key==='metric'?model.label(Number(state[key])):state[key])+' · '+t('No matching records','일치 기록 없음')]];return `<label>${esc(label)}<select data-browse-filter="${key}"><option value="">${t('All','전체')}</option>${values.map(v=>{const [value,name]=Array.isArray(v)?v:[v,v];return `<option value="${esc(value)}" ${state[key]===value?'selected':''}>${esc(name)}</option>`;}).join('')}</select></label>`;};
 const unique=values=>[...new Set(values.filter(Boolean))].sort(sort);
 const table=(headers,rows)=>`<div class="table-scroll"><table><thead><tr>${headers.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>'<tr>'+row.map(v=>`<td>${v}</td>`).join('')+'</tr>').join('')}</tbody></table></div>`;
 const pager=(total)=>{const pages=Math.max(1,Math.ceil(total/50));page=Math.max(0,Math.min(page,pages-1));return `<div class="paging"><button data-browse-page="-1" ${page===0?'disabled':''}>${t('Previous','이전')}</button><span>${page+1} / ${pages} · ${total} ${t('records','개 기록')}</span><button data-browse-page="1" ${page>=pages-1?'disabled':''}>${t('Next','다음')}</button></div>`;};
 function render(data){
  if(model?.data!==data){model=build(data);if(state.mouse&&!model.mice.has(state.mouse))state.mouse='';}
  const q=document.querySelector('#search').value;if(q!==lastQuery){page=0;lastQuery=q;}
  for(const b of document.querySelectorAll('[data-data-mode]')){b.setAttribute('aria-pressed',String(state.mode===b.dataset.dataMode));b.textContent=b.dataset.dataMode==='mouse'?t('By mouse','마우스별 보기'):b.dataset.dataMode==='type'?t('By data type','데이터 종류별 보기'):t('All records','전체 기록');}
  document.querySelector('#data-csv').textContent=t('All measurements CSV','전체 측정값 CSV');
  host.hidden=state.mode==='raw';raw.hidden=state.mode!=='raw';kind.hidden=state.mode!=='raw';
  if(state.mode==='raw')return;
  for(const el of host.querySelectorAll('[data-browse-branch]')){if(el.open)openBranches.add(el.dataset.browseBranch);else openBranches.delete(el.dataset.browseBranch);}
  const selected=select(model,state,q),{visibleMice,scopeRows}=selected;
  const experiments=unique(data.mice.map(m=>m.experiment)),diets=unique(data.mice.filter(m=>!state.experiment||m.experiment===state.experiment).map(m=>m.diet||m.group_name));
  const filters=selectHTML('experiment',t('Experiment','실험'),experiments)+selectHTML('diet',t('Diet','식이'),diets);
  const counts=new Map(categories.map(c=>[c,scopeRows.filter(r=>model.definitions.get(r.metric_id)?.category===c)]));
  const categoryButtons=`<div class="data-category-cards">${categories.filter(c=>counts.get(c).length||['Body weight','FACS','Histology'].includes(c)).map(c=>`<button data-category="${esc(c)}" aria-pressed="${state.category===c}" ${!counts.get(c).length?'disabled':''}><strong>${esc(categoryLabel(c))}</strong><span>${counts.get(c).length} ${t('records','개 기록')} · ${new Set(counts.get(c).map(r=>r.metric_id)).size} ${t('metrics','개 항목')}</span></button>`).join('')}</div>`;
  let sidebar='';
  if(state.mode==='mouse'){
   const groups=new Map();for(const m of visibleMice){const exp=m.experiment||t('Unspecified experiment','미지정 실험');if(!groups.has(exp))groups.set(exp,new Map());const diet=m.diet||m.group_name||t('Unspecified diet','미지정 식이');if(!groups.get(exp).has(diet))groups.get(exp).set(diet,[]);groups.get(exp).get(diet).push(m);}
   sidebar=[...groups].sort(([a],[b])=>sort(a,b)).map(([exp,diets])=>{const expKey=JSON.stringify([exp]);const members=[...diets.values()].flat();return `<details data-browse-branch="${esc(expKey)}" ${q||openBranches.has(expKey)||members.some(m=>m.mouse_id===state.mouse)?'open':''}><summary>${esc(exp)} <small>${members.length}</small></summary>${[...diets].sort(([a],[b])=>sort(a,b)).map(([diet,mice])=>{const key=JSON.stringify([exp,diet]);return `<details data-browse-branch="${esc(key)}" ${q||openBranches.has(key)||mice.some(m=>m.mouse_id===state.mouse)?'open':''}><summary>${esc(diet)} <small>${mice.length}</small></summary>${mice.sort((a,b)=>sort(a.mouse_id,b.mouse_id)).map(m=>`<button data-browse-mouse="${esc(m.mouse_id)}" aria-pressed="${m.mouse_id===state.mouse}"><span>Mouse ${esc(m.mouse_id)}</span><small>${(model.byMouse.get(m.mouse_id)||[]).length} ${t('records','개 기록')}${m.excluded?' · '+t('Excluded','제외됨'):''}</small></button>`).join('')}</details>`;}).join('')}</details>`;}).join('')||`<p>${t('No matching mice.','일치하는 마우스가 없습니다.')}</p>`;
  }else sidebar=`<h3>${t('Data types','데이터 종류')}</h3>${categories.map(c=>`<button data-category="${esc(c)}" aria-pressed="${state.category===c}"><span>${esc(categoryLabel(c))}</span><small>${counts.get(c).length}</small></button>`).join('')}`;
  const mouse=state.mouse?model.mice.get(state.mouse):null;
  let content=`<div class="data-detail-heading"><div><h2>${mouse?'Mouse '+esc(mouse.mouse_id):state.mode==='mouse'?t('Mouse overview','마우스 목록'):t('Browse measurements','측정 데이터 탐색')}</h2><p>${mouse?[mouse.experiment,mouse.diet||mouse.group_name,mouse.weeks?mouse.weeks+'w':'',mouse.strain||t('Unknown strain','계통 미등록'),mouse.excluded?t('Globally excluded','전체 분석에서 제외됨'):t('Included','포함됨')].map(esc).join(' · '):t('Choose a mouse or data type to explore its records.','마우스 또는 데이터 종류를 선택하여 기록을 확인하세요.')}</p>${mouse?.note?`<p>${esc(mouse.note)}</p>`:''}</div>${mouse?`<div class="data-detail-actions"><button data-browse-back>${t('All mice','마우스 목록')}</button><button data-edit-mouse="${esc(mouse.mouse_id)}">${t('Edit mouse','마우스 정보 수정')}</button></div>`:''}</div>`;
  if(state.mode==='mouse'&&!mouse){
   const sorted=[...visibleMice].sort((a,b)=>sort(a.experiment,b.experiment)||sort(a.diet||a.group_name,b.diet||b.group_name)||sort(a.mouse_id,b.mouse_id));
   const pages=pager(sorted.length);
   content+=table([t('Mouse ID','마우스 ID'),t('Experiment / Diet','실험 / 식이'),t('Mouse Strain','마우스 계통'),'Body weight','FACS','Histology',t('Other','기타'),t('Missing','결측')],sorted.slice(page*50,page*50+50).map(m=>{const records=model.byMouse.get(m.mouse_id)||[];const count=c=>records.filter(r=>model.definitions.get(r.metric_id)?.category===c).length;return [`<button data-browse-mouse="${esc(m.mouse_id)}">Mouse ${esc(m.mouse_id)}</button>${m.excluded?`<small class="data-subtext">${t('Excluded','제외됨')}</small>`:''}`,esc([m.experiment,m.diet||m.group_name,m.weeks?m.weeks+'w':''].filter(Boolean).join(' · ')),esc(m.strain)||'—',count('Body weight'),count('FACS'),count('Histology'),records.length-count('Body weight')-count('FACS')-count('Histology'),records.filter(r=>r.value===null).length];}))+pages;
   content+=`<p class="help">${t('Counts are observation records, including explicit missing values. Mice without measurements remain in the list.','건수는 명시적 결측을 포함한 관측 기록 수입니다. 측정값이 없는 마우스도 목록에 표시됩니다.')}</p>`;
  }else{
   content+=categoryButtons;
   if(!state.category){content+=`<p class="data-empty">${t('Select a data type above.','위에서 데이터 종류를 선택하세요.')}</p>`;}
   else{
    const catRows=scopeRows.filter(r=>model.definitions.get(r.metric_id)?.category===state.category);
    const orgRows=catRows.filter(r=>!state.organ||model.definitions.get(r.metric_id)?.organ===state.organ);
    const panelRows=orgRows.filter(r=>!state.panel||model.definitions.get(r.metric_id)?.panel===state.panel);
    const metricRows=panelRows.filter(r=>!state.metric||String(r.metric_id)===state.metric);
    content+=`<h3>${esc(categoryLabel(state.category))}</h3><div class="data-record-filters">${selectHTML('organ',t('Organ','장기'),unique(catRows.map(r=>model.definitions.get(r.metric_id)?.organ)))}${['FACS','qPCR'].includes(state.category)?selectHTML('panel',state.category==='qPCR'?'Pathway':t('Panel','패널'),unique(orgRows.map(r=>model.definitions.get(r.metric_id)?.panel))):''}${selectHTML('metric',t('Metric / subset','측정 항목 / subset'),unique(panelRows.map(r=>String(r.metric_id))).map(id=>{const m=model.metrics.get(Number(id));return [id,[F.gateName(m.gate),m.name,m.unit?'('+m.unit+')':'','#'+id].filter(Boolean).join(' · ')];}))}${selectHTML('time',t('Timepoint','시점'),unique(metricRows.map(r=>r.timepoint)))}</div>`;
    const rows=[...selected.rows].sort((a,b)=>sort(model.label(a.metric_id),model.label(b.metric_id))||sort(a.timepoint,b.timepoint)||sort(a.mouse_id,b.mouse_id)||sort(a.replicate,b.replicate));
    const pages=pager(rows.length),groups=new Map();
    for(const r of rows.slice(page*50,page*50+50)){if(!groups.has(r.metric_id))groups.set(r.metric_id,[]);groups.get(r.metric_id).push(r);}
    content+=`<p>${rows.length} ${t('records','개 기록')} · ${new Set(rows.map(r=>r.mouse_id)).size} ${t('mice','마우스')} · ${rows.filter(r=>r.value===null).length} ${t('missing values','개 결측값')}</p>`;
    if(state.category==='FACS'){
     content+=table([t('Subset / metric','Subset / 측정 종류'),...(mouse?[]:[t('Mouse ID','마우스 ID')]),t('Timepoint','시점'),t('Replicate','반복'),t('Value / unit','값 / 단위'),t('Missing reason','결측 사유'),t('Version','버전'),''],rows.slice(page*50,page*50+50).map(r=>{const m=model.metrics.get(r.metric_id);return [`<span title="${esc(model.label(r.metric_id))}">${esc(F.gateName(m.gate))}<small class="data-subtext">${esc(m.name)} · #${m.id}</small><small class="data-subtext">${esc([model.definitions.get(m.id).organ,model.definitions.get(m.id).panel].filter(Boolean).join(' · '))}</small></span>`,...(mouse?[]:[`<button data-browse-mouse="${esc(r.mouse_id)}">Mouse ${esc(r.mouse_id)}</button>`]),esc(r.timepoint),esc(r.replicate),(r.value===null?'—':esc(r.value))+' '+esc(m.unit),esc(r.missing_reason),esc(r.version),`<button data-edit-measure="${esc(r.id)}">${t('Edit','수정')}</button>`];}));
     if(state.metric)content+=`<p class="help" data-original>${esc(model.label(Number(state.metric)))}</p>`;
    }else content+=[...groups].map(([id,records])=>`<section class="data-metric-group"><h4 data-original>${esc(model.label(id))}</h4>${table([...(mouse?[]:[t('Mouse ID','마우스 ID'),t('Experiment / Diet','실험 / 식이')]),t('Timepoint','시점'),t('Replicate','반복'),t('Value','값'),t('Missing reason','결측 사유'),t('Version','버전'),''],records.map(r=>[...(mouse?[]:[`<button data-browse-mouse="${esc(r.mouse_id)}">Mouse ${esc(r.mouse_id)}</button>`,esc([model.mice.get(r.mouse_id)?.experiment,model.mice.get(r.mouse_id)?.diet||model.mice.get(r.mouse_id)?.group_name].filter(Boolean).join(' · '))]),esc(r.timepoint),esc(r.replicate),r.value===null?'—':esc(r.value),esc(r.missing_reason),esc(r.version),`<button data-edit-measure="${esc(r.id)}">${t('Edit','수정')}</button>`]))}</section>`).join('')||(rows.length?'':`<p class="data-empty">${t('No records match these filters.','현재 조건에 맞는 기록이 없습니다.')}</p>`);
    if(!rows.length&&state.category==='FACS')content+=`<p class="data-empty">${t('No records match these filters.','현재 조건에 맞는 기록이 없습니다.')}</p>`;
    content+=pages;
   }
  }
  host.innerHTML=`<div class="data-browser-layout"><aside class="data-browser-sidebar"><div class="data-scope-filters">${filters}<button data-browse-clear>${t('Reset filters','필터 초기화')}</button></div><div class="data-browser-tree">${sidebar}</div></aside><div class="data-browser-detail">${content}</div></div>`;
  document.querySelector('#data-count').textContent=`${data.mice.length} ${t('mice','마우스')} · ${data.metrics.length} ${t('metrics','측정 항목')} · ${data.measurements.length} ${t('observations','관측 기록')} · ${t('Matching mice','검색된 마우스')} ${visibleMice.length}`;
 }
 return {render};
}
const api={build,select,create};if(typeof module!=='undefined')module.exports=api;else root.DataBrowser=api;
})(typeof window!=='undefined'?window:globalThis);
