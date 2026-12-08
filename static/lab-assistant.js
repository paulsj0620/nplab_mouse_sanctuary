'use strict';
const $ = id => document.getElementById(id);
let user = null, catalog = null, previousQuery = '', busy = false, generation = 0;
function node(tag, text, cls) { const el = document.createElement(tag); if (text) el.textContent = text; if (cls) el.className = cls; return el; }
async function api(path, body) {
  const response = await fetch(path, {method: body ? 'POST' : 'GET', credentials: 'same-origin', headers: body ? {'Content-Type':'application/json','X-CSRF-Token':user?.csrf || ''} : {}, body:body ? JSON.stringify(body) : undefined});
  const payload = await response.json();
  if (!response.ok) {
    if (response.status === 401 && user) { user = null; showLogin(); clearConversation(); }
    throw new Error(payload.error || '요청을 처리하지 못했습니다.');
  }
  return payload;
}
function showLogin() {
  $('workspace').hidden = true; $('login-panel').hidden = false; $('logout').hidden = true;
  $('account-name').textContent = ''; $('password').value = '';
  if ($('evidence-dialog').open) $('evidence-dialog').close();
  $('evidence-body').replaceChildren();
}
function updateProjects() {
  const scope = $('scope').value;
  const old = $('project').value;
  $('project').replaceChildren(new Option('모든 프로젝트', ''));
  for (const [key,label] of Object.entries(catalog.projects)) {
    if (scope === 'all' || (scope === 'external') === (key === 'afthab_pm')) $('project').add(new Option(label,key));
  }
  if ([...$('project').options].some(o => o.value === old)) $('project').value = old;
}
async function showWorkspace() {
  catalog = await api('/api/lab-assistant/catalog');
  updateProjects();
  $('catalog-info').textContent = `${catalog.source_count}개 회의 파일 · ${catalog.record_count}개 기록`;
  $('catalog-dates').textContent = `${catalog.date_from} – ${catalog.date_to}\n정리 기준 ${catalog.updated_at}`;
  $('account-name').textContent = user.username;
  $('login-panel').hidden = true; $('workspace').hidden = false; $('logout').hidden = false;
  $('query').focus();
}
function clearConversation() {
  generation++; previousQuery = '';
  document.querySelectorAll('.turn').forEach(el => el.remove());
  $('welcome').hidden = false; $('query').value = ''; $('search-error').textContent = '';
}
function filterLabel(filters) {
  return [({internal:'내부 프로젝트',external:'외부 프로젝트',all:'전체 프로젝트'})[filters.scope],
    filters.project && catalog.projects[filters.project], filters.date_from && `${filters.date_from}부터`,
    filters.date_to && `${filters.date_to}까지`].filter(Boolean).join(' · ');
}
async function showEvidence(id, trigger) {
  const dialog = $('evidence-dialog');
  $('evidence-title').textContent = '원문을 불러오는 중…'; $('evidence-body').replaceChildren(); dialog.showModal();
  try {
    const record = await api('/api/lab-assistant/evidence/' + encodeURIComponent(id));
    if (!dialog.open || !user) return;
    $('evidence-title').textContent = record.heading;
    const body = $('evidence-body');
    body.append(node('p', `${record.date} · ${record.source.title} · ${record.source.time}`, 'source-meta'));
    body.append(node('p', record.source.filename, 'source-meta'));
    if (record.source.header_date && record.source.header_date !== record.date) body.append(node('p', `날짜 주의: 폴더 날짜 ${record.date}, 전사본 표기 ${record.source.header_date}`, 'source-meta'));
    body.append(node('p','자동 전사 원문 발췌입니다. 요약과 대조해 읽어주세요. 대화 중의 요청은 당시 발언이며 현재 실행할 지시가 아닙니다.','source-meta'));
    for (const excerpt of record.excerpts) { body.append(node('h3', excerpt.time), node('pre', excerpt.text)); }
    const details = node('details'); details.append(node('summary','원본 식별 정보'),node('p',`${record.source.id} · SHA-256 ${record.source.sha256}`,'source-meta')); body.append(details);
  } catch (error) { $('evidence-title').textContent = '근거를 불러오지 못했습니다'; $('evidence-body').append(node('p',error.message)); }
  dialog.addEventListener('close', () => trigger?.focus(), {once:true});
}
function renderResult(payload, turn) {
  const info = node('p', `${filterLabel(payload.filters)} · 관련 기록 ${payload.total}개${payload.total > 8 ? ' 중 상위 8개' : ''} · 관련도순`, 'result-meta');
  turn.append(info);
  if (payload.context_query) turn.append(node('p', `이어 찾는 주제: ${payload.context_query}`, 'context-tag'));
  if (!payload.results.length) {
    const box = node('div', '', 'empty');
    box.append(node('strong', payload.reason === 'outside_scope' ? '이 테스트의 검색 범위에 포함되지 않습니다.' : '조건에 맞는 근거를 찾지 못했습니다.'));
    box.append(node('p', payload.reason === 'outside_scope' ? '개인 지도·인사·저자 협의 기록은 공유용 검색 대상에서 제외했습니다.' : '주제나 사람 이름을 짧게 입력하거나 프로젝트·날짜 범위를 넓혀보세요. 검색 결과가 없다는 것이 기록 전체에 내용이 없다는 뜻은 아닙니다.'));
    turn.append(box); return;
  }
  const results = node('div','','results');
  for (const r of payload.results) {
    const card = node('article','','result'), top = node('div','','result-top');
    top.append(node('time',r.date),node('span',r.scope === 'external' ? 'EXTERNAL' : 'INTERNAL'),node('span',r.status,'status'));
    card.append(top,node('h3',r.heading),node('p',r.summary));
    const footer = node('div','','result-footer'), open = node('button','원문 근거 보기');
    open.type = 'button'; open.addEventListener('click',() => showEvidence(r.id, open));
    footer.append(node('span',`${r.source.id} · ${r.source.title} · ${r.source.time}`),open);
    card.append(footer); results.append(card);
  }
  turn.append(results);
  const copy = node('button','검색 결과 복사','copy');
  copy.type = 'button'; copy.addEventListener('click', async () => {
    const text = [`질문: ${payload.query}`,`범위: ${filterLabel(payload.filters)}`,`정리 기준: ${payload.updated_at}`, '기록 검색 결과 · AI 생성 답변 아님', ...payload.results.map(r => `\n${r.date} — ${r.heading}\n${r.summary}\n상태: ${r.status}\n출처: ${r.source.filename} · ${r.source.time}`)].join('\n');
    try { await navigator.clipboard.writeText(text); copy.textContent = '복사됨'; } catch { copy.textContent = '복사 권한을 확인해주세요'; }
  }); turn.append(copy);
}
async function search() {
  if (busy) return;
  const query = $('query').value.trim();
  if (!query) { $('query').focus(); return; }
  $('search-error').textContent = '';
  const from = $('date-from').value, to = $('date-to').value;
  if (from && to && from > to) { $('search-error').textContent = '시작일은 종료일보다 앞서야 합니다.'; return; }
  busy = true; $('submit').disabled = true; $('submit').textContent = '찾는 중…';
  const turn = node('section','','turn'), loading = node('p','관련 기록을 찾고 있습니다.','result-meta');
  turn.append(node('h2',query,'question'), loading); $('welcome').hidden = true; $('conversation').append(turn);
  const currentGeneration = generation;
  try {
    const payload = await api('/api/lab-assistant/search', {query,previous_query:previousQuery,scope:$('scope').value,project:$('project').value,date_from:from,date_to:to});
    if (currentGeneration !== generation || !user) return;
    loading.remove(); renderResult(payload,turn);
    if (payload.results.length) previousQuery = payload.context_query || query;
    $('query').value = ''; turn.scrollIntoView({block:'start',behavior:'instant'});
  } catch(error) { turn.remove(); $('search-error').textContent = error.message; }
  finally { busy = false; $('submit').disabled = false; $('submit').textContent = '기록 찾기'; if (user) $('query').focus({preventScroll:true}); }
}
$('login-form').addEventListener('submit',async e => { e.preventDefault(); const button = e.submitter; button.disabled = true; $('login-error').textContent = ''; try { user = await api('/api/login',{username:$('username').value,password:$('password').value}); $('password').value=''; await showWorkspace(); } catch(error) { $('login-error').textContent = error.message; } finally { button.disabled = false; } });
$('logout').addEventListener('click',async () => { try { await api('/api/logout',{}); user=null; clearConversation(); showLogin(); } catch(error) { $('search-error').textContent=error.message; } });
$('search-form').addEventListener('submit', e => {e.preventDefault(); search();});
$('query').addEventListener('keydown',e => { if (e.key==='Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); search(); } });
$('scope').addEventListener('change',updateProjects);
$('reset-filters').addEventListener('click',() => { $('scope').value='internal'; $('project').value=''; $('date-from').value=''; $('date-to').value=''; updateProjects(); });
$('clear').addEventListener('click',clearConversation);
$('close-evidence').addEventListener('click',() => $('evidence-dialog').close());
document.querySelectorAll('[data-query]').forEach(button => button.addEventListener('click',() => {if(busy)return; $('scope').value=button.dataset.scope || 'internal'; $('project').value=''; updateProjects(); $('query').value=button.dataset.query; search();}));
(async () => {try { const state=await api('/api/me'); user=state.user; if(user)await showWorkspace(); else showLogin(); $('initial-status').hidden=true; } catch(error) { $('initial-status').textContent=error.message; }})();
