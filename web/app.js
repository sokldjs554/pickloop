/* PickLoop operator console. All displayed execution values come from recorded runs or the local API. */
(function () {
  'use strict';
  const FAULTS = {normal:'정상 작업',suction_once:'일시적 흡착 공급 중단',suction_permanent:'흡착 실패 · 지속',occlusion:'시야 가림',depth_missing:'깊이 누락',calibration_error:'보정 오차',communication_delay:'통신 지연',drop:'낙하·강제 분리',path_blocked:'경로 차단',unknown:'미등록 품목',stale_observation:'관측 만료',connection_loss:'통신 연결 상실'};
  const POLICIES = {baseline:'1회 시도',naive:'단순 재시도 (최대 3회)',reobserve:'재관측만 (최대 3회)',recovery:'재관측·재계획 (최대 3회)'};
  const STATES = {OBSERVE:'관측',PLAN:'계획',APPROACH:'접근',SEAL:'흡착',LIFT:'들어 올림',TRANSPORT:'운반',PLACE:'배치 접근',RELEASE:'해제',VERIFY:'배치 검증'};
  const STATE_LABELS={...STATES,RECOVERY:'복구 절차',QUEUED:'대기',RUNNING:'실행 중',COMPLETED:'완료',HELD:'보류',CANCELLED:'취소',HOLD_RECOVERY_REQUIRED:'복구 확인 필요'};
  const CODES={STATE_ENTER:'단계 시작',STATE_OK:'단계 완료',STATE_FAILED:'단계 실패',RUN_START:'실행 시작',PERCEPTION:'대상 재인식',TARGET_REUSED:'이전 목표 재사용',PLAN_READY:'경로 계획 완료',DEVICE_ACK:'장치 명령 확인',SEAL_MEASURED:'흡착 상태 측정',LIFT_CONFIRMED:'들어 올림 확인',PLACEMENT_VERIFIED:'배치 검증 완료',RECOVERY_BEGIN:'복구 절차 시작',RECOVERY_END:'복구 절차 완료',RECOVERY_OUTPUT_POLICY:'복구 출력 정책 확인',RETRY_BEGIN:'재시도 시작',RETRY_START:'재시도 시작',RETRY_EXHAUSTED:'재시도 횟수 소진',STOP_REPORT:'정지 상태 확인',HOLD_POLICY:'최종 정지 정책 확인',TERMINAL:'작업 종료',UNHANDLED_FAILURE:'예외로 인한 보류',SEAL_FAILED:'흡착 실패',SEAL_NOT_CONFIRMED:'흡착 압력·부착 미확인',PRESSURE_NOT_ESTABLISHED:'흡착 압력 미성립',VACUUM_LOSS:'흡착 압력 상실',TARGET_NOT_FOUND:'대상 품목 미검출',TARGET_AMBIGUOUS:'대상 품목 중복·구분 불가',DEPTH_UNCERTAIN:'깊이 측정 불확실',NO_TARGET:'작업 대상 없음',TARGET_OUTSIDE_SOURCE:'대상이 원본 구역 밖에 있음',DEVICE_UNCERTAIN:'장치 상태 불확실',DEVICE_RESPONSE_DELAY:'장치 응답 지연',PLACEMENT_NOT_CONFIRMED:'목적지 배치 미확인',PLACEMENT_UNSTABLE:'배치 후 물체 불안정',RELEASE_NOT_CONFIRMED:'흡착 해제 미확인',RECOVERY_LOAD_UNCONFIRMED:'복구 중 적재 상태 미확인',COLLISION:'충돌 감지',PATH_BLOCKED:'경로 차단',TRACKING_TIMEOUT:'궤적 추종 시간 초과',SIM_TIMEOUT:'시뮬레이션 시간 초과',WALL_TIMEOUT:'실행 시간 초과',CANCELLED:'작업 취소',OBSERVATION_STALE:'관측 유효 시간 만료',TRANSPORT_STALE:'전송 유효 시간 만료',SENSOR_SHAPE:'센서 데이터 형상 오류',DEPTH_INVALID:'깊이 측정 무효',BEHIND_CAMERA:'카메라 뒤쪽 좌표',CALIBRATION_FAILED:'카메라 보정 실패',CALIBRATION_MARKERS_MISSING:'보정 마커 부족',IK_UNREACHABLE:'도달 불가 자세',JOINT_LIMIT:'관절 한계 초과',EVALUATOR_DISAGREEMENT:'배치 검증 결과 불일치',RESTART_REQUIRES_RECONCILIATION:'재시작 후 작업 확인 필요',INVALID_COMMAND_ID:'명령 ID 무효',FRESH_STATUS_UNAVAILABLE:'최신 장치 상태 확인 불가',OUTPUT_UNCERTAINTY_VETO:'출력 상태 불확실로 변경 금지',INVALID_STATUS:'장치 상태 데이터 무효',DEVICE_STATUS_ERROR:'장치 상태 오류',ACK_NOT_EXCLUSIVE_OR_UNCONFIRMED:'명령 소유권·응답 미확인',INVALID_PRESSURE:'압력 측정 무효',CONTROLLER_LOAD_UNCONFIRMED:'제어기의 적재 상태 미확인',ATTACHMENT_CONFIRMED:'물체 부착 확인됨',PRESSURE_MAY_SUPPORT_LOAD:'압력에 의한 적재 가능성',COMMAND_ID_EXHAUSTED:'명령 ID 소진',UNLOADED_OUTPUT_ALREADY_OFF:'무적재·출력 OFF 확인',OFF_COMMAND_UNCONFIRMED:'OFF 명령 응답 미확인',OFF_ACK_NOT_CONFIRMED:'OFF 명령 결과 미확인',OFF_VERIFICATION_UNAVAILABLE:'OFF 후 상태 확인 불가',OFF_VERIFICATION_MISMATCH:'OFF 후 확인 결과 불일치',FRESH_CONFIRMED_UNLOADED_OFF:'최신 상태로 무적재·OFF 확인',EMPTY:'무적재'};
  const STEPS = Object.entries(STATES);
  const finite = v => typeof v === 'number' && Number.isFinite(v);
  const number = (v,digits=2) => finite(v) ? v.toFixed(digits) : '—';
  const safe = v => v === undefined || v === null || v === '' ? '—' : String(v);
  const escape = v => safe(v).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const label = (map,v) => map[v] || safe(v);
  function normalizeRun(raw) {
    const run = raw && typeof raw === 'object' ? raw : {};
    return {...run,metrics:run.metrics && typeof run.metrics==='object'?run.metrics:{},provenance:run.provenance && typeof run.provenance==='object'?run.provenance:{},events:Array.isArray(run.events)?run.events.filter(e=>e && typeof e==='object').sort((a,b)=>(a.sim_time??0)-(b.sim_time??0)):[],frames:Array.isArray(run.frames)?run.frames.filter(f=>f && finite(f.sim_time)).sort((a,b)=>a.sim_time-b.sim_time):[]};
  }
  function resolveFrameUrl(path,runUrl,base) {
    if(typeof path!=='string' || !path) return null;
    try {const url=new URL(path,new URL(runUrl,base));return /^https?:$/.test(url.protocol)?url.href:null;} catch {return null;}
  }
  function frameAtTime(frames,t,event) {
    if(!frames.length) return -1;
    if(event){const byEvent=event.event_id!=null?frames.findIndex(f=>f.log_event_id===event.event_id):-1;if(byEvent>=0)return byEvent;const byObservation=event.observation_id!=null?frames.findIndex(f=>f.observation_id===event.observation_id):-1;if(byObservation>=0)return byObservation;}
    let low=0,high=frames.length-1;
    while(low<high){const mid=Math.floor((low+high+1)/2);if(frames[mid].sim_time<=t)low=mid;else high=mid-1;}
    if(event && low<frames.length-1 && Math.abs(frames[low+1].sim_time-t)<Math.abs(frames[low].sim_time-t))return low+1;
    return low;
  }
  const isFailure = e => /fail|timeout|reject|hold|error|retry|lost|drop|unconfirmed|blocked/i.test(`${e.event||''} ${e.data?.reason||''}`);
  const isTerminal = r => r.success===true || /done|complete|success|hold|held|cancel|fail|error|aborted/i.test(r.status||'');
  function retries(run) {const value=run.retries??run.metrics?.retries;return finite(value)?value:run.events?.length?Math.max(0,...run.events.map(e=>finite(e.attempt)?e.attempt-1:0)):null;}
  function statusLabel(run) {
    if(!run)return '—';
    if(run.success===true)return (retries(run)||0)>0?'복구 완료':'완료';
    const s=run.status||'';
    if(/hold|held/i.test(s))return '보류';if(/cancel|abort/i.test(s))return '취소';if(/fail|error/i.test(s))return '실패';if(/complete|success|done/i.test(s))return '완료';if(/running|active/i.test(s))return '실행 중';if(/queued|pending/i.test(s))return '대기';return safe(s);
  }
  const statusClass = run => run?.success===true?'status-good':/hold|held|fail|error/i.test(run?.status||'')?'status-warning':'';
  const duration = run => run.sim_duration_s??run.metrics?.sim_duration_s??run.metrics?.sim_time_s;
  function codeLabel(code){return CODES[String(code||'').toUpperCase()]||STATE_LABELS[code]||safe(code);}
  function failureSummary(run) {const e=run.events.find(e=>e.event==='STATE_FAILED')||run.events.find(isFailure);if(!e)return run.reason?codeLabel(run.reason):'감지된 실패 없음';return `${label(STATE_LABELS,e.state)} / ${codeLabel(e.data?.reason||e.event)}`;}
  function sameCondition(a,b){if(!a||!b||String(a.seed)!==String(b.seed)||a.fault!==b.fault)return false;const key=r=>r.condition_id??(r.condition===undefined?'':typeof r.condition==='string'?r.condition:JSON.stringify(r.condition));return key(a)===key(b);}
  function eventVisible(e,time,maxEventId){return (!finite(e.sim_time)||e.sim_time<=time)&&(!finite(maxEventId)||!finite(e.event_id)||e.event_id<=maxEventId);}
  function terminalPolicyVisible(run,frame){if(!run?.terminal_policy||!frame)return false;const terminal=(run.events||[]).find(e=>e.event==='TERMINAL');if(terminal)return eventVisible(terminal,frame.sim_time,frame.log_event_id);return /^(COMPLETED|HELD|CANCELLED|HOLD_RECOVERY_REQUIRED)$/.test(frame.state||'');}
  function shortObservation(id){const match=String(id||'').match(/(?:obs[-_]?)?(\d+)$/i);return id?`관측 ${match?String(Number(match[1])):String(id).slice(-6)}`:'관측 —';}
  function shortRunLabel(run){return `${label(FAULTS,run.fault)} · seed ${safe(run.seed)} · ${String(run.run_id||'').slice(-6)||'—'}`;}
  function phaseHistory(events,time=Infinity,maxEventId){return STEPS.map(([key,name])=>{const phase=events.filter(e=>e.state===key&&eventVisible(e,time,maxEventId));const ok=phase.filter(e=>e.event==='STATE_OK'),failed=phase.filter(e=>e.event==='STATE_FAILED');return {key,name,done:ok.length>0,failed:failed.length>0,okAttempts:[...new Set(ok.map(e=>e.attempt))],failedAttempts:[...new Set(failed.map(e=>e.attempt))],lastOutcome:phase.filter(e=>e.event==='STATE_OK'||e.event==='STATE_FAILED').at(-1)?.event};});}
  function milestones(run){const events=run?.events||[];return {failure:events.find(e=>e.event==='STATE_FAILED')||events.find(isFailure)||null,retry:events.find(e=>/RECOVERY_BEGIN|RECOVERY_END|RETRY_BEGIN|RETRY_START/.test(e.event||''))||events.find(e=>e.event==='STATE_ENTER'&&e.attempt>1)||null,placement:events.find(e=>e.event==='PLACEMENT_VERIFIED')||null};}
  function comparisonFrame(run,elapsed){const frames=run?.frames||[];if(!frames.length)return null;return frames[frameAtTime(frames,frames[0].sim_time+Math.max(0,elapsed))];}
  function detectionLabel(d){const sku=/^(unknown|unregistered)$/i.test(d?.sku||'')?'미등록 품목·등록 기준 미충족':safe(d?.sku);return `${sku}${finite(d?.confidence)?' · 진단점수 '+number(d.confidence,3):''}${finite(d?.distance)?' · embedding distance '+number(d.distance,3):''}`;}
  function pressureDomain(frames){return {lo:Math.min(-40,...frames.filter(f=>finite(f.pressure_kpa)).map(f=>f.pressure_kpa)),hi:Math.max(0,...frames.filter(f=>finite(f.pressure_kpa)).map(f=>f.pressure_kpa))};}
  function exhaustedNarrative(run) {
    const events = run.events || [];
    const terminal = events.findLast(event => event.event === 'TERMINAL');
    const exhausted = events.findLast(event => event.event === 'RETRY_EXHAUSTED');
    if (terminal?.state !== 'HELD' || !exhausted) return null;

    const failures = events.filter(event => event.event === 'STATE_FAILED');
    const lastFailure = failures.at(-1);
    const attempts = terminal.attempt;
    const retryCount = exhausted.data?.retries ?? retries(run);
    if (!lastFailure || !Number.isInteger(attempts) || !Number.isInteger(retryCount)) return null;
    const repeatedSeal = new Set(failures.map(event => event.attempt)).size === attempts
      && failures.every(event => event.state === 'SEAL' && event.data?.reason === 'SEAL_NOT_CONFIRMED');
    const failure = repeatedSeal
      ? `총 ${attempts}회 시도에서 흡착 실패`
      : `총 ${attempts}회 시도 · 마지막 ${label(STATE_LABELS, lastFailure.state)} 단계에서 ${codeLabel(lastFailure.data?.reason)}`;
    const decision = events.findLast(event => event.event === 'HOLD_POLICY')?.data || run.terminal_policy;
    const stops = {
      OFF_CONFIRMED: '밸브 OFF 확인 후 보류', ALREADY_OFF: '밸브 OFF 상태에서 보류',
      RETAIN: '밸브 출력 변경 없이 보류', OFF_UNCONFIRMED: '밸브 OFF 명령 결과 미확인으로 보류'
    };
    return `${failure} → 재시도 ${retryCount}회 소진 → ${stops[decision?.action] || '작업 보류'}`;
  }
  function runNarrativeCore(run){const m=milestones(run),attempt=e=>finite(e?.attempt)?`${e.attempt}차 시도`:'시도';if(!m.failure&&!isTerminal(run))return '관측과 단계별 검증을 수행하며 작업을 진행 중입니다.';if(!m.failure)return m.placement?`실패 없이 ${attempt(m.placement)}에서 목적지 배치 검증을 완료했습니다.`:`단계 실패 기록 없이 ${statusLabel(run)} 상태로 종료했습니다.`;const start=`${attempt(m.failure)} ${label(STATE_LABELS,m.failure.state)} 단계에서 ${codeLabel(m.failure.data?.reason||m.failure.event)}`;const next=(run.events||[]).find(e=>e.event==='STATE_ENTER'&&finite(e.attempt)&&e.attempt>(m.failure.attempt??0));const recoveryEnd=(run.events||[]).find(e=>e.event==='RECOVERY_END'&&finite(e.data?.next_attempt));const nextAttempt=next?.attempt??(m.retry?.attempt>m.failure.attempt?m.retry.attempt:null);const holding=(run.events||[]).some(e=>e.event==='RECOVERY_END'&&e.data?.holding_payload);const action=({naive:'동일 목표·경로로 단순 재시도',reobserve:holding?'흡착 유지·같은 경로로 재시도':'재관측 후 재시도',recovery:holding?'흡착 유지·운반 경로 재계획 후 재시도':'재관측·재계획 후 재시도'})[run.policy]||'복구 절차';const retry=m.retry?(finite(nextAttempt)?`${action} · ${nextAttempt}차 시도`:recoveryEnd?`${recoveryEnd.data.next_attempt}차 시도 준비`:'복구 절차 시작'):'추가 시도 없이';const result=m.placement?`${attempt(m.placement)}에서 목적지 배치 검증 완료`:`최종 결과 ${statusLabel(run)}`;return `${start} → ${retry} → ${result}.`;}
  function runNarrative(run){return exhaustedNarrative(run) || runNarrativeCore(run);}
  const API = {normalizeRun,resolveFrameUrl,frameAtTime,retries,statusLabel,failureSummary,isTerminal,sameCondition,phaseHistory,milestones,comparisonFrame,detectionLabel,pressureDomain,runNarrative,codeLabel,terminalPolicyVisible,shortObservation,shortRunLabel};
  if(typeof document==='undefined'){globalThis.PickLoopContract=API;return;}
  const $=id=>document.getElementById(id);
  const text=(id,value)=>{$(id).textContent=safe(value);};
  const state={catalog:null,records:[],featured:null,run:null,entry:null,runUrl:'',mode:'replay',liveAvailable:false,frameIndex:0,playing:false,speed:1,requestVersion:0,poll:null,jobId:null,selectedEvent:null,raf:null,playStart:0,simStart:0,metrics:null,cache:new Map(),compare:{version:0,left:null,right:null,time:0,max:0,playing:false,raf:null,leftPolicy:'naive',rightPolicy:'recovery'}};
  const fields=['fault','policy','seed','run-select'];
  function notice(message){$('notice').hidden=!message;$('notice').textContent=message||'';}
  async function getJSON(url,options={}) {const response=await fetch(url,{cache:'no-store',...options});if(!response.ok)throw new Error(`HTTP ${response.status}`);return response.json();}
  function optionValues(name,runs) {return [...new Set(runs.map(r=>r[name]).filter(v=>v!==undefined&&v!==null))].sort((a,b)=>name==='seed'?a-b:String(a).localeCompare(String(b)));}
  function populateSelect(id,values,preferred){const select=$(id);select.replaceChildren(...values.map(value=>{const o=document.createElement('option');o.value=String(value);o.textContent=id.includes('policy')?label(POLICIES,value):id==='fault'?label(FAULTS,value):id==='policy'?label(POLICIES,value):String(value);return o;}));if(values.some(v=>String(v)===String(preferred)))select.value=String(preferred);}
  function populateRuns(candidates) {
    $('run-select').replaceChildren(...candidates.map(entry => {
      const option = document.createElement('option');
      option.value = entry.run_id;
      option.textContent = (entry === state.featured ? '현재 모델 · ' : '동결 기록 · ') + shortRunLabel(entry);
      option.title = `${safe(entry.condition_id || entry.fault)} / ${entry.run_id}`;
      return option;
    }));
  }
  function updateFilters({autoplay = false} = {}) {
    const runs=state.records;if(!runs.length)return;
    const old={fault:$('fault').value,policy:$('policy').value,seed:$('seed').value};
    populateSelect('fault',optionValues('fault',runs),old.fault||'calibration_error');
    const sameFault=runs.filter(r=>String(r.fault)===$('fault').value);
    populateSelect('policy',optionValues('policy',sameFault),old.policy||'recovery');
    const samePolicy=sameFault.filter(r=>String(r.policy)===$('policy').value);
    populateSelect('seed',optionValues('seed',samePolicy),old.seed);
    const candidates = samePolicy.filter(r => String(r.seed) === $('seed').value);
    populateRuns(candidates);
    if (state.mode === 'replay') {
      const entry = candidates.find(r => r === state.entry) ||
        candidates.find(r => sameCondition(r, state.entry)) || candidates[0];
      if (entry) { $('run-select').value = entry.run_id; loadRun(entry, {autoplay}); }
    }
  }
  function setButtonStates() {
    const frames=state.run?.frames||[];const replay=state.mode==='replay';$('mode-replay').disabled=!!state.jobId;
    $('play-toggle').disabled=!replay||frames.length<2;$('scrubber').disabled=!replay||!frames.length;$('speed').disabled=!replay||frames.length<2;
    $('start-job').hidden=replay;$('start-job').disabled=!!state.jobId;
    $('cancel-job').hidden=replay||!state.jobId;$('cancel-job').disabled=!state.jobId;
    fields.forEach(id=>{$(id).disabled=!!state.jobId;});
  }
  function stopPlayback(){state.playing=false;if(state.raf)cancelAnimationFrame(state.raf);state.raf=null;$('play-toggle').textContent='▶';$('play-toggle').setAttribute('aria-label','재생');}
  function clearMedia(message) {['scene','camera'].forEach(type=>{delete $(`${type}-image`).dataset.requested;$(`${type}-image`).hidden=true;$(`${type}-image`).removeAttribute('src');$(`${type}-empty`).hidden=false;$(`${type}-empty`).textContent=message;});$('detection-overlay').replaceChildren();}
  const originalRecords = new Map();

  function outcomeColumn(record, url, title) {
    const reason = record.reason ? codeLabel(record.reason) :
      record.events?.some(event => event.event === 'PLACEMENT_VERIFIED') ? '목적지 배치 검증 완료' : '기록 없음';
    return `<div><h4>${title}</h4><strong>${escape(label(STATE_LABELS, record.status))}</strong>
      <p>종료 사유 · ${escape(reason)}</p>
      <p>경과 시간 · ${escape(number(duration(record), 3))}초</p>
      <a href="${escape(url)}">${title} 원문 JSON ↗</a></div>`;
  }

  async function renderOutcomeComparison(panel, run, replayUrl) {
    panel.dataset.run = run?.run_id || '';
    panel.hidden = run?.recording_equivalent !== false;
    panel.replaceChildren();
    if (panel.hidden) return;
    const path = run.evaluation_url || (run.evaluation_run_id &&
      `data/evaluation/${encodeURIComponent(run.evaluation_run_id)}/run.json`);
    const url = resolveFrameUrl(path, './', document.baseURI);
    panel.textContent = '원평가 결과를 불러오는 중입니다.';
    try {
      if (!url) throw new Error('원문 경로 누락');
      if (!originalRecords.has(url)) {
        originalRecords.set(url, getJSON(url).catch(error => {
          originalRecords.delete(url);
          throw error;
        }));
      }
      const original = await originalRecords.get(url);
      if (panel.dataset.run !== run.run_id) return;
      panel.innerHTML = `<h3>원평가와 대표 재생의 결과가 다릅니다</h3>
        <p>${escape(label(FAULTS, run.fault))} · ${escape(label(POLICIES, run.policy))} · 시뮬레이션 시간</p>
        <div class="outcome-columns">${outcomeColumn(original, url, '원평가')}${outcomeColumn(run, replayUrl, '대표 재생')}</div>`;
    } catch {
      if (panel.dataset.run !== run.run_id) return;
      panel.innerHTML = `원평가 결과를 불러올 수 없습니다. ${url ? `<a href="${escape(url)}">원평가 원문 JSON ↗</a>` : ''}
        <a href="${escape(replayUrl)}">대표 재생 원문 JSON ↗</a>`;
    }
  }
  function resetView(message){$('archive-comparison-prompt').hidden=true;$('archive-players').hidden=true;text('recording-source', '작업 장면');renderOutcomeComparison($('selected-outcomes'));stopComparison();state.compare.version++;resetComparison();state.run=null;state.frameIndex=0;state.selectedEvent=null;state.chart=null;clearMedia(message);for(const id of ['sku','job-id','failure-reason','retry-count','run-id','source-version','model-hash','frame-state','frame-time','frame-id','observation-id','observation-detail','current-node','pressure','valve','attached','tcp','joints','detection-summary','chart-end','total-time','provenance-detail'])text(id,'—');text('final-status',message);text('run-narrative',message);['failure','retry','placement'].forEach(key=>$(`jump-${key}`).disabled=true);$('final-status').className='';text('play-time','0.00');text('event-count','0');$('scrubber').value='0';$('scrubber').max='0';$('pressure-chart').innerHTML='<text x="320" y="53">측정값 대기</text>';$('event-list').innerHTML='<p class="subtle">이벤트 대기</p>';$('comparison-rows').replaceChildren();$('download-log').hidden=true;$('run-json-link').hidden=true;$('evaluation-json-link').hidden=true;$('hold-policy').hidden=true;$('event-detail-toggle').disabled=true;text('event-detail-summary','이벤트를 선택하세요.');renderSteps(null);setButtonStates();}
  async function loadRun(entry, {autoplay = false} = {}) {
    stopPlayback();const version=++state.requestVersion;state.entry=entry;state.runUrl=new URL(entry.run_url,document.baseURI).href;notice('');
    resetView('실행 프레임 불러오는 중');
    try {
      const raw = await getJSON(state.runUrl);
      if (version !== state.requestVersion) return;
      if (raw.run_id !== entry.run_id) throw new Error('선택한 실행 ID와 기록이 다릅니다');
      state.run = normalizeRun({...entry, ...raw});
      renderRun();
      if (autoplay) play();
    }
    catch(err){if(version!==state.requestVersion)return;state.run=null;text('final-status','기록 오류');clearMedia('실행 기록을 불러오지 못했습니다');notice(`실행 기록을 불러오지 못했습니다 (${err.message}). 데이터 파일 경로를 확인하세요.`);setButtonStates();}
  }
  function renderSummary(){const r=state.run;if(!r)return;text('sku',/^(unknown|unregistered)$/i.test(r.sku||'')?'미등록 품목·등록 기준 미충족':r.sku);text('run-narrative',runNarrative(r));renderOutcomeComparison($('selected-outcomes'),r,state.runUrl);$('run-narrative').className=r.recording_equivalent===false?'status-warning':'';const jumps=milestones(r);Object.entries(jumps).forEach(([key,e])=>{$(`jump-${key}`).disabled=state.mode!=='replay'||!e||!r.frames.length;});text('provenance-detail',JSON.stringify({evaluation_run_id:r.evaluation_run_id,equivalence:r.equivalence,recording_equivalent:r.recording_equivalent,terminal_policy:r.terminal_policy,run_id:r.run_id,job_id:r.job_id,seed:r.seed,fault:r.fault,policy:r.policy,condition_id:r.condition_id,condition:r.condition,provenance:r.provenance},null,2));$('run-json-link').href=state.runUrl;$('run-json-link').hidden=false;$('evaluation-json-link').hidden=!r.evaluation_run_id;if(r.evaluation_run_id)$('evaluation-json-link').href=new URL(`data/evaluation/${encodeURIComponent(r.evaluation_run_id)}/run.json`,document.baseURI).href;text('job-id',r.job_id);text('final-status',statusLabel(r));$('final-status').className=statusClass(r);text('failure-reason',failureSummary(r));text('retry-count',retries(r)===null?'—':`${retries(r)}회`);text('run-id',r.run_id);const source=r.provenance.source_sha256||r.provenance.git_commit||state.catalog?.source_version;text('source-version',source?String(source).slice(0,12):'—');$('source-version').title=safe(source);text('model-hash',r.provenance.model_sha256?String(r.provenance.model_sha256).slice(0,12):'—');$('model-hash').title=safe(r.provenance.model_sha256);}
  function renderRun() {
    const r=state.run;
    text('recording-source', state.mode === 'live' ? '작업 장면 · 로컬 실시간' :
      state.entry === state.featured ? (state.entry?.operator_view ? '작업 장면 · 기록 자세 재구성' : '작업 장면 · 현재 모델 녹화') : '작업 장면 · 동결 기록');
    renderSummary();renderEvents();renderComparison();drawPressure();
    const frames=r.frames;$('scrubber').max=String(Math.max(0,frames.length-1));text('total-time',`/ ${number(frames.at(-1)?.sim_time)} s`);text('chart-start',`${number(frames[0]?.sim_time)} s`);text('chart-end',`${number(frames.at(-1)?.sim_time)} s`);
    const logURL=new URL('events.jsonl',state.runUrl);$('download-log').href=logURL.href;$('download-log').hidden=false;
    if(frames.length){state.frameIndex=Math.min(state.frameIndex,frames.length-1);renderFrame();}else{clearMedia('저장된 프레임 없음');notice('이 실행에는 재생 가능한 프레임이 없습니다. 이벤트 원문과 종료 결과는 확인할 수 있습니다.');renderSteps(null);}
    setButtonStates();
  }
  function renderEvents(){const events=state.run.events;text('event-count',events.length);$('event-list').innerHTML=events.length?events.map((e,i)=>`<button class="event-row ${isFailure(e)?'warning':/complete|success|verified/i.test(e.event||'')?'success':''}" type="button" data-event="${i}"><time>${escape(number(e.sim_time))}</time><span><strong>${escape(codeLabel(e.event))}</strong><small>${escape(label(STATE_LABELS,e.state))} · 시도 ${escape(e.attempt)}${e.data?.reason?' / '+escape(codeLabel(e.data.reason)):''}</small></span></button>`).join(''):'<p class="subtle">저장된 이벤트 없음</p>';renderMarkers();}
  function renderMarkers(){const events=state.run.events.filter(e=>e.event==='STATE_FAILED'||/RECOVERY_BEGIN|RETRY_BEGIN|RETRY_START/.test(e.event||'')),end=state.run.frames.at(-1)?.sim_time,start=state.run.frames[0]?.sim_time;if(!finite(end)||end===start){$('event-markers').replaceChildren();return;}$('event-markers').innerHTML=events.filter(e=>finite(e.sim_time)).map(e=>`<i class="${e.event==='STATE_FAILED'?'failure':'recovery'}" style="left:${Math.max(0,Math.min(100,(e.sim_time-start)/(end-start)*100))}%"></i>`).join('');}
  function renderComparison(){const r=state.run;
    const featured = state.mode === 'replay' && state.entry === state.featured;
    $('archive-comparison-prompt').hidden = !featured;
    $('archive-players').hidden = featured;
    if (featured) {
      state.pair = [];
      resetComparison();
      const archive = state.catalog.runs.find(item => item.fault === r.fault && item.policy === r.policy &&
        String(item.seed) === String(r.seed)) || state.catalog.runs[0];
      $('archive-comparison-link').href = `./?run=${encodeURIComponent(archive.run_id)}#comparison`;
      $('comparison-rows').replaceChildren();
      for (const side of ['left', 'right']) $(`compare-${side}-policy`).replaceChildren();
      text('comparison-condition', '동결 정책 비교');
      $('comparison-condition').title = '';
      return;
    }
    const pair=(state.catalog?.runs||[]).filter(v=>sameCondition(v,r));text('comparison-condition',`SEED ${safe(r.seed)} / ${label(FAULTS,r.fault)}`);$('comparison-condition').title=safe(r.condition_id||r.condition||r.fault);$('comparison-rows').innerHTML=pair.length?pair.map((p,i)=>`<div class="comparison-row ${p.run_id===r.run_id?'selected':''}"><strong>${escape(label(POLICIES,p.policy))}</strong><span class="${statusClass(p)}">${escape(statusLabel(p))}</span><span class="mono">${escape(number(duration(p)))} s</span><span class="mono">${escape(finite(p.retries)?p.retries:'—')}</span><button type="button" data-compare="${i}" ${state.mode!=='replay'?'disabled':''}>${p.run_id===r.run_id?'선택':'보기'}</button></div>`).join(''):'<p class="subtle compare-note">동일 조건의 비교 기록이 없습니다.</p>';state.pair=pair;if(state.mode!=='replay'){resetComparison();return;}const policies=optionValues('policy',pair);for(const side of ['left','right']){populateSelect(`compare-${side}-policy`,policies,state.compare[side+'Policy']);state.compare[side+'Policy']=$(`compare-${side}-policy`).value;$(`compare-${side}-policy`).disabled=policies.length<2;}loadComparison();}
  function resetComparison(){renderOutcomeComparison($('paired-outcomes'));for(const side of ['left','right']){$(`compare-${side}-image`).hidden=true;$(`compare-${side}-camera`).hidden=true;text(`compare-${side}-empty`,'비교 기록 대기');$(`compare-${side}-empty`).hidden=false;text(`compare-${side}-status`,'—');$(`compare-${side}-status`).className='';text(`compare-${side}-frame`,'—');$(`compare-${side}-policy`).disabled=true;}state.compare.left=null;state.compare.right=null;state.compare.time=0;state.compare.max=0;$('compare-play').disabled=true;$('compare-scrubber').disabled=true;$('compare-scrubber').value='0';text('compare-time','0.00 s');text('compare-total','/ — s');}
  async function recordedRun(entry){const url=new URL(entry.run_url,document.baseURI).href;if(!state.cache.has(url))state.cache.set(url,getJSON(url).then(raw=>({run:normalizeRun({...entry,...raw}),url})).catch(err=>{state.cache.delete(url);throw err;}));return state.cache.get(url);}
  async function loadComparison(){renderOutcomeComparison($('paired-outcomes'));stopComparison();const c=state.compare,version=++c.version;c.time=0;c.max=0;c.left=null;c.right=null;$('compare-play').disabled=true;$('compare-scrubber').disabled=true;for(const side of ['left','right']){$(`compare-${side}-image`).hidden=true;$(`compare-${side}-image`).removeAttribute('src');$(`compare-${side}-camera`).hidden=true;$(`compare-${side}-camera`).removeAttribute('src');}const entries=['left','right'].map(side=>state.pair.find(p=>p.policy===$(`compare-${side}-policy`).value));if(entries.some(e=>!e)){resetComparison();return;}for(const side of ['left','right']){text(`compare-${side}-empty`,'실제 프레임 불러오는 중');$(`compare-${side}-empty`).hidden=false;}try{const results=await Promise.all(entries.map(recordedRun));if(version!==c.version||state.mode!=='replay')return;[c.left,c.right]=results;const different=results.find(item=>item.run.recording_equivalent===false);renderOutcomeComparison($('paired-outcomes'),different?.run,different?.url);c.max=Math.max(...results.map(v=>v.run.frames.length?v.run.frames.at(-1).sim_time-v.run.frames[0].sim_time:0));$('compare-scrubber').max=String(c.max);$('compare-play').disabled=c.max<=0;$('compare-scrubber').disabled=c.max<=0;text('compare-total',`/ ${number(c.max)} s`);renderComparisonFrame();}catch(err){if(version!==c.version)return;resetComparison();for(const side of ['left','right'])text(`compare-${side}-empty`,`비교 기록 불러오기 실패 (${err.message})`);}}
  function renderComparisonFrame(){const c=state.compare;text('compare-time',`${number(c.time)} s`);$('compare-scrubber').value=String(c.time);for(const side of ['left','right']){const item=c[side],frame=comparisonFrame(item?.run,c.time),img=$(`compare-${side}-image`),empty=$(`compare-${side}-empty`),camera=$(`compare-${side}-camera`);if(!frame){img.hidden=true;camera.hidden=true;empty.hidden=false;empty.textContent='저장된 프레임 없음';continue;}const elapsed=frame.sim_time-item.run.frames[0].sim_time,end=c.time>=item.run.frames.at(-1).sim_time-item.run.frames[0].sim_time;text(`compare-${side}-status`,`${item.run.recording_equivalent===false?'원평가와 다른 결과 / ':''}${label(POLICIES,item.run.policy)} · ${end?statusLabel(item.run):label(STATE_LABELS,frame.state)}`);$(`compare-${side}-status`).className=item.run.recording_equivalent===false?'status-warning':'';text(`compare-${side}-frame`,`${number(elapsed)} s · 시도 ${safe(frame.attempt)} · ${number(frame.pressure_kpa,1)} kPa${end?' · 마지막 프레임 유지':''}`);const url=resolveFrameUrl(frame.scene,item.url,document.baseURI),cameraURL=resolveFrameUrl(frame.camera,item.url,document.baseURI);img.hidden=!url;empty.hidden=!!url;if(url&&img.getAttribute('src')!==url){img.onerror=()=>{img.hidden=true;empty.hidden=false;empty.textContent='프레임 파일을 불러오지 못했습니다';};img.onload=()=>{img.hidden=false;empty.hidden=true;};img.src=url;}camera.hidden=!cameraURL;if(cameraURL){camera.onerror=()=>camera.hidden=true;if(camera.getAttribute('src')!==cameraURL)camera.src=cameraURL;}}}
  function stopComparison(){const c=state.compare;c.playing=false;if(c.raf)cancelAnimationFrame(c.raf);c.raf=null;$('compare-play').textContent='▶';$('compare-play').setAttribute('aria-label','비교 재생');}
  function playComparison(){const c=state.compare;if(!c.max||state.mode!=='replay')return;stopPlayback();if(c.time>=c.max)c.time=0;c.playing=true;c.start=performance.now();c.startTime=c.time;$('compare-play').textContent='Ⅱ';$('compare-play').setAttribute('aria-label','비교 일시 정지');const tick=now=>{if(!c.playing)return;c.time=Math.min(c.max,c.startTime+(now-c.start)/1000);renderComparisonFrame();if(c.time>=c.max){stopComparison();return;}c.raf=requestAnimationFrame(tick);};c.raf=requestAnimationFrame(tick);}
  function renderSteps(frame){const r=state.run,events=r?.events||[],time=frame?.sim_time??Infinity;const maxEventId=frame?.log_event_id,history=phaseHistory(events,time,maxEventId),visible=events.filter(e=>eventVisible(e,time,maxEventId));$('task-steps').innerHTML=history.map(({key,name,done,failed,okAttempts,failedAttempts,lastOutcome},i)=>{const current=frame?.state===key,lastFailed=lastOutcome==='STATE_FAILED';return `<li class="${lastFailed?'failed':current?'current':done?'done':''}"><span class="step-icon">${lastFailed?'!':done?'✓':String(i+1).padStart(2,'0')}</span><span class="step-name">${name}<small>${done?'완료 시도 '+okAttempts.join(', '):'대기'}${failed?' / 실패 '+failedAttempts.join(', '):''}</small></span>${current?'<span class="step-current-label">현재</span>':''}</li>`;}).join('');text('current-attempt',`ATTEMPT ${safe(frame?.attempt)}`);const failure=visible.filter(e=>e.event==='STATE_FAILED').at(-1),exhausted=visible.find(e=>e.event==='RETRY_EXHAUSTED');text('phase-outcome',failure?`단계 실패: ${label(STATE_LABELS,failure.state)} · ${codeLabel(failure.data?.reason)}`:'기록된 단계 실패 없음');text('retry-outcome',`${exhausted?'재시도 소진 · ':''}${(visible.some(e=>e.event==='TERMINAL')||/^(COMPLETED|HELD|CANCELLED|HOLD_RECOVERY_REQUIRED)$/.test(frame?.state||''))?'종료: '+statusLabel(r):'실행 중'}${(visible.some(e=>e.event==='TERMINAL')||/^(COMPLETED|HELD|CANCELLED|HOLD_RECOVERY_REQUIRED)$/.test(frame?.state||''))&&r?.reason?' / '+codeLabel(r.reason):''}`);}
  function setImage(type,path) {const img=$(`${type}-image`),empty=$(`${type}-empty`),url=resolveFrameUrl(path,state.runUrl,document.baseURI);if(!url){img.hidden=true;empty.hidden=false;empty.textContent='프레임 경로 없음';return;}if(img.dataset.requested===url)return;img.dataset.requested=url;img.hidden=false;empty.hidden=true;img.onload=()=>{img.hidden=false;empty.hidden=true;if(type==='camera')renderDetections();};img.onerror=()=>{img.hidden=true;empty.hidden=false;empty.textContent='프레임 파일을 불러오지 못했습니다';};img.src=url;}
  function renderDetections(){const frame=state.run?.frames[state.frameIndex],img=$('camera-image'),overlay=$('detection-overlay'),stage=img.parentElement;overlay.replaceChildren();if(!frame||img.hidden||!img.naturalWidth)return;const scale=Math.min(stage.clientWidth/img.naturalWidth,stage.clientHeight/img.naturalHeight),width=img.naturalWidth*scale,height=img.naturalHeight*scale;Object.assign(overlay.style,{left:`${(stage.clientWidth-width)/2}px`,top:`${(stage.clientHeight-height)/2}px`,width:`${width}px`,height:`${height}px`});for(const d of frame.detections||[]){if(!Array.isArray(d.bbox)||d.bbox.length<4||!d.bbox.every(finite))continue;const [x,y,w,h]=d.bbox;if(w<=0||h<=0)continue;const box=document.createElement('div');box.className='detection-box';Object.assign(box.style,{left:`${x*scale}px`,top:`${y*scale}px`,width:`${w*scale}px`,height:`${h*scale}px`});const caption=document.createElement('span');caption.textContent=detectionLabel(d);box.append(caption);overlay.append(box);}}
  function operatorFrame(frame) {
    if (state.mode === 'replay' && state.entry === state.featured &&
        state.entry?.operator_view === 'media/operator-view/' && Number.isInteger(frame.frame_id)) {
      const image = String(frame.frame_id).padStart(5, '0') + '.jpg';
      return new URL(state.entry.operator_view + image, document.baseURI).href;
    }
    return frame.scene;
  }
  function renderFrame(){const r=state.run,f=r?.frames[state.frameIndex];if(!f)return;$('scrubber').value=String(state.frameIndex);text('play-time',number(f.sim_time));text('frame-time',`t ${number(f.sim_time)} s`);text('frame-state',label(STATE_LABELS,f.state));text('frame-id',`FRAME ${safe(f.frame_id)}`);text('observation-id',shortObservation(f.observation_id));$('observation-id').title=safe(f.observation_id);text('observation-detail',f.observation_id);text('current-node',label(STATE_LABELS,f.state));text('pressure',number(f.pressure_kpa,1));text('valve',typeof f.valve==='boolean'?(f.valve?'ON':'OFF'):f.valve);text('attached',typeof f.attached==='boolean'?(f.attached?'부착됨':'분리됨'):f.attached);$('attached').className=f.attached===true?'status-good':'';text('tcp',Array.isArray(f.tcp)?f.tcp.map(v=>number(v,3)).join(' / '):'—');text('joints',Array.isArray(f.joints)?f.joints.map(v=>number(v,3)).join(' / '):'—');setImage('scene', operatorFrame(f));setImage('camera',f.camera);const detections=Array.isArray(f.detections)?f.detections:[];text('detection-summary',detections.length?detections.map(d=>`${detectionLabel(d)}${Array.isArray(d.position)?' / '+d.position.map(v=>number(v,3)).join(', ')+' m':''}`).join(' | '):'이 프레임에 저장된 인식 없음');renderDetections();renderSteps(f);renderTerminalPolicy(f);updateChartCursor();const idx=r.events.findLastIndex(e=>eventVisible(e,f.sim_time,f.log_event_id));highlightEvent(state.selectedEvent===null?idx:state.selectedEvent);}
  function renderTerminalPolicy(frame){const terminal=state.run?.terminal_policy;$('hold-policy').hidden=!terminalPolicyVisible(state.run,frame);text('hold-policy',terminal?`최종 정지 정책: ${({RETAIN:'출력 변경 안 함',ALREADY_OFF:'이미 OFF',OFF_CONFIRMED:'OFF 확인',OFF_UNCONFIRMED:'OFF 미확인'})[terminal.action]||safe(terminal.action)} · ${codeLabel(terminal.reason)}${terminal.output_uncertain?' · 출력 상태 불확실':''}`:'');}
  function highlightEvent(index){$('event-list').querySelectorAll('.event-row').forEach((el,i)=>el.classList.toggle('selected',i===index));if(state.selectedEvent===null&&index>=0)showEventDetail(index,false);}
  function showEventDetail(index,chosen=true){const e=state.run?.events[index];if(!e)return;if(chosen)state.selectedEvent=index;text('event-detail-summary',`${codeLabel(e.event)}\n${e.data?.reason?codeLabel(e.data.reason):e.data?.message||label(STATE_LABELS,e.state)} · t ${number(e.sim_time)} s`);text('event-json',JSON.stringify(e,null,2));$('event-detail-toggle').disabled=false;}
  function drawPressure(){const frames=state.run.frames;const samples=frames.filter(f=>finite(f.pressure_kpa));if(!samples.length){$('pressure-chart').innerHTML='<text x="320" y="53">저장된 압력 측정값 없음</text>';return;}const t0=frames[0].sim_time,t1=frames.at(-1).sim_time,min=Math.min(0,...samples.map(f=>f.pressure_kpa)),max=Math.max(0,...samples.map(f=>f.pressure_kpa));const {lo,hi}=pressureDomain(frames);state.chart={t0,t1,lo,hi};const y=v=>10+(hi-v)/(hi-lo)*78,x=t=>38+(t-t0)/(t1-t0||1)*750;const grid=[0,.5,1].map(f=>{const value=hi-(hi-lo)*f;return `<line x1="38" y1="${y(value)}" x2="790" y2="${y(value)}" stroke="#2a3b44" stroke-dasharray="3 5"/><text x="0" y="${y(value)+3}">${value.toFixed(0)}</text>`;}).join('');const path=samples.map((f,i)=>`${i?'L':'M'}${x(f.sim_time).toFixed(2)},${y(f.pressure_kpa).toFixed(2)}`).join(' ');const threshold=`<line x1="38" y1="${y(-35)}" x2="790" y2="${y(-35)}" stroke="#f3b965" stroke-dasharray="6 3"/><text x="610" y="${y(-35)-4}" fill="#f3b965">흡착 판정 −35 kPa</text>`;const markers=state.run.events.filter(e=>e.event==='STATE_FAILED'||/RECOVERY_BEGIN|RETRY_BEGIN|RETRY_START/.test(e.event||'')).filter(e=>finite(e.sim_time)).map(e=>`<line x1="${x(e.sim_time)}" x2="${x(e.sim_time)}" y1="5" y2="91" stroke="${e.event==='STATE_FAILED'?'#f3897c':'#50d6bd'}" stroke-dasharray="2 3"><title>${escape(codeLabel(e.event))} · ${escape(number(e.sim_time))} s</title></line><text x="${Math.min(750,x(e.sim_time)+3)}" y="${e.event==='STATE_FAILED'?7:21}">${e.event==='STATE_FAILED'?'실패':'재시도'}</text>`).join('');$('pressure-chart').innerHTML=`${grid}${threshold}${markers}<path d="${path} L ${x(samples.at(-1).sim_time)} 88 L ${x(samples[0].sim_time)} 88 Z" fill="#50d6bd09"/><path d="${path}" stroke="#50d6bd" stroke-width="1.7" fill="none" vector-effect="non-scaling-stroke"/><line id="chart-cursor" x1="38" x2="38" y1="5" y2="91" stroke="#d4e4e5" stroke-width="1" stroke-dasharray="2 3"/>`;}
  function updateChartCursor(){const c=state.chart,f=state.run?.frames[state.frameIndex],cursor=$('chart-cursor');if(!c||!f||!cursor)return;const x=38+(f.sim_time-c.t0)/(c.t1-c.t0||1)*750;cursor.setAttribute('x1',x);cursor.setAttribute('x2',x);}
  function tick(now){if(!state.playing||!state.run)return;const frames=state.run.frames;const time=state.simStart+(now-state.playStart)/1000*state.speed;const i=frameAtTime(frames,time);if(i!==state.frameIndex){state.frameIndex=i;renderFrame();}if(time>=frames.at(-1).sim_time){stopPlayback();return;}state.raf=requestAnimationFrame(tick);}
  function play(){stopComparison();const frames=state.run?.frames||[];if(frames.length<2||state.mode!=='replay')return;if(state.frameIndex>=frames.length-1)state.frameIndex=0;state.playing=true;state.selectedEvent=null;state.simStart=frames[state.frameIndex].sim_time;state.playStart=performance.now();$('play-toggle').textContent='Ⅱ';$('play-toggle').setAttribute('aria-label','일시 정지');state.raf=requestAnimationFrame(tick);}
  function seek(index){stopPlayback();state.frameIndex=Math.max(0,Math.min(index,state.run.frames.length-1));renderFrame();}
  function setMode(mode){if(mode==='live'&&!state.liveAvailable)return;stopPlayback();stopComparison();state.mode=mode;$('mode-replay').classList.toggle('active',mode==='replay');$('mode-live').classList.toggle('active',mode==='live');text('connection-label',mode==='replay'?'기록 재생':'로컬 실시간');text('mode-explanation',mode==='replay'?'조건을 바꾸면 선택한 기록이 처음부터 재생됩니다.':'새 작업은 로컬 기본 장면으로 실행됩니다. 공개 평가의 조건 파일과는 다릅니다. 버튼을 누르면 새 물리 시뮬레이션을 실행합니다.');notice(mode==='live'?'로컬 실행 준비됨 · 새 작업은 로컬 기본 장면으로 실행됩니다. 공개 평가의 조건 파일과는 다릅니다.':'');if(mode==='replay'&&!state.jobId)updateFilters();else if(mode==='live'&&!state.jobId){++state.requestVersion;resetView('로컬 실행 대기');}setButtonStates();if(state.run)renderComparison();}
  async function startLive(event){event.preventDefault();if(state.mode!=='live'||!state.liveAvailable||state.jobId)return;try{$('start-job').disabled=true;notice('로컬 기본 장면으로 새 작업을 요청하고 있습니다. 공개 평가의 조건 파일과는 다릅니다.');const job=await getJSON('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({fault:$('fault').value,policy:$('policy').value,seed:Number($('seed').value),sku:'SKU-RED-A'})});if(!job.job_id)throw new Error('job_id 누락');state.jobId=job.job_id;state.entry=null;resetView('첫 관측 프레임 대기');setButtonStates();notice(`로컬 기본 장면 시뮬레이션 실행 중 · ${job.job_id} · 공개 평가의 조건 파일과는 다릅니다.`);pollLive();}catch(err){notice(`작업 시작 실패 (${err.message})`);setButtonStates();}}
  async function pollLive(){if(!state.jobId)return;try{const raw=await getJSON(`/api/jobs/${encodeURIComponent(state.jobId)}`);if(!raw||typeof raw!=='object')throw new Error('잘못된 응답');state.runUrl=new URL(raw.run_url||`/runs/${encodeURIComponent(raw.run_id||state.jobId)}/run.json`,document.baseURI).href;state.run=normalizeRun(raw);state.frameIndex=Math.max(0,state.run.frames.length-1);renderRun();if(isTerminal(state.run)){notice(`로컬 시뮬레이션 종료 · ${statusLabel(state.run)}`);state.jobId=null;setButtonStates();return;}}catch(err){notice(`로컬 상태 확인 실패 (${err.message}) · 다음 갱신에서 다시 확인합니다.`);}state.poll=setTimeout(pollLive,500);}
  async function cancelLive(){if(!state.jobId)return;$('cancel-job').disabled=true;try{await getJSON(`/api/jobs/${encodeURIComponent(state.jobId)}/cancel`,{method:'POST'});notice('취소 요청 전달됨 · 서버의 안전 정지 확인을 기다립니다.');}catch(err){notice(`취소 요청 실패 (${err.message})`);$('cancel-job').disabled=false;}}
  async function checkLive(){try{const health=await getJSON('/api/health',{signal:AbortSignal.timeout(2000)});if(health.mode!=='live')return;state.liveAvailable=true;$('mode-live').disabled=false;$('mode-live').title='로컬 서버에서 새 시뮬레이션 실행';$('live-unavailable').hidden=true;}catch{/* Static hosting intentionally has no live API. */}}
  function selectEntry(entry){if(state.mode!=='replay')return;state.entry=entry;const runs=state.records;populateSelect('fault',optionValues('fault',runs),entry.fault);const sameFault=runs.filter(r=>r.fault===entry.fault);populateSelect('policy',optionValues('policy',sameFault),entry.policy);const samePolicy=sameFault.filter(r=>r.policy===entry.policy);populateSelect('seed',optionValues('seed',samePolicy),entry.seed);const candidates=samePolicy.filter(r=>String(r.seed)===String(entry.seed));populateRuns(candidates);$('run-select').value=entry.run_id;loadRun(entry);}
  function renderAggregate(metrics){state.metrics=metrics;renderConditions(metrics);const aggregate=metrics?.aggregate;if(!aggregate||typeof aggregate!=='object')return;const rows=Object.entries(aggregate).filter(([,v])=>v&&typeof v==='object'&&finite(v.n));if(!rows.length)return;$('evaluation-metrics').hidden=false;$('evaluation-metrics').innerHTML=rows.map(([policy,v])=>`<div><span>${escape(label(POLICIES,policy))} · 동결 평가 ${escape(v.n)}건</span><strong>${finite(v.completed)?escape(v.completed)+'건 완료':'—'}${finite(v.completion_rate)?' <small>'+escape(number(v.completion_rate*100,1))+'%</small>':''}</strong></div>`).join('');const intervals = rows.filter(([, result]) => result.completion_seed_cluster95?.length === 2);
    $('confidence-details').hidden = intervals.length === 0;
    $('confidence-values').innerHTML = intervals.map(([policy, result]) => {
      const range = result.completion_seed_cluster95.map(value => number(value * 100, 1)).join('–');
      return `<li>${escape(label(POLICIES, policy))} · ${escape(range)}%</li>`;
    }).join('');
    const contrasts=Array.isArray(metrics.contrasts)?metrics.contrasts:[];if(contrasts.length){$('metrics-contrasts').hidden=false;$('metrics-contrasts').innerHTML='<p>완료율 차이는 뒤 정책 − 앞 정책입니다. 구간은 seed를 묶어 재표집한 95% bootstrap 결과입니다.</p>'+contrasts.map(c=>`<div><span>${escape(label(POLICIES,c.before))} → ${escape(label(POLICIES,c.after))}</span><strong>Δ ${escape(number(c.completion_delta*100,2))} %p · n=${escape(c.n_pairs)}</strong><small>${Array.isArray(c.seed_cluster_bootstrap95)?'95% ['+c.seed_cluster_bootstrap95.map(n=>number(n*100,1)).join(', ')+'] %p · ':''}뒤 정책만 완료 ${escape(c.after_only)} / 앞 정책만 완료 ${escape(c.before_only)} · seed 묶음 ${escape(c.seed_clusters)}</small></div>`).join('');}}
  function renderConditions(metrics){const rows=Array.isArray(metrics?.conditions)?metrics.conditions:[];if(!rows.length)return;$('condition-metrics').hidden=false;$('condition-list').innerHTML=rows.map((r,i)=>`<button type="button" data-condition="${i}"><span>${escape(label(FAULTS,r.fault))} · ${escape(label(POLICIES,r.policy))}</span><strong>${escape(r.completed)} / ${escape(r.n)} 완료 ↗</strong></button>`).join('');}
  function showCondition(index){const condition=state.metrics?.conditions?.[index];if(!condition)return;const runs=(state.catalog?.runs||[]).filter(r=>r.fault===condition.fault&&r.policy===condition.policy&&(!condition.condition_id||r.condition_id===condition.condition_id));const pairs=(state.metrics?.pairs||[]).filter(p=>p.fault===condition.fault&&(!condition.condition_id||p.condition_id===condition.condition_id));const raw=pairs.filter(p=>p[condition.policy+'_run']);$('condition-runs').innerHTML=(runs.length?`<p>이 조건의 대표 재생 기록 (${runs.length}개) · 평가 전체 표본과 구분됩니다.</p>`+runs.map(r=>`<button type="button" data-run="${escape(r.run_id)}">seed ${escape(r.seed)} · ${escape(r.condition_id||r.fault)} · ${escape(statusLabel(r))}<small>${escape(r.run_id)}</small></button>`).join(''):'<p>이 조건은 집계 결과만 제공되며 재생 프레임은 등록되지 않았습니다.</p>')+(raw.length?`<details class="raw-cases"><summary>이 조건의 평가 원문 ${raw.length}건 · 프레임 없음</summary>`+raw.map(p=>{const id=p[condition.policy+'_run'];return `<a href="data/evaluation/${encodeURIComponent(id)}/run.json">seed ${escape(p.seed)} · ${escape(id)} ↗</a>`;}).join('')+'</details>':'');}
  function renderEvidence(payload){const items=Array.isArray(payload)?payload:Array.isArray(payload?.items)?payload.items:Array.isArray(payload?.evidence)?payload.evidence:payload?.title?[payload]:[];if(!items.length)return;$('integration-evidence').hidden=false;$('evidence-items').innerHTML=items.map(item=>`<article><h3>${escape(item.title)}</h3><p>${escape(item.description)}</p><div>${(Array.isArray(item.links)?item.links:[]).map(link=>{const url=resolveFrameUrl(link.url,'./',document.baseURI);return url?`<a href="${escape(url)}">${escape(link.label)} ↗</a>`:'';}).join('')}</div></article>`).join('');}
  async function init(){$('condition-list').addEventListener('click',event=>{const button=event.target.closest('[data-condition]');if(button)showCondition(Number(button.dataset.condition));});$('condition-runs').addEventListener('click',event=>{const button=event.target.closest('[data-run]');if(!button)return;const entry=state.catalog.runs.find(r=>r.run_id===button.dataset.run);if(entry){selectEntry(entry);$('scene-image').scrollIntoView({block:'center',behavior:'smooth'});}});renderSteps(null);fields.filter(id=>id!=='run-select').forEach(id=>$(id).addEventListener('change',()=>updateFilters({autoplay:true})));$('run-select').addEventListener('change',()=>{const entry=state.records.find(r=>r.run_id===$('run-select').value);if(entry&&state.mode==='replay')loadRun(entry,{autoplay:true});});for(const key of ['failure','retry','placement'])$(`jump-${key}`).addEventListener('click',()=>{const e=milestones(state.run)[key];if(e&&state.run.frames.length){showEventDetail(state.run.events.indexOf(e));seek(frameAtTime(state.run.frames,e.sim_time,e));}});for(const side of ['left','right'])$(`compare-${side}-policy`).addEventListener('change',()=>{state.compare[side+'Policy']=$(`compare-${side}-policy`).value;loadComparison();});$('compare-play').addEventListener('click',()=>state.compare.playing?stopComparison():playComparison());$('compare-scrubber').addEventListener('input',()=>{stopComparison();state.compare.time=Number($('compare-scrubber').value);renderComparisonFrame();});$('play-toggle').addEventListener('click',()=>state.playing?stopPlayback():play());$('scrubber').addEventListener('input',event=>{state.selectedEvent=null;seek(Number(event.target.value));});$('speed').addEventListener('change',()=>{state.speed=Number($('speed').value);if(state.playing){stopPlayback();play();}});$('event-list').addEventListener('click',event=>{const button=event.target.closest('[data-event]');if(!button)return;const i=Number(button.dataset.event),e=state.run.events[i];showEventDetail(i);if(state.run.frames.length)seek(frameAtTime(state.run.frames,e.sim_time,e));});$('comparison-rows').addEventListener('click',event=>{const button=event.target.closest('[data-compare]');if(!button||button.disabled)return;const entry=state.pair[Number(button.dataset.compare)];selectEntry(entry);});$('mode-replay').addEventListener('click',()=>setMode('replay'));$('mode-live').addEventListener('click',()=>setMode('live'));$('run-form').addEventListener('submit',startLive);$('cancel-job').addEventListener('click',cancelLive);$('event-detail-toggle').addEventListener('click',()=>{$('event-dialog').showModal();$('event-detail-toggle').setAttribute('aria-expanded','true');});$('close-dialog').addEventListener('click',()=>$('event-dialog').close());$('event-dialog').addEventListener('close',()=>$('event-detail-toggle').setAttribute('aria-expanded','false'));window.addEventListener('resize',renderDetections);window.addEventListener('pagehide',()=>{stopPlayback();stopComparison();clearTimeout(state.poll);});checkLive();getJSON('data/evidence.json').then(renderEvidence).catch(()=>{});try{
    const [catalog, featured] = await Promise.all([getJSON('data/index.json'),
      getJSON('data/featured-run.json').catch(() => null)]);
    if (!Array.isArray(catalog.runs) || !catalog.runs.length) throw new Error('실행 목록 없음');
    state.catalog = catalog;
    if (featured && typeof featured.run_id === 'string' &&
        featured.run_url === `data/runs/${encodeURIComponent(featured.run_id)}/run.json` &&
        !catalog.runs.some(entry => entry.run_id === featured.run_id)) state.featured = featured;
    state.records = state.featured ? [state.featured, ...catalog.runs] : catalog.runs;
    if (catalog.metrics_url) getJSON(catalog.metrics_url).then(renderAggregate).catch(() => {});
    text('dataset-info', `${state.featured ? '현재 모델 1건 · ' : ''}동결 기록 ${catalog.runs.length}건 · ${safe(catalog.source_version).slice(0,12)}`);
    const requestedId = new URL(document.baseURI).searchParams.get('run');
    const requested = state.records.find(entry => entry.run_id === requestedId);
    if (requested) selectEntry(requested);
    else if (state.featured) selectEntry(state.featured);
    else {
      updateFilters();
      if (requestedId === 'featured') notice('현재 모델의 녹화를 불러올 수 없어 동결 기록을 표시합니다.');
    }
  }catch(err){notice(`기록 목록을 불러오지 못했습니다 (${err.message}). data/index.json을 확인하세요.`);clearMedia('검증된 실행 기록 없음');text('final-status','기록 없음');text('dataset-info','데이터 불러오기 실패');$('event-list').innerHTML='<p class="subtle">불러온 이벤트가 없습니다.</p>';fields.forEach(id=>$(id).disabled=true);}}
  init();
})();
