/* Correlation workspace: saved exclusions are read-only; one point per paired mouse. */
(() => {
'use strict';
const q=s=>document.querySelector(s),e=Figure.esc,t=(en,ko)=>document.documentElement.lang==='ko'?ko:en;
const graph=q('#graphs'),tab=document.createElement('button');tab.id='correlation-open';tab.type='button';tab.textContent='Correlation';tab.setAttribute('aria-pressed','false');
q('.graph-selection-actions .import-tabs').append(tab);
const view=document.createElement('section');view.id='correlation-view';view.hidden=true;view.setAttribute('data-no-translate','');q('.graph-toolbar').after(view);
let catalog=null,selected=new Set(),axes={x:[],y:[]},result=null,selectedPlots=[],loading=false,generation=0,ack='',treeOpen=new Set(),selectedOnly=false,step=1;
const warning=document.createElement('dialog');warning.id='correlation-strain-warning';warning.setAttribute('data-no-translate','');document.body.append(warning);
const featureText=f=>[f.label,f.name!==f.label?f.name:'',f.unit,f.denominator?`denominator: ${f.denominator}`:'',f.timepoint,`rep ${f.replicate}`].filter(Boolean).join(' · ');
const mixed=ids=>[...new Set((catalog?.mice||[]).filter(m=>ids.has(m.mouse_id)&&!m.excluded).map(m=>m.strain).filter(Boolean))].sort();
const mixedStudies=ids=>{const kinds=new Set((catalog?.mice||[]).filter(m=>ids.has(m.mouse_id)&&!m.excluded).map(m=>m.study_type));return kinds.has('infection')&&kinds.has('di');};
const signature=ids=>JSON.stringify([...ids].sort());
function strainBreakdown(ids){
 const groups=new Map(),names={di:'DI',infection:'Infection',basic:t('Basic diet','기본 식이')};
 for(const mouse of catalog.mice){
  if(!ids.has(mouse.mouse_id)||mouse.excluded)continue;
  const study=mouse.study_type||'unclassified';if(!groups.has(study))groups.set(study,new Map());
  const counts=groups.get(study),strain=mouse.strain||'';counts.set(strain,(counts.get(strain)||0)+1);
 }
 const order=['di','infection','basic'];
 const rows=[...groups].sort(([a],[b])=>(order.includes(a)?order.indexOf(a):3)-(order.includes(b)?order.indexOf(b):3)).flatMap(([study,counts])=>[...counts].sort(([a],[b])=>a.localeCompare(b)).map(([strain,count])=>`<tr><th scope="row">${e(names[study]||t('Unclassified','미분류'))}</th><td>${e(strain==='C57BL/6'?'C57BL/6 (B6)':strain||t('Unknown strain','Strain 미확인'))}</td><td class="num">${count}</td></tr>`)).join('');
 return `<table class="corr-strain-table"><thead><tr><th>${t('Study','실험 유형')}</th><th>Mouse strain</th><th>${t('Mice','마우스 수')}</th></tr></thead><tbody>${rows}</tbody></table>`;
}
function warnStrains(next){
 return new Promise(resolve=>{
  const strains=mixed(next);if((strains.length<2&&!mixedStudies(next))||ack===signature(next))return resolve(true);
  warning.innerHTML=`<h2>${t('Different mouse strains','서로 다른 Mouse Strain')}</h2><p>${t('This selection combines different mouse strains. A pooled correlation can reflect strain or experimental differences.','서로 다른 strain이 함께 선택되었습니다. 전체 상관관계에는 strain이나 실험 조건의 차이가 반영될 수 있습니다.')}</p>${strainBreakdown(next)}<p>${t('Review the selected experiments before continuing.','선택한 실험을 확인한 후 계속하세요.')}</p><div class="corr-actions"><button id="corr-cancel-mixed">${t('Return to selection','선택으로 돌아가기')}</button><button id="corr-accept-mixed">${t('Continue with these strains','이 strain들을 함께 분석')}</button></div>`;
  warning.oncancel=ev=>{ev.preventDefault();warning.close();resolve(false);};
  warning.querySelector('#corr-cancel-mixed').onclick=()=>{warning.close();resolve(false);};
  warning.querySelector('#corr-accept-mixed').onclick=()=>{ack=signature(next);warning.close();resolve(true);};warning.showModal();
 });
}
function setStep(next,move=false){
 step=next;view.dataset.step=String(step);
 q('#corr-dataset').hidden=step!==1;q('#corr-axes').hidden=step!==2;q('.corr-output').hidden=step!==3;
 q(step===3?'.corr-output':'#corr-wizard-footer').prepend(q('#corr-state'));
 q('.corr-controls').hidden=step===3;q('#corr-wizard-footer').hidden=step===3;
 view.querySelectorAll('[data-corr-step]').forEach(button=>{const n=Number(button.dataset.corrStep);button.setAttribute('aria-current',n===step?'step':'false');button.disabled=loading||(n===2&&!selected.size)||(n===3&&!result);});
 q('#corr-refresh').disabled=loading;q('#corr-next').hidden=step!==1;q('#corr-next').disabled=!selected.size||loading;
 q('#corr-back').hidden=step!==2;q('#corr-generate').hidden=step!==2;q('#corr-generate').disabled=loading||!axes.x.length||!axes.y.length;
 q('#corr-summary').textContent=step===3?`${selected.size} ${t('mice','마우스')} · X: ${q('#corr-x-panel').value} · Y: ${q('#corr-y-panel').value}`:'';
 scheduleFit();
 if(move){view.scrollIntoView({block:'start'});q(`[data-corr-step="${step}"]`).focus({preventScroll:true});}
}
// Fit on-screen charts independently of their full-size export SVGs.
let fitFrame=0;
function fitCharts(){
 fitFrame=0;if(view.hidden||graph.hidden||step!==3)return;
 const heat=q('.corr-heatmap');
 if(heat&&result){const width=Math.floor(heat.clientWidth);if(width>0&&heat.dataset.width!==String(width)){const active=heat.contains(document.activeElement)?document.activeElement?.dataset.corrCell:null;heat.innerHTML=heatmapView(width);heat.dataset.width=String(width);syncPlotSelection();if(active!=null)heat.querySelector(`[data-corr-cell="${active}"]`)?.focus({preventScroll:true});}}
 for(const frame of view.querySelectorAll('.corr-scatter-svg')){
  const svg=frame.querySelector('svg');if(!svg)continue;
  const card=frame.closest('.corr-card'),style=getComputedStyle(card),scatter=frame.classList.contains('corr-scatter-svg');
  const outerHeight=el=>{const cs=getComputedStyle(el);return el.getBoundingClientRect().height+parseFloat(cs.marginTop)+parseFloat(cs.marginBottom);};
  const chrome=parseFloat(style.paddingTop)+parseFloat(style.paddingBottom)+2+[...card.children].filter(el=>el!==frame).reduce((sum,el)=>{
   if(el.tagName!=='DETAILS')return sum+outerHeight(el);
   const cs=getComputedStyle(el);return sum+outerHeight(el.querySelector('summary'))+parseFloat(cs.paddingTop)+parseFloat(cs.paddingBottom)+parseFloat(cs.borderTopWidth)+parseFloat(cs.marginTop)+parseFloat(cs.marginBottom);
  },0);
  const top=scatter?16:Math.min(card.getBoundingClientRect().top+scrollY,90+card.getBoundingClientRect().top-view.getBoundingClientRect().top);
  const available=Math.max(180,innerHeight-Math.max(16,top)-chrome-24),w=Number(svg.getAttribute('width')),h=Number(svg.getAttribute('height'));
  // Fit every row, column and legend inside the available display area.
  const scale=Math.min(1,frame.clientWidth/w,available/h);
  svg.style.width=(w*scale)+'px';svg.style.height=(h*scale)+'px';frame.style.maxHeight=available+'px';
 }
}
function scheduleFit(){if(!fitFrame)fitFrame=requestAnimationFrame(fitCharts);}
window.addEventListener('resize',scheduleFit);
const chartSizing=new ResizeObserver(scheduleFit);chartSizing.observe(q('.graph-toolbar'));chartSizing.observe(q('#workspace>header'));
new MutationObserver(scheduleFit).observe(graph,{attributes:true,attributeFilter:['hidden','class']});
function invalidate(){generation++;result=null;selectedPlots=[];if(q('#corr-results'))q('#corr-results').innerHTML='';if(q('#corr-state'))q('#corr-state').textContent='';if(q('#corr-dataset'))setStep(step===3?1:step);}
function shell(){
 view.innerHTML=`<div class="corr-workflow"><nav class="corr-steps" aria-label="${t('Correlation steps','상관분석 단계')}"><button data-corr-step="1">1 · ${t('Select dataset','데이터셋 선택')}</button><button data-corr-step="2">2 · ${t('Heatmap axes','히트맵 축 설정')}</button><button data-corr-step="3">3 · ${t('Results','결과')}</button><button id="corr-refresh">${t('Refresh dataset','데이터셋 새로고침')}</button></nav><p id="corr-summary"></p><div class="corr-layout"><aside class="corr-controls"><section id="corr-dataset" class="corr-card"><h3>1 · ${t('Select dataset','데이터셋 선택')}</h3><div class="corr-actions"><button data-corr-scope="di">DI</button><button data-corr-scope="basic">Basic diet</button><button data-corr-scope="infection">Infection</button><button data-corr-scope="none">${t('Clear','해제')}</button></div><p class="help">${t('Combine groups. Select a fully selected group again to remove it. Group buttons apply to the entire group, regardless of search.','그룹을 함께 선택할 수 있습니다. 모두 선택된 그룹을 다시 누르면 해제됩니다. 그룹 버튼은 검색과 관계없이 해당 그룹 전체에 적용됩니다.')}</p><input id="corr-search" type="search" placeholder="${t('Find experiment or mouse','실험 또는 마우스 검색')}" aria-label="${t('Find experiment or mouse','실험 또는 마우스 검색')}"><p id="corr-selection" role="status"></p><div class="corr-tree-tools"><label><input id="corr-selected-only" type="checkbox" ${selectedOnly?'checked':''}>${t('Selected mice only','선택된 마우스만 보기')}</label><button id="corr-expand-tree">${t('Expand all','모두 펼치기')}</button><button id="corr-collapse-tree">${t('Collapse all','모두 접기')}</button></div><p id="corr-filter-summary" role="status"></p><div id="corr-tree"></div><p id="corr-tree-end"></p><p class="help">${t('Experiment → Diet → Mouse. Saved Global Exclusions are respected; this selection does not change them.','Experiment → Diet → Mouse. 저장된 Global Exclusion을 적용하며, 여기서 선택해도 기존 제외 설정은 바뀌지 않습니다.')}</p></section><section id="corr-axes" class="corr-card"><h3>2 · ${t('Heatmap axes','히트맵 축 설정')}</h3><div class="corr-axis-grid">${['x','y'].map(axis=>`<fieldset class="corr-axis"><legend>${axis.toUpperCase()} ${t('axis','축')}</legend><label>${t('Panel','패널')}<select id="corr-${axis}-panel"></select></label><div class="corr-axis-filters"><label>${t('Organ','장기')}<select id="corr-${axis}-organ"></select></label><label>${t('Statistic','측정 종류')}<select id="corr-${axis}-stat"></select></label></div><label>${t('Timepoint','시점')}<select id="corr-${axis}-time"></select></label><label>${t('Replicate','반복')}<select id="corr-${axis}-rep"></select></label><details><summary>${t('Subsets / measures','Subset / 측정 지표')} <span id="corr-${axis}-count"></span></summary><div id="corr-${axis}-features" class="corr-feature-list"></div></details></fieldset>`).join('')}</div><label>${t('Significance stars','유의성 별표 기준')}<select id="corr-significance"><option value="p">${t('Raw p-value (unadjusted)','원래 p값 (미보정)')}</option><option value="q">${t('BH-adjusted p-value','BH 보정 p값')}</option></select></label><p class="help">${t('Pearson r · two-sided. Each cell uses mice with both values; n is shown per pair. No missing-value imputation or replicate averaging.','Pearson r · 양측검정. 두 값이 모두 있는 마우스로 계산하며 각 조합의 n을 표시합니다. 결측값 대체와 반복 측정 평균은 하지 않습니다.')}</p></section><footer id="corr-wizard-footer"><p id="corr-state" role="status" aria-live="polite"></p><div class="corr-actions"><button id="corr-back">${t('Back to dataset','데이터셋으로 돌아가기')}</button><button id="corr-next" class="primary">${t('Next: Heatmap axes','다음: 히트맵 축 설정')}</button><button id="corr-generate" class="primary">${t('Generate correlation heatmap','상관관계 히트맵 생성')}</button></div></footer></aside><div class="corr-output"><div id="corr-results"></div></div></div></div>`;
 view.querySelectorAll('[data-corr-step]').forEach(button=>button.onclick=()=>setStep(Number(button.dataset.corrStep),true));
 q('#corr-next').onclick=()=>setStep(2,true);q('#corr-back').onclick=()=>setStep(1,true);
 q('#corr-search').oninput=()=>renderTree();
 q('#corr-selected-only').onchange=()=>{selectedOnly=q('#corr-selected-only').checked;renderTree(selectedOnly);};
 for(const [id,open] of [['corr-expand-tree',true],['corr-collapse-tree',false]])q('#'+id).onclick=()=>{
  q('#corr-tree').querySelectorAll('details').forEach(d=>{d.open=open;open?treeOpen.add(d.dataset.key):treeOpen.delete(d.dataset.key);});
 };
 view.querySelectorAll('[data-corr-scope]').forEach(b=>b.onclick=()=>{
  const scope=b.dataset.corrScope;if(scope==='none'){changeSelection(new Set());return;}
  const ids=catalog.mice.filter(m=>!m.excluded&&m.study_type===scope).map(m=>m.mouse_id),next=new Set(selected),remove=ids.length>0&&ids.every(id=>selected.has(id));
  for(const id of ids)remove?next.delete(id):next.add(id);
  changeSelection(next);
 });
 q('#corr-tree').onchange=ev=>{const box=ev.target.closest('[data-corr-mouse],[data-corr-branch]');if(!box)return;const next=new Set(selected),ids=box.dataset.corrMouse?[box.dataset.corrMouse]:JSON.parse(box.dataset.corrBranch);for(const id of ids)box.checked?next.add(id):next.delete(id);changeSelection(next);};
 q('#corr-tree').onclick=ev=>{if(ev.target.matches('input'))ev.stopPropagation();};
 q('#corr-generate').onclick=calculate;q('#corr-refresh').onclick=()=>load(true);
 q('#corr-significance').onchange=renderResult;
 for(const a of ['x','y']){
  q(`#corr-${a}-panel`).onchange=()=>{axisControls(a,'panel');invalidate();};
  for(const name of ['organ','stat','time','rep'])q(`#corr-${a}-${name}`).onchange=()=>{axisControls(a,name);invalidate();};
  q(`#corr-${a}-features`).onchange=ev=>{const box=ev.target.closest('[data-feature]');if(!box)return;const set=new Set(axes[a]);box.checked?set.add(box.dataset.feature):set.delete(box.dataset.feature);axes[a]=[...set];q(`#corr-${a}-count`).textContent=axes[a].length;invalidate();};
 }
 renderTree();resetAxes();setStep(step===3&&!result?1:step);
}
function renderTree(expandAll=false){
 const root=q('#corr-tree');if(!root||!catalog)return;
 for(const button of view.querySelectorAll('[data-corr-scope]')){
  const scope=button.dataset.corrScope;if(scope==='none'){button.disabled=!selected.size;continue;}
  const mice=catalog.mice.filter(m=>!m.excluded&&m.study_type===scope),n=mice.filter(m=>selected.has(m.mouse_id)).length;
  button.setAttribute('aria-pressed',n===0?'false':n===mice.length?'true':'mixed');button.disabled=!mice.length;
  button.textContent=({di:'DI',basic:t('Basic diet','기본 식이'),infection:'Infection'})[scope]+` · ${n}/${mice.length}`;
 }
 root.querySelectorAll('details').forEach(d=>d.open?treeOpen.add(d.dataset.key):treeOpen.delete(d.dataset.key));
 const search=q('#corr-search').value.trim().toLowerCase(),visible=[];const groups=new Map();
 for(const m of catalog.mice){if(selectedOnly&&!selected.has(m.mouse_id))continue;if(search&&![m.mouse_id,m.experiment,m.diet,m.strain].join(' ').toLowerCase().includes(search))continue;visible.push(m);const exp=m.experiment||t('Unspecified experiment','미기재 실험');if(!groups.has(exp))groups.set(exp,new Map());const diets=groups.get(exp),diet=m.diet||m.group_name||t('Unspecified diet','미기재 식이');if(!diets.has(diet))diets.set(diet,[]);diets.get(diet).push(m);}
 const branch=(label,key,mice,body)=>{const eligible=mice.filter(m=>!m.excluded),n=eligible.filter(m=>selected.has(m.mouse_id)).length;return `<details class="sample-branch" data-key="${e(key)}" ${search||expandAll===true||treeOpen.has(key)?'open':''}><summary><input type="checkbox" aria-label="${e(label)}" data-corr-branch="${e(JSON.stringify(eligible.map(m=>m.mouse_id)))}" ${!eligible.length?'disabled':''} ${n&&n===eligible.length?'checked':''} ${n&&n<eligible.length?'data-partial':''}><span>${e(label)}</span><small>${n}/${eligible.length}</small></summary>${body}</details>`;};
 root.innerHTML=[...groups].sort(([a],[b])=>a.localeCompare(b,undefined,{numeric:true})).map(([exp,diets])=>{const mice=[...diets.values()].flat();return branch(exp+' · '+[...new Set(mice.map(m=>m.weeks).filter(Boolean))].join('/')+'w',exp,mice,[...diets].map(([diet,ms])=>branch(diet,exp+'/'+diet,ms,'<div class="corr-mice">'+ms.map(m=>`<label class="sample-row ${m.excluded?'is-excluded':''}"><input type="checkbox" data-corr-mouse="${e(m.mouse_id)}" aria-label="Mouse ${e(m.mouse_id)}" ${selected.has(m.mouse_id)?'checked':''} ${m.excluded?'disabled':''}><span>Mouse ${e(m.mouse_id)}<small>${e(m.strain||t('Unknown strain','Strain 미확인'))}${m.excluded?' · '+t('Globally excluded','전체 제외'):''}</small></span></label>`).join('')+'</div>')).join(''));}).join('')||`<p>${t('No matching mice.','일치하는 마우스가 없습니다.')}</p>`;
 root.querySelectorAll('[data-partial]').forEach(b=>{b.indeterminate=true;b.setAttribute('aria-checked','mixed');});
 const shownSelected=visible.filter(m=>selected.has(m.mouse_id)).length,hiddenSelected=selected.size-shownSelected;
 q('#corr-filter-summary').textContent=t(`${visible.length} mice in this list · ${shownSelected} selected${hiddenSelected?` · ${hiddenSelected} selected mice outside this filter`:''}`,`현재 목록 ${visible.length}마리 · 선택 ${shownSelected}마리${hiddenSelected?` · 필터 밖에 선택된 마우스 ${hiddenSelected}마리`:''}`);
 q('#corr-tree-end').textContent=t(`End of list · ${groups.size} experiments · ${visible.length} mice`, `목록 끝 · 실험 ${groups.size}개 · 마우스 ${visible.length}마리`);
 q('#corr-selection').textContent=`${selected.size} ${t('mice selected','마우스 선택')} · ${mixed(selected).join(' / ')||'—'}`;
}
async function changeSelection(next){if(!await warnStrains(next)){renderTree();return;}selected=next;invalidate();renderTree();resetAxes();setStep(step);}
function available(){return catalog.features.filter(f=>f.mouse_ids.some(id=>selected.has(id)));}
function setOptions(el,values,preferred){const previous=preferred??el.value;el.innerHTML=values.map(v=>`<option value="${e(v)}">${e(v||'—')}</option>`).join('');el.disabled=!values.length;if(values.includes(previous))el.value=previous;}
function resetAxes(){for(const a of ['x','y']){const panels=[...new Set(available().map(f=>f.panel))].sort();setOptions(q(`#corr-${a}-panel`),panels,q(`#corr-${a}-panel`).value||(a==='x'?'T Cell Panel':'Histology'));axisControls(a,'panel');}}
function axisControls(a,changed){
 let fs=available().filter(f=>f.panel===q(`#corr-${a}-panel`).value);const order=['organ','stat','time','rep'],keys={organ:'organ',stat:'statistic',time:'timepoint',rep:'replicate'},reset=changed==='panel'?-1:order.indexOf(changed);
 for(let i=0;i<order.length;i++){const name=order[i],el=q(`#corr-${a}-${name}`);if(i>reset)setOptions(el,[...new Set(fs.map(f=>f[keys[name]]))].sort((a,b)=>a.localeCompare(b,undefined,{numeric:true})),name==='stat'?'Frequency':name==='time'?'endpoint':name==='rep'?'1':el.value);fs=fs.filter(f=>f[keys[name]]===el.value);}
 axes[a]=fs.map(f=>f.key);q(`#corr-${a}-count`).textContent=fs.length;
 q(`#corr-${a}-features`).innerHTML=fs.map(f=>`<label title="${e([featureText(f),f.gate].join(' · '))}"><input type="checkbox" data-feature="${e(f.key)}" checked><span>${e(f.label)}<small>${e(f.unit)}${f.denominator?' · '+e(f.denominator):''} · ID ${e(f.metric_id)}</small></span></label>`).join('')||`<p>${t('No measured values for this selection.','선택한 샘플에 측정값이 없습니다.')}</p>`;
}
async function calculate(){
 if(loading)return;if(!selected.size||!axes.x.length||!axes.y.length){q('#corr-state').textContent=t('Select mice and at least one measure on each axis.','마우스와 각 축의 지표를 선택하세요.');return;}
 if(!await warnStrains(selected))return;const request=++generation;loading=true;setStep(step);q('#corr-axes').inert=true;q('#corr-back').disabled=true;q('#corr-state').textContent=t('Calculating paired mouse correlations…','마우스별 측정값을 연결해 계산 중…');
 try{const response=await api('/correlation/analyze','POST',{revision:catalog.revision,mouse_ids:[...selected],x:axes.x,y:axes.y,acknowledge_mixed_strains:ack===signature(selected)});if(request!==generation)return;result=response;selectedPlots=[];renderResult();setStep(3,true);}
 catch(error){if(request===generation)q('#corr-state').textContent=error.message;}finally{loading=false;if(q('#corr-generate')){q('#corr-axes').inert=false;q('#corr-back').disabled=false;setStep(step);if(step===3)q('[data-corr-step="3"]').focus({preventScroll:true});}}
}
const stars=p=>p==null?'':p<.001?'***':p<.01?'**':p<.05?'*':'';
const number=v=>v==null?'—':Math.abs(v)<.0001&&v!==0?v.toExponential(2):Number(v.toPrecision(4)).toString();
const color=r=>{if(r==null)return '#ededed';const end=r<0?[49,93,167]:[179,48,70],v=Math.abs(r);return `rgb(${end.map(c=>Math.round(247+(c-247)*v)).join(',')})`;};
function heatmapSvg(){
 const size=96,labelWidth=Math.max(...result.x.map(f=>f.label.length))*7,left=Math.max(215,...result.y.map(f=>f.label.length*7+25)),top=Math.max(185,labelWidth*.72+85),w=Math.max(640,left+result.x.length*size+Math.max(50,labelWidth*.72)),h=top+result.y.length*72+100,mode=q('#corr-significance').value;
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="Pearson correlation heatmap" font-family="Arial,sans-serif"><rect width="100%" height="100%" fill="white"/><text x="20" y="27" font-size="18" font-weight="700">Pearson correlation · ${e(mode==='q'?'BH-adjusted p':'raw p (unadjusted)')}</text><text x="20" y="49" font-size="12">${e([...new Set(result.cells.flatMap(c=>c.points.map(p=>p.experiment)))].join(', '))}</text>`;
 result.x.forEach((f,i)=>{svg+=`<text transform="translate(${left+i*size+size/2},${top-12}) rotate(-45)" font-size="12" text-anchor="start">${e(f.label)}</text>`;});
 result.y.forEach((f,i)=>{svg+=`<text x="${left-12}" y="${top+i*72+39}" text-anchor="end" font-size="12">${e(f.label)}</text>`;});
 result.cells.forEach((c,i)=>{const x=left+(i%result.x.length)*size,y=top+Math.floor(i/result.x.length)*72;svg+=`<g role="button" tabindex="0" data-corr-cell="${i}" aria-label="${e(result.x[i%result.x.length].label+' / '+result.y[Math.floor(i/result.x.length)].label+': r '+number(c.r)+', '+mode+' '+number(c[mode])+', n '+c.n)}"><title>${e(c.reason||`r=${number(c.r)}; p=${number(c.p)}; BH p=${number(c.q)}; n=${c.n}`)}</title><rect x="${x}" y="${y}" width="${size}" height="72" fill="${color(c.r)}" stroke="white" stroke-width="2"/><text x="${x+size/2}" y="${y+31}" text-anchor="middle" fill="${Math.abs(c.r||0)>.65?'white':'#17191d'}" font-size="16" font-weight="700">${c.r==null?'NA':c.r.toFixed(2)}${stars(c[mode])}</text><text x="${x+size/2}" y="${y+51}" text-anchor="middle" fill="${Math.abs(c.r||0)>.65?'white':'#17191d'}" font-size="11">n=${c.n}</text></g>`;});
 svg+=`<text x="20" y="${h-55}" font-size="12">* &lt;0.05 · ** &lt;0.01 · *** &lt;0.001 · NA: unavailable · n: paired mice</text>`;
 for(let i=0;i<=100;i++)svg+=`<rect x="${20+i*2}" y="${h-38}" width="2.1" height="12" fill="${color(i/50-1)}"/>`;
 return svg+`<text x="20" y="${h-10}" font-size="11">−1</text><text x="116" y="${h-10}" font-size="11">0</text><text x="210" y="${h-10}" font-size="11">+1 r</text></svg>`;
}
function heatmapView(width){
 const mode=q('#corr-significance').value,total=result.x.length,labelWidth=width<600?105:145;
 const maxColumns=Math.max(1,Math.floor((width-labelWidth)/60)),perRow=Math.ceil(total/Math.ceil(total/maxColumns));
 let html=`<h4 class="corr-matrix-title">Pearson correlation · ${e(mode==='q'?'BH-adjusted p':'raw p (unadjusted)')}</h4>`;
 for(let start=0;start<total;start+=perRow){
  const columns=result.x.slice(start,start+perRow);
  html+=`<table class="corr-matrix" style="--corr-row-label:${labelWidth}px"><caption>${total>perRow?e(t('Subsets','Subset'))+' '+(start+1)+'–'+(start+columns.length)+' / '+total:''}</caption><colgroup><col style="width:${labelWidth}px">${columns.map(()=>'<col>').join('')}</colgroup><thead><tr><th scope="col">Y / X</th>${columns.map(f=>`<th scope="col">${e(f.label)}</th>`).join('')}</tr></thead><tbody>`;
  result.y.forEach((yf,row)=>{
   html+=`<tr><th scope="row">${e(yf.label)}</th>`;
   columns.forEach((xf,col)=>{const index=row*total+start+col,c=result.cells[index],label=`${xf.label} / ${yf.label}: r ${number(c.r)}, ${mode} ${number(c[mode])}, n ${c.n}`;
    html+=`<td><button type="button" data-corr-cell="${index}" aria-label="${e(label)}" title="${e(c.reason||label)}" style="background:${color(c.r)};color:${Math.abs(c.r||0)>.65?'white':'#17191d'}"><span class="corr-matrix-value">${c.r==null?'NA':c.r.toFixed(2)}</span><span class="corr-matrix-stars">${stars(c[mode])}</span><small>n=${c.n}</small></button></td>`;
   });html+='</tr>';
  });html+='</tbody></table>';
 }
 return html+`<div class="corr-matrix-legend"><p>* &lt;0.05 · ** &lt;0.01 · *** &lt;0.001 · NA: unavailable · n: paired mice</p><div class="corr-matrix-scale" aria-label="Pearson r: −1 to +1"><div></div><span>−1</span><span>0</span><span>+1 r</span></div></div>`;
}
function renderResult(){
 if(!result)return;const mode=q('#corr-significance').value,significant=result.cells.filter(c=>c.status==='ok'&&c[mode]<.05);
 q('#corr-state').textContent='';
 q('#corr-results').innerHTML=`<section id="corr-heatmap-card" class="corr-card"><div class="corr-actions"><h3>3 · Correlation Heatmap</h3><button id="corr-heat-svg">SVG</button><button id="corr-heat-png">PNG</button><button id="corr-results-csv">${t('Results CSV','결과 CSV')}</button></div><p>${result.selected_n} ${t('selected','선택')} · ${result.included_n} ${t('included','포함')} · ${result.tests} ${t('unique tests','고유 검정')} · ${significant.length} ${t('significant cells','유의한 셀')} (${mode}&lt;0.05)</p><p class="help">X: ${e(result.x[0].panel)} · ${e(result.x[0].organ)} · ${e(result.x[0].timepoint)} · ${e(result.x[0].statistic)}<br>Y: ${e(result.y[0].panel)} · ${e(result.y[0].organ)} · ${e(result.y[0].timepoint)} · ${e(result.y[0].statistic)}</p><div class="corr-plot-selection"><p id="corr-plot-selection-status" role="status" aria-live="polite"></p><button id="corr-view-plots">${t('View selected plots','선택한 산점도 보기')}</button><button id="corr-clear-plots">${t('Clear selection','선택 해제')}</button></div><div class="corr-heatmap" role="group" aria-label="Pearson correlation heatmap"></div><p class="help">${t('Raw p is unadjusted. BH adjustment covers all unique valid pairs in this heatmap. Selected experiments and diets are pooled; this is not adjusted for group differences.','원래 p값은 미보정이며 BH 보정은 이 히트맵의 모든 고유한 유효 조합에 적용합니다. 선택한 실험·식이를 합친 분석이며 그룹 차이를 보정하지 않습니다.')}</p>${result.unknown_strain_n?`<p>${result.unknown_strain_n} ${t('mice have unknown strain.','마우스의 strain이 미확인입니다.')}</p>`:''}<details><summary>${t('All results and exact p-values','전체 결과 및 정확한 p값')}</summary><div class="table-scroll">${table(['X','Y','n','r','p','BH p','Status'],result.cells.map((c,i)=>[`<button data-corr-cell="${i}">${e(result.x[i%result.x.length].label)}</button>`,e(result.y[Math.floor(i/result.x.length)].label),c.n,number(c.r),c.p==null?'—':String(c.p),c.q==null?'—':String(c.q),e(c.reason||'OK')]))}</div></details></section><section id="corr-scatter"></section>`;
 q('#corr-heat-svg').onclick=()=>download('correlation-heatmap.svg',heatmapSvg(),'image/svg+xml');q('#corr-heat-png').onclick=()=>png('correlation-heatmap',heatmapSvg());
 q('#corr-results-csv').onclick=()=>{const rows=result.cells.map(c=>({x:featureText(result.x.find(f=>f.key===c.x)),y:featureText(result.y.find(f=>f.key===c.y)),n:c.n,r:c.r,p:c.p,bh_adjusted_p:c.q,status:c.status,reason:c.reason||'',method:result.method,correction:result.correction,revision:result.revision,data_sha256:result.data_sha256}));download('correlation-results.csv',csv(rows,Object.keys(rows[0])),'text/csv');};
 q('#corr-results').onclick=ev=>{const cell=ev.target.closest('[data-corr-cell]');if(cell)togglePlot(Number(cell.dataset.corrCell));};
 q('#corr-view-plots').onclick=()=>q('#corr-scatter').scrollIntoView({block:'start'});
 q('#corr-clear-plots').onclick=()=>{selectedPlots=[];renderScatter();syncPlotSelection();};
 renderScatter();syncPlotSelection();scheduleFit();
}
function syncPlotSelection(message=''){
 view.querySelectorAll('[data-corr-cell]').forEach(button=>{const order=selectedPlots.indexOf(Number(button.dataset.corrCell));button.setAttribute('aria-pressed',String(order>=0));if(order>=0)button.dataset.selectionOrder=order+1;else delete button.dataset.selectionOrder;});
 const status=q('#corr-plot-selection-status');if(status)status.textContent=message||`${selectedPlots.length} / 3 · ${t('Select up to 3 cells. Select again to remove.','셀을 최대 3개 선택하세요. 다시 누르면 해제됩니다.')}`;
 for(const id of ['corr-view-plots','corr-clear-plots'])if(q('#'+id))q('#'+id).disabled=!selectedPlots.length;
}
function togglePlot(index){
 if(!Number.isInteger(index)||!result?.cells[index])return;
 if(selectedPlots.includes(index))selectedPlots=selectedPlots.filter(i=>i!==index);
 else if(selectedPlots.length<3)selectedPlots.push(index);
 else {syncPlotSelection(t('3 / 3 selected. Remove a selected cell before adding another.','3 / 3 선택됨. 다른 셀을 추가하려면 기존 선택을 해제하세요.'));return;}
 renderScatter();syncPlotSelection();
}

function scatterSvg(c,xf,yf,compact=false){
 const points=c.points,w=compact?600:900,L=compact?80:95,R=w-35,T=compact?85:100,B=compact?360:480,legendColumns=compact?2:3,legendY=B+75;
 const groups=[...new Set(points.map(p=>p.diet||p.experiment))].sort(),h=(compact?510:610)+Math.max(0,Math.ceil(groups.length/legendColumns)-2)*24;
 if(!points.length)return '';
 const extent=vs=>{let lo=Math.min(...vs),hi=Math.max(...vs),pad=(hi-lo||Math.max(Math.abs(lo),1))*.08;return [lo-pad,hi+pad];},[xmin,xmax]=extent(points.map(p=>p.x)),[ymin,ymax]=extent([...points.map(p=>p.y),...c.trend.flatMap(p=>[p.low,p.high])]),sx=v=>L+(v-xmin)/(xmax-xmin)*(R-L),sy=v=>B-(v-ymin)/(ymax-ymin)*(B-T);
 const palette=['#0072B2','#D55E00','#009E73','#8C56A3','#A66B00','#333333'];
 let s=`<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${e(xf.label+' versus '+yf.label)}" font-family="Arial,sans-serif"><rect width="100%" height="100%" fill="white"/><text x="${w/2}" y="26" text-anchor="middle" font-size="${Math.min(18,(w-80)/((xf.label.length+yf.label.length+3)*.6))}" font-weight="700">${e(xf.label)} × ${e(yf.label)}</text><text x="${w/2}" y="49" text-anchor="middle" font-size="13">Pearson r=${number(c.r)} · p=${number(c.p)} · BH p=${number(c.q)} · n=${c.n}</text>`;
 for(let i=0;i<=5;i++){const x=xmin+(xmax-xmin)*i/5,y=ymin+(ymax-ymin)*i/5;s+=`<path d="M${sx(x)} ${T}V${B}M${L} ${sy(y)}H${R}" stroke="#e9e9eb"/><text x="${sx(x)}" y="${B+23}" text-anchor="middle" font-size="12">${number(x)}</text><text x="${L-10}" y="${sy(y)+4}" text-anchor="end" font-size="12">${number(y)}</text>`;}
 if(c.trend.length){const path=ps=>ps.map((p,i)=>(i?'L':'M')+sx(p.x)+' '+sy(p.y)).join(' ');s+=`<path d="${path(c.trend.map(p=>({x:p.x,y:p.low})))} ${path(c.trend.slice().reverse().map(p=>({x:p.x,y:p.high}))).replace('M','L')}Z" fill="#526981" opacity=".15"/><path d="${path(c.trend)}" stroke="#344b65" stroke-width="2.5" fill="none"/>`;}
 const mark=(x,y,i,extra='')=>{const fill=palette[i%palette.length];if(i%3===1)return `<rect x="${x-4.5}" y="${y-4.5}" width="9" height="9" fill="${fill}" stroke="white" ${extra}/>`;if(i%3===2)return `<path d="M${x} ${y-6}L${x+5.5} ${y+4.5}H${x-5.5}Z" fill="${fill}" stroke="white" ${extra}/>`;return `<circle cx="${x}" cy="${y}" r="5" fill="${fill}" stroke="white" ${extra}/>`;};
 points.forEach((p,i)=>{s+=`<g role="button" tabindex="0" data-corr-point="${i}" aria-label="Mouse ${e(p.mouse_id)}, X ${p.x}, Y ${p.y}"><title>Mouse ${e(p.mouse_id)} · ${e(p.experiment)} · ${e(p.diet)} · ${e(p.strain||'Unknown strain')} · X=${p.x} · Y=${p.y}</title>${mark(sx(p.x),sy(p.y),groups.indexOf(p.diet||p.experiment))}</g>`;});
 s+=`<path d="M${L} ${T}V${B}H${R}" fill="none" stroke="#222"/><text x="${(L+R)/2}" y="${B+48}" text-anchor="middle" font-size="14">${e(xf.label)} (${e(xf.unit||'unit unspecified')})</text><text transform="translate(20 ${(T+B)/2}) rotate(-90)" text-anchor="middle" font-size="14">${e(yf.label)} (${e(yf.unit||'unit unspecified')})</text>`;
 groups.forEach((g,i)=>{const x=(compact?60:100)+(i%legendColumns)*260,y=legendY+Math.floor(i/legendColumns)*24;s+=mark(x,y,i)+`<text x="${x+12}" y="${y+4}" font-size="12">${e(g)}</text>`;});
 return s+`<text x="85" y="${h-10}" font-size="11">OLS trend · shaded band: 95% CI of mean response · original units</text></svg>`;
}
function renderScatter(){
 const root=q('#corr-scatter');if(!root)return;
 root.innerHTML=selectedPlots.length?`<div class="corr-scatter-grid"></div>`:`<div class="corr-card"><p>${t('Select up to 3 heatmap cells to compare their correlation plots.','히트맵 셀을 최대 3개 선택해 산점도를 비교하세요.')}</p></div>`;
 selectedPlots.forEach((index,order)=>{
  const c=result.cells[index],xf=result.x.find(f=>f.key===c.x),yf=result.y.find(f=>f.key===c.y),s=scatterSvg(c,xf,yf),mode=q('#corr-significance').value,card=document.createElement('article');card.className='corr-card';card.dataset.plotCell=index;
  card.innerHTML=`<div class="corr-actions"><h3>${order+1} · ${c[mode]!=null&&c[mode]<.05?'Significant Correlations Plot':t('Correlation plot','상관관계 산점도')}</h3><button data-plot-remove aria-label="${e(t('Remove plot','산점도 제거')+' '+(order+1))}">${t('Remove','제거')}</button></div><p>${e(featureText(xf))}<br>${e(featureText(yf))}</p><div class="corr-actions"><button data-plot-svg ${s?'':'disabled'}>SVG</button><button data-plot-png ${s?'':'disabled'}>PNG</button><button data-plot-csv>${t('Paired mice CSV','마우스별 CSV')}</button></div>${c.reason?`<p>${e(c.reason)}</p>`:''}<div class="corr-scatter-svg">${scatterSvg(c,xf,yf,selectedPlots.length>1)}</div><p class="corr-point-info" role="status">${t('Select a point to identify the mouse.','점을 선택하면 해당 마우스 정보를 확인할 수 있습니다.')}</p><details><summary>${t('Paired mice and omitted samples','사용된 마우스와 제외된 샘플')} (${c.n} / ${result.included_n})</summary><div class="table-scroll">${table(['Mouse','Experiment','Diet','Strain','X','Y'],c.points.map(p=>[e(p.mouse_id),e(p.experiment),e(p.diet),e(p.strain||'Unknown'),p.x,p.y]))}${table(['Mouse','Omitted reason'],c.omitted.map(p=>[e(p.mouse_id),e(p.reason)]))}</div></details>`;
  root.querySelector('.corr-scatter-grid').append(card);
  card.querySelector('[data-plot-remove]').onclick=()=>{togglePlot(index);q('#corr-view-plots').focus({preventScroll:true});};
  card.querySelector('[data-plot-svg]').onclick=()=>download(`correlation-plot-${index+1}.svg`,s,'image/svg+xml');card.querySelector('[data-plot-png]').onclick=()=>png(`correlation-plot-${index+1}`,s);card.querySelector('[data-plot-csv]').onclick=()=>{const rows=c.points.map(p=>({...p,x_label:featureText(xf),y_label:featureText(yf),revision:result.revision}));if(rows.length)download(`correlation-paired-mice-${index+1}.csv`,csv(rows,Object.keys(rows[0])),'text/csv');};
  const show=el=>{const p=c.points[Number(el.dataset.corrPoint)];card.querySelector('.corr-point-info').textContent=`Mouse ${p.mouse_id} · ${p.experiment} · ${p.diet} · ${p.strain||t('Unknown strain','Strain 미확인')} · X=${p.x} · Y=${p.y}`;scheduleFit();};
  card.onclick=ev=>{const point=ev.target.closest('[data-corr-point]');if(point)show(point);};card.onkeydown=ev=>{if(ev.target.matches('[data-corr-point]')&&['Enter',' '].includes(ev.key)){ev.preventDefault();show(ev.target);}};
 });scheduleFit();
}

function png(name,svg){const img=new Image(),url=URL.createObjectURL(new Blob([svg],{type:'image/svg+xml'}));img.onload=()=>{const c=document.createElement('canvas'),scale=Math.min(2,8192/Math.max(img.width,img.height));c.width=img.width*scale;c.height=img.height*scale;c.getContext('2d').drawImage(img,0,0,c.width,c.height);c.toBlob(blob=>{if(blob)download(name+'.png',blob,'image/png');URL.revokeObjectURL(url);},'image/png');};img.onerror=()=>{URL.revokeObjectURL(url);q('#corr-state').textContent=t('PNG export failed; use SVG.','PNG 내보내기에 실패했습니다. SVG를 사용하세요.');};img.src=url;}
async function load(refresh=false){
 if(guest){view.innerHTML=`<p>${t('Sign in to analyze your saved research data.','저장된 연구 데이터를 분석하려면 로그인하세요.')}</p>`;return;}
 const request=++generation;view.innerHTML=`<p role="status">${t('Loading correlation dataset…','상관분석 데이터셋 불러오는 중…')}</p>`;
 try{catalog=await api('/correlation/catalog');if(request!==generation)return;const allowed=new Set(catalog.mice.filter(m=>!m.excluded).map(m=>m.mouse_id));selected=new Set([...selected].filter(id=>allowed.has(id)));result=null;selectedPlots=[];step=1;shell();}catch(error){if(request===generation)view.innerHTML=`<p role="alert">${e(error.message)}</p><button id="corr-retry">${t('Try again','다시 시도')}</button>`;q('#corr-retry')?.addEventListener('click',()=>load(true));}
}
tab.onclick=()=>{document.dispatchEvent(new Event('correlation-opened'));graph.classList.remove('infection-mode');q('#infection-view').hidden=true;q('#survival-open').setAttribute('aria-pressed','false');graph.classList.add('correlation-mode');view.hidden=false;tab.setAttribute('aria-pressed','true');graph.querySelectorAll('[data-study]').forEach(b=>b.setAttribute('aria-pressed','false'));if(!catalog)load();};
function leave(){graph.classList.remove('correlation-mode');view.hidden=true;tab.setAttribute('aria-pressed','false');}
graph.querySelectorAll('[data-study],#survival-open').forEach(b=>b.addEventListener('click',leave));
document.addEventListener('workspace-session-ready',()=>{generation++;catalog=null;selected=new Set();axes={x:[],y:[]};result=null;selectedPlots=[];ack='';selectedOnly=false;treeOpen.clear();step=1;leave();});
document.addEventListener('languagechange',()=>{if(catalog&&!view.hidden){const oldStep=step,old={x:[...axes.x],y:[...axes.y]},oldResult=result,oldPlots=[...selectedPlots],search=q('#corr-search').value,controls={};view.querySelectorAll('select').forEach(el=>controls[el.id]=el.value);shell();q('#corr-search').value=search;renderTree();for(const a of ['x','y']){for(const name of ['panel','organ','stat','time','rep']){q(`#corr-${a}-${name}`).value=controls[`corr-${a}-${name}`];axisControls(a,name);}axes[a]=old[a];q(`#corr-${a}-features`).querySelectorAll('[data-feature]').forEach(box=>box.checked=old[a].includes(box.dataset.feature));q(`#corr-${a}-count`).textContent=old[a].length;}q('#corr-significance').value=controls['corr-significance'];result=oldResult;selectedPlots=oldPlots;renderResult();setStep(oldStep);}});
})();
