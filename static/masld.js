/* Original values stay separate from translated UI labels. No preview writes observations. */
(() => {
 'use strict';
 const root=document.querySelector('#masld-panel');
 const lang=()=>document.documentElement.lang==='ko';
 const t=(en,ko)=>lang()?ko:en;
 const label=(en,ko)=>`<span data-masld-en="${esc(en)}" data-masld-ko="${esc(ko)}">${esc(t(en,ko))}</span>`;
 root.innerHTML=`<div class="upload-panel"><label>${label('Choose experiment workbooks (up to 10 XLSX files, 10 MB each)','실험 엑셀 선택 (XLSX 최대 10개, 파일당 10 MB)')}<span class="localized-file-control"><input id="masld-files" type="file" accept=".xlsx" multiple aria-describedby="masld-message"><span class="file-control-action" aria-hidden="true">${label('Choose files','파일 선택')}</span><span id="masld-file-names" class="file-control-status" aria-hidden="true"></span></span></label><p class="help">${label('Use the current mouse roster. Unknown IDs and ambiguous values are held for review.','현재 마우스 명단에 연결합니다. 미등록 ID와 해석이 불명확한 값은 검토 대상으로 보류합니다.')}</p><div class="masld-actions"><button id="masld-preview">${label('Analyze & preview','분석 및 미리보기')}</button><button id="masld-export" disabled>${label('Download full review (JSON)','전체 검토 결과 다운로드 (JSON)')}</button></div><p id="masld-message" role="status" aria-live="polite"></p></div>
 <div id="masld-results" hidden><div id="masld-summary" class="masld-summary"></div>
 <details id="masld-coverage"><summary>${label('Source coverage and extraction issues','원본 처리 범위 및 추출 문제')}</summary><p class="help">${label('Unmapped numeric cells may include IDs, dates and headers as well as unrecognized measurements. These counts do not mean every cell is a missing result. All sheets remain in the original file.','미매핑 숫자 셀에는 ID·날짜·헤더와 인식하지 못한 측정값이 포함될 수 있습니다. 모두 누락된 측정값이라는 의미는 아닙니다. 모든 시트는 원본 파일에 보존됩니다.')}</p><div id="masld-coverage-table" class="table-scroll"></div><div id="masld-issues" class="table-scroll"></div></details>
 <div class="masld-filters"><label>${label('Status','상태')}<select id="masld-filter"></select></label><label>${label('Search ID, metric, file or reason','ID·측정 항목·파일·사유 검색')}<input id="masld-search" type="search"></label></div>
 <div id="masld-table" class="table-scroll"></div><div class="paging"><button id="masld-prev">${label('Previous','이전')}</button><span id="masld-page" aria-live="polite"></span><button id="masld-next">${label('Next','다음')}</button></div>
 <div class="masld-save"><p id="masld-save-summary"></p><label class="inline"><input type="checkbox" id="masld-ack">${label('I reviewed held items and source coverage. Save only validated new observations; skip duplicates and keep unresolved items out of the database.','보류 항목과 원본 처리 범위를 확인했습니다. 검증된 신규 관측값만 저장하고, 중복 및 미해결 항목은 저장하지 않습니다.')}</label><label>${label('Import reason','가져오기 사유')}<input id="masld-reason" maxlength="2000"></label><button id="masld-save" class="primary" disabled>${label('Save validated new observations','검증된 신규 관측값 저장')}</button><p class="help">${label('Blank source values remain missing, never zero. Existing values and mouse metadata are preserved. To retry held items, correct the source or register the ID through META Data, then upload again.','빈 값은 0이 아닌 결측으로 저장합니다. 기존 값과 마우스 정보는 보존합니다. 보류 항목은 원본을 수정하거나 META Data에서 ID를 등록한 뒤 다시 업로드하여 검토할 수 있습니다.')}</p></div></div>`;
 const el=id=>root.querySelector('#masld-'+id);
 let report=null,ids=[],page=0,uploaded=new Map(),working=false,committed=false;
 const statuses=()=>({all:t('All observations','전체'),ready:t('New value','신규 값'),missing:t('New missing value','신규 결측'),duplicate:t('Identical duplicate · skip','동일 중복 · 건너뜀'),conflict:t('Conflict · held','충돌 · 보류'),review:t('Needs review · held','확인 필요 · 보류')});
 const reasonLabels={
  ANNOTATED_MOUSE_ID_REQUIRES_REVIEW:['Mouse ID includes a tissue/condition annotation; confirm its meaning','마우스 ID에 조직·상태 주석이 포함됨 — 의미 확인 필요'],
  SOURCE_ID_COLOR_ANNOTATION:['Mouse ID has a source color annotation','마우스 ID 셀의 색상 주석 확인 필요'],
  SOURCE_ID_FORMULA_REQUIRES_REVIEW:['Mouse ID is a formula; confirm its identity','마우스 ID 수식 확인 필요'],
  ID_NOT_IN_ROSTER_OR_AMBIGUOUS:['Unknown or ambiguous mouse ID','미등록 또는 불명확한 마우스 ID'],
  SOURCE_FORMULA_REQUIRES_REVIEW:['Formula / cached result requires review','수식 및 저장된 계산값 확인 필요'],
  SOURCE_COLOR_ANNOTATION:['Source color annotation','원본 색상 주석'],
  COUNT_UNIT_REQUIRES_REVIEW:['Confirm Count definition and unit','Count 정의와 단위 확인 필요'],
  DATABASE_VALUE_CONFLICT:['Different value already stored','기존 저장 값과 다름'],
  CONFLICTING_OBSERVATIONS:['Conflicting source observations','원본 관측값 간 충돌'],
  BATCH_VALUE_CONFLICT:['Conflicting values in this batch','선택 파일 내 값 충돌'],
  UNIT_UNSPECIFIED:['Unit not specified','단위 미지정'],
  SOURCE_EXPERIMENT_MISMATCH:['Source experiment differs from roster','원본 실험과 마우스 명단 불일치'],
  GLUCOSE_UNIT_UNSPECIFIED:['Glucose unit not specified','혈당 단위 미지정'],
  DATE_YEAR_UNSPECIFIED:['Date has no year','날짜의 연도 미지정'],
  MISSING_MOUSE_ID:['Measurement row has no mouse ID','측정 행에 마우스 ID 없음'],
  DATE_TIMELINE_REQUIRES_REVIEW:['Weight timeline contains contradictory dates','체중 측정 날짜 간 모순 확인 필요'],
  DATE_ORDER_OR_YEAR_REQUIRES_REVIEW:['Date order or year requires review','날짜 순서 또는 연도 확인 필요']
 };
 const reasons=r=>r.reasons.map(k=>reasonLabels[k]?t(...reasonLabels[k]):k).join('; ');
 function updateSave(){el('save').disabled=working||committed||!report?.summary.saveable||!el('ack').checked||!el('reason').value.trim();}
 function setWorking(value){working=value;busy=value;for(const id of ['files','preview','ack','reason','filter','search'])el(id).disabled=value;el('export').disabled=value||!report;updateSave();}
 function reset(){report=null;ids=[];page=0;committed=false;el('results').hidden=true;el('ack').checked=false;el('export').disabled=true;updateSave();}
 function refresh(){
  for(const node of root.querySelectorAll('[data-masld-en]'))node.textContent=lang()?node.dataset.masldKo:node.dataset.masldEn;
  const names=[...el('files').files].map(f=>f.name).join(', ')||t('No files selected','선택된 파일 없음');el('file-names').textContent=names;el('file-names').title=names;
  if(report&&!working&&!committed&&report.review_token)el('message').textContent=t('Preview ready. No measurements or mouse metadata have been saved.','미리보기 완료. 측정값과 마우스 정보는 저장하지 않았습니다.');
  const selected=el('filter').value||'all';el('filter').innerHTML=Object.entries(statuses()).map(([k,v])=>`<option value="${k}">${esc(v)}</option>`).join('');el('filter').value=selected;
  if(report)render();
 }
 function render(){
  el('results').hidden=false;
  const s=report.summary,labels=statuses();
  el('summary').innerHTML=['ready','missing','duplicate','conflict','review'].map(k=>`<div><span>${esc(labels[k])}</span><strong>${s[k]}</strong></div>`).join('');
  el('save-summary').textContent=t(`${s.saveable} new observations can be saved. ${s.review+s.conflict} held; ${s.duplicate} duplicates skipped. ${s.exact_duplicates_merged} identical source observations merged.`,`${s.saveable}개 신규 관측값 저장 가능 · ${s.review+s.conflict}개 보류 · ${s.duplicate}개 기존/동일 중복 제외 · 원본 동일 관측값 ${s.exact_duplicates_merged}개 통합`);
  el('coverage-table').innerHTML=table([t('File','파일'),t('Sheet','시트'),t('Nonempty cells','값 있는 셀'),t('Extracted observations','추출 관측값'),t('Unmapped numeric cells','미매핑 숫자 셀')],report.coverage.map(x=>[esc(x.source_file),esc(x.sheet),x.nonempty_cells,x.observations,x.unmapped_numeric_count||0]));
  el('issues').innerHTML=report.issues.length?table([t('Issue','문제'),t('Source','출처'),t('Details','상세'),t('Next step','확인할 사항')],report.issues.map(x=>[esc(reasonLabels[x.code]?t(...reasonLabels[x.code]):x.code),esc([x.source_file,x.sheet,x.cell].filter(Boolean).join(' · ')),esc(x.detail),esc(x.action)])):'<p>'+t('No extraction issues.','추출 문제 없음.')+'</p>';
  renderRows();updateSave();
 }
 function renderRows(){
  if(!report)return;
  const query=el('search').value.trim().toLowerCase(),filter=el('filter').value;
  const rows=report.records.filter(r=>(filter==='all'||r.status===filter)&&(!query||[r.mouse_id,r.raw_id,r.metric,r.source_file,r.source_sheet,r.source_cell,reasons(r)].join(' ').toLowerCase().includes(query)));
  const pages=Math.max(1,Math.ceil(rows.length/100));page=Math.min(page,pages-1);
  el('table').innerHTML=table([t('Status','상태'),'Mouse ID',t('Metric / unit','항목 / 단위'),t('Timepoint','시점'),t('Incoming','가져올 값'),t('Existing','기존 값'),t('Source / details','출처 / 상세')],rows.slice(page*100,page*100+100).map(r=>[
   `<span class="masld-status masld-${r.status}">${esc(statuses()[r.status])}</span>`,(r.source_id_annotation?esc(r.candidate_mouse_id||r.normalized_source_id||'—')+'<br><small>'+esc(t('Annotation: ','주석: ')+r.source_id_annotation)+'<br>'+esc((r.mouse_condition_note?t('Mouse condition note','마우스 상태 메모'):t('Identity / sample review required','개체·샘플 확인 필요')))+'</small>':esc(r.mouse_id||r.raw_id||'—')),esc([r.organ,r.panel,r.metric,r.unit].filter(Boolean).join(' · ')),esc(r.timepoint),r.value===null?esc(t('Missing','결측')):esc(r.value),r.existing_id===null?'—':r.existing_value===null?esc(t('Missing','결측')):esc(r.existing_value),
   `<details><summary>${esc(r.source_file+' · '+r.source_sheet+'!'+r.source_cell)}</summary><p>${esc(reasons(r)||r.missing_reason||t('Validated','검증 완료'))}</p>${r.gate?'<p>'+esc(r.gate)+'</p>':''}<pre>${esc(JSON.stringify({raw_id:r.raw_id,normalized_source_id:r.normalized_source_id,candidate_mouse_id:r.candidate_mouse_id,source_id_annotation:r.source_id_annotation,source_id_cell:r.source_id_cell,mouse_condition_note:r.mouse_condition_note,raw_value:r.raw_value,formula:r.source_formula,number_format:r.source_format,scale_factor:r.scale_factor,sources:r.sources},null,2))}</pre></details>`
  ]));
  if(!rows.length)el('table').textContent=t('No observations match this filter. Check source coverage for unrecognized tables.','조건에 맞는 관측값이 없습니다. 인식되지 않은 표는 원본 처리 범위에서 확인하세요.');
  el('page').textContent=t(`${rows.length} observations · page ${page+1} / ${pages}`,`${rows.length}개 관측값 · ${page+1} / ${pages} 페이지`);
  el('prev').disabled=page===0;el('next').disabled=page+1===pages;
 }
 el('files').onchange=()=>{reset();uploaded.clear();refresh();el('message').textContent=t('Files selected. Analyze to compare against the current database.','파일을 선택했습니다. 분석하면 현재 DB와 비교합니다.');};
 el('preview').onclick=async()=>{
  if(busy||working)return;
  const files=[...el('files').files];reset();
  try{
   if(!files.length||files.length>10)throw Error(t('Select 1–10 experiment workbooks.','실험 엑셀 1~10개를 선택하세요.'));
   if(files.some(f=>!/^Exp\s*\d+\.xlsx$/i.test(f.name)))throw Error(t('Use filenames such as Exp 9.xlsx.','Exp 9.xlsx 형식의 파일명을 사용하세요.'));
   if(files.some(f=>f.size>10*1024*1024)||files.reduce((n,f)=>n+f.size,0)>20*1024*1024)throw Error(t('Maximum 10 MB per file and 20 MB per batch.','파일당 최대 10 MB, 한 번에 총 20 MB까지 가능합니다.'));
   setWorking(true);
   for(const [i,file] of files.entries()){
    el('message').textContent=t(`Reading ${i+1}/${files.length}: ${file.name}`,`${i+1}/${files.length} 읽는 중: ${file.name}`);
    const key=[file.name,file.size,file.lastModified].join('|');
    if(!uploaded.has(key)){
     const bytes=new Uint8Array(await file.arrayBuffer());let binary='';
     for(let i=0;i<bytes.length;i+=32768)binary+=String.fromCharCode(...bytes.subarray(i,i+32768));
     const result=await api('/upload','POST',{filename:file.name,content:btoa(binary),kind:'masld'});uploaded.set(key,result.upload_id);
    }
    ids.push(uploaded.get(key));
   }
   el('message').textContent=t('Extracting and comparing observations…','관측값을 추출하고 기존 데이터와 비교 중…');
   const job=await api('/masld/review-jobs','POST',{upload_ids:ids});
   for(;;){
    await new Promise(resolve=>setTimeout(resolve,1500));
    const state=await api('/masld/review-jobs/'+encodeURIComponent(job.job_id));
    if(state.status==='failed')throw Error(state.error);
    if(state.status==='done')break;
   }
   report=await api('/masld/review-jobs/'+encodeURIComponent(job.job_id)+'/result');render();
   el('message').textContent=t('Preview ready. No measurements or mouse metadata have been saved.','미리보기 완료. 측정값과 마우스 정보는 저장하지 않았습니다.');
  }catch(error){reset();el('message').textContent=error.message;}finally{setWorking(false);}
 };
 el('save').onclick=async()=>{
  if(busy||working||el('save').disabled)return;
  try{
   setWorking(true);
   const result=await api('/masld/import','POST',{upload_ids:ids,review_token:report.review_token,reason:el('reason').value,acknowledge_held:el('ack').checked});
   committed=true;uploaded.clear();report.review_token=null;
   el('message').textContent=t(`Saved ${result.measurements} observations. ${result.held} held; existing data preserved.`,`${result.measurements}개 관측값을 저장했습니다. ${result.held}개 보류, 기존 데이터 보존.`);
   if(example)switchExample(false);await sync(true);
  }catch(error){if(!committed){report.review_token=null;report.summary.saveable=0;el('ack').checked=false;}el('message').textContent=error.message;}finally{setWorking(false);}
 };
 el('export').onclick=()=>{if(report)download('masld-import-review.json',JSON.stringify({...report,review_token:undefined},null,2),'application/json');};
 for(const id of ['ack','reason'])el(id).addEventListener('input',updateSave);
 for(const id of ['filter','search'])el(id).addEventListener('input',()=>{page=0;renderRows();});
 el('prev').onclick=()=>{page--;renderRows();};el('next').onclick=()=>{page++;renderRows();};
 document.addEventListener('languagechange',refresh);window.MasldImport={refresh};refresh();
})();
