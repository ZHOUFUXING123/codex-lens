const bridge = window.webkit.messageHandlers.ledger;
window.ledgerRefreshAdapter = () => new Promise((resolve,reject)=>{
  window.refreshFailed=reject;
  bridge.postMessage(JSON.stringify({refresh:true, state, light:document.body.classList.contains('light'), scroll:scrollY}));
});
function turnBreakdown(task,zh){
  const node=document.createElement("details");
  node.className='ledger-turns';
  node.innerHTML='<summary>'+(zh?'逐轮用量 · 按 Token 从高到低':'Turns by token count')+'</summary>';
  node.open=true;
  const holder=document.createElement('div');
  holder.className='turn-holder';
  const sorted=[...task.turns].sort((a,b)=>b.total-a.total);
  holder.innerHTML=sorted.map(turn=>`<div class="turn-line"><b>#${turn.index}</b><span>${escapeHTML(turn.date.slice(5))} ${escapeHTML(turn.time)}</span><span>${turn.durationSeconds?Math.round(turn.durationSeconds)+' s':'—'}</span><strong>${formatNumber(turn.total)}</strong></div>`).join('');
  node.appendChild(holder);
  q('.drawer-metrics').after(node);
  drawerFingerprints(task,node);
  document.querySelector('.drawer').scrollTop=0;
}
function desktopReady(){
  const c=EXTERNAL_PAYLOAD.meta.cache;
  const box=document.querySelector('.refresh-popover>p');
  box.textContent=state.language==='zh'?
    `本次扫描 ${c.seconds} 秒。复用 ${c.hits} 份日志，追加 ${c.append} 份，重读 ${c.full} 份。只在本机读取，不调用模型。`:
    `Local scan ${c.seconds}s · ${c.hits} reused, ${c.append} appended, ${c.full} read in full.`;
  if(window.previousView){
    scrollTo(0,previousView.scroll);
    showToast(state.language==='zh'?'已刷新本机用量':'Usage updated');
  }
  bridge.postMessage(JSON.stringify({ready:true,screen:state.screen,records:records.length,tasks:currentMetrics.tasks.length,lang:state.language,range:state.range}));
}

const q=sel=>document.querySelector(sel);
const qa=sel=>Array.from(document.querySelectorAll(sel));
const lang=(cn,en)=>state.language==='zh'?cn:en;
const esc=escape=>String(escape).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const pretty=n=>state.language==='zh'&&n>=10000?(n>=1e8?(n/1e8).toFixed(2)+' 亿':(n/1e4).toFixed(n>=1e6?0:1)+' 万'):formatTokens(n);
// Routes stay stable so deep links, filters and refresh use the same screen IDs.
const sections=[
  {id:'overview',label:['用量总览','Overview']},
  {id:'sessions',label:['任务分析','Tasks'],views:[
    ['sessions','会话排行','Sessions'],['attribution','项目用量','Projects'],['distribution','任务分布','Task map']
  ]},
  {id:'models',label:['模型用量','Model usage'],views:[
    ['models','模型指纹','Models'],['background','后台辅助','Background'],['review','自动审核','Auto Review']
  ]},
  {id:'check',label:['降智检测','Model check']}
];
function setupNavigation(){
  const nav=q('.nav-list');
  // Use a single sidebar and put local views in the existing header.
  const icon={
    overview:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    sessions:'M4 18V9M9 18V5M14 18v-6M19 18V8M3 21h18',
    models:'M3 7L12 2 21 7 12 12Z M3 12L12 17 21 12 M3 17L12 22 21 17',
    check:'M2 12H7L10 4 14 20 17 12H22'
  };
  nav.innerHTML=sections.map(({id})=>'<button class="nav-item" data-target="'+id+'"><svg aria-hidden="true" viewBox="0 0 24 24"><path d="'+icon[id]+'"/></svg><span></span></button>').join('');
  q('.topbar').insertAdjacentHTML('afterbegin','<h1 id="heading"></h1><nav id="view-switch" hidden></nav>');
  $('view-switch').onclick=event=>{
    const button=event.target.closest('[data-view]');
    if(button)navigate(button.dataset.view);
  };
}
function showNavigation(id){
  const section=sections.find(s=>s.id===id||s.views?.some(([key])=>key===id))||sections[0];
  for(const group of sections){
    const item=q('.nav-list [data-target="'+group.id+'"]');
    item.querySelector('span').textContent=lang(...group.label);
    item.classList.toggle('active',section===group);
    if(section===group)item.setAttribute('aria-current','page');
    else item.removeAttribute('aria-current');
  }
  const switcher=$('view-switch');
  const title=lang(...section.label);
  $('heading').textContent=id==='check'?lang('降智检测 · 型号核对','Model check · Consistency'):title;
  $('heading').classList.toggle('visually-hidden-title',!!section.views);
  switcher.hidden=!section.views;
  if(!section.views)return;
  switcher.setAttribute('aria-label',title);
  if(switcher.dataset.group!==section.id){
    switcher.dataset.group=section.id;
    switcher.innerHTML=section.views.map(([key])=>'<button data-view="'+key+'"></button>').join('');
  }
  for(const [key,cn,en] of section.views){
    const btn=switcher.querySelector('[data-view="'+key+'"]');
    btn.textContent=lang(cn,en);
    if(key===id)btn.setAttribute('aria-current','page');
    else btn.removeAttribute('aria-current');
  }
}
function setupDesktop(){
  state.screen=state.screen||'overview';
  state.scale=state.scale||'log';
  setupNavigation();
  setupFingerprints();
  setupChannels();
  const add=(node,where,html)=>q(node).insertAdjacentHTML(where,html);
  q('.brand').onclick=e=>{e.preventDefault();navigate('overview')};
  add('.top-actions','afterbegin','<div class="zoom-controls"><button id="less" title="缩小 Ctrl −">A−</button><button id="normal" title="恢复默认 Ctrl 0">100%</button><button id="more" title="放大 Ctrl +">A+</button></div>');
  for(const [id,delta] of [['less',-1],['normal',0],['more',1]])$(id).onclick=()=>bridge.postMessage(JSON.stringify({zoom:delta}));
  $('normal').textContent=(window.zoomPct||100)+'%';
  add('.filter-controls','beforeend','<button id="filters" class="plain"></button><div id="extra"></div>');
  for(const id of ['project-filter','task-filter','model-filter','reset-filters'])$('extra').append($(id));
  $('filters').onclick=()=>{state.expanded=!state.expanded;filterButton()};
  add('.filter-dock','afterend','<div id="brief"></div><div id="daily"></div>');
  q('.main').insertBefore(q('.tasks-panel'),q('.insights-panel'));
  q('.main').insertBefore(q('.expensive-panel'),q('.insights-panel'));
  q('.main').insertBefore(q('.outlier-panel'),q('.session-grid'));
  add('.expensive-panel .section-head','beforeend','<button id="moreTasks" class="plain"></button>');
  $('moreTasks').onclick=()=>navigate('sessions');
  add('.outlier-panel .section-head','beforeend','<div id="scaleBtns"><button data-axis="log"></button><button data-axis="linear"></button></div>');
  qa('[data-axis]').forEach(b=>b.onclick=()=>{state.scale=b.dataset.axis;renderOutliers(currentMetrics.tasks)});
  add('.outlier-frame','afterend','<div id="point-read" aria-live="polite"></div><div id="point-list"></div>');
  add('.sidebar','beforeend','<div id="fresh"></div>');
  add('.model-card','afterend','<div class="extras"></div>');
  q('.extras').append(q('.composition-panel'),q('.kpi-rail'));
  q('.main').insertBefore(q('.attribution-grid'),q('.diagnostics-grid'));
  new ResizeObserver(()=>{if(!currentMetrics)return;if(state.screen==='distribution')renderOutliers(currentMetrics.tasks);if(state.screen==='overview')renderTimeline()}).observe(q('.main'));
}
function filterButton(){
  const n=[state.project,state.task,state.model].filter(v=>v!=='all').length+Number(!!state.directOnly);
  $('extra').hidden=!state.expanded;
  $('filters').textContent=lang('筛选','Filters')+(n?' · '+n:'')+(state.expanded?'  ▴':'  ▾');
  $('filters').classList.toggle('on',!!n);
}
function navigate(id,top=true){
  state.screen=id;
  document.body.dataset.screen=id;
  showNavigation(id);
  if(top)window.scrollTo({top:0,behavior:'instant'});
  if(currentMetrics&&id==='distribution')renderOutliers(currentMetrics.tasks);
  if(currentMetrics&&id==='overview')renderTimeline();
}
function syncDesktop(){
  filterButton();
  navigate(state.screen,false);
  const m=currentMetrics;
  $('moreTasks').textContent=lang('全部会话','All sessions')+'  →';
  if(!EXTERNAL_PAYLOAD.probe.demo)q('[data-left-metric=burn]').hidden=true;
  if(EXTERNAL_PAYLOAD.probe.demo)q('.brand-copy small').textContent=lang('演示数据','Demo data');
  $('fresh').textContent=lang('更新于 ','Updated ')+new Date(EXTERNAL_PAYLOAD.meta.generatedAt).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
  q('.expensive-panel h2').textContent=lang('用量最高的 5 个会话','Top 5 sessions');
  const best=[...m.tasks].sort((a,b)=>b.total-a.total);
  qa('.expensive-item').forEach((b,i)=>{
    const r=best[i],v=qv=>b.querySelector(qv);
    v('.expensive-value strong').textContent=pretty(r.total);
    v('.expensive-copy small').textContent=lang(r.count+' 轮',r.count+' turns')+' · '+shortModel(r.model);
    b.insertAdjacentHTML('beforeend','<div class="amount"><i style="width:'+100*r.total/best[0].total+'%"></i></div>');
  });
  const change=changeRate(m.total,previousMetrics.total);
  const compare=Number.isFinite(change)?lang('较上期 ','vs. prior ')+(change>0?'+':'')+formatPercent(change*100):lang('本期记录','This period');
  $('brief').innerHTML='<div class="sum"><span>'+lang('主任务 Token','Task tokens')+'</span><strong title="'+formatNumber(m.total)+'">'+pretty(m.total)+'</strong><div>'+compare+'</div></div><button id="counts"><span>'+lang('活跃会话','Sessions')+'</span><strong>'+m.taskCount+'</strong><div>'+lang('共 '+formatNumber(m.turns)+' 轮',formatNumber(m.turns)+' turns')+'</div></button><div id="fiveRing"></div><div id="weekRing"></div>';
  $('counts').onclick=()=>navigate('sessions');
  drawQuota();
  fingerprintView();
  renderChannels();
  renderCheck();
  q('.outlier-panel h2').textContent=lang('任务效率分布','Task efficiency map');
  q('.outlier-panel .section-head p').textContent=lang('横轴为 Token 总量，纵轴为缓存命中率。橙色为用量前五，圆点越大，轮次越多。','Tokens vs. cache hit rate. Larger dots indicate more turns.');
  $('sort-tasks').textContent=lang('Token 总量','Total tokens')+(state.descending?' ↓':' ↑');
  q('.insights-panel .section-head p').textContent='';
  $('model-title').textContent=lang('模型用量与速度','Model usage and speed');
  $('speed-footnote').textContent=lang('输出速率按整轮耗时计算，含工具执行和等待。','Output rate includes tool time and waiting.');
  if(state.leftMetric==='burn'&&!m.models.some(x=>hasCreditRate(x.model)))$('left-ranking').textContent=lang('当前模型暂无可用费率。','No rate available for these models.');
  $('task-details-title').textContent=lang('按会话查看','Sessions');
  $('task-count').textContent=' · '+m.taskCount;
}
function drawQuota(){
  for(const [k,name] of [['five',lang('5 小时额度','5-hour quota')],['week',lang('账户周额度','Weekly quota')]]){
    const w=quotaSnapshot[k],ok=w&&Number.isFinite(w.used)&&!w.stale&&(!w.resetsAt||Date.parse(w.resetsAt)>Date.now()),used=ok?w.used:0;
    if(!ok&&k==='five'){
      const hit=currentMetrics.cacheRate;
      $('fiveRing').innerHTML='<div class="ring" style="--fill:'+((hit||0)*100)+'%;--ink:#5175e8"><b>↺</b></div><div><span>'+lang('缓存命中率','Cache hit')+'</span><strong>'+(hit===null?'—':formatPercent(hit*100))+'</strong><div>'+lang('已缓存 ','Cached ')+pretty(currentMetrics.cached)+'</div></div>';
      $('fiveRing').title=lang('没有 5 小时额度快照','No 5-hour snapshot');
      continue;
    }
    const d=new Date(w?.resetsAt);
    const reset=ok&&isFinite(d)?(k==='week'?(d.getMonth()+1)+'/'+d.getDate()+' ':'')+d.toTimeString().slice(0,5)+lang(' 重置',' reset'):lang('暂无重置时间','No reset data');
    $(k+'Ring').innerHTML='<div class="ring" style="--fill:'+used+'%;--ink:'+(used>=85?'#e18034':k==='week'?'#0e998b':'#5175e8')+'"><b>'+(ok?lang(k==='week'?'7 天':'5 h',k==='week'?'7d':'5h'):'—')+'</b></div><div><span>'+name+'</span><strong>'+(ok?lang('已用 ','Used ')+formatPercent(used,0):lang('暂无快照','Unavailable'))+'</strong><div>'+reset+'</div></div>';
    $(k+'Ring').title=lang('账户快照，独立于时间筛选','Account snapshot, independent of date filters')+' · '+new Date(EXTERNAL_PAYLOAD.quota?.observedAt||EXTERNAL_PAYLOAD.meta.generatedAt).toLocaleString();
  }
}
setInterval(()=>{if(document.getElementById('fiveRing'))drawQuota()},15000);
function renderTimeline(){
  if(!currentMetrics||state.screen!=='overview')return;
  const bounds=rangeBounds(),days=dateRange(...bounds),prev=dateRange(...calculatePreviousPeriod(bounds));
  const totals=rows=>rows.reduce((a,r)=>{a[r.date]=(a[r.date]||0)+r.total;return a},{});
  const now=totals(filteredRecords),past=totals(previousRecords);
  const high=Math.max(...days.map(d=>now[d]||0),1),n=days.length;
  const dense=n>Math.max(4,Math.floor(($('daily').clientWidth-56)/94));
  const step=Math.max(1,Math.ceil(n*85/Math.max(260,$('daily').clientWidth-70)));
  $('daily').innerHTML='<div class="dayHead"><h2>'+lang('每日用量','Daily tokens')+'</h2><span id="dayRead"></span></div><div class="bars">'+(currentMetrics.total?days.map((d,i)=>{
    const value=now[d]||0;
    return '<button data-day="'+i+'" aria-label="'+d+' · '+formatNumber(value)+'"><div class="pillar '+(high===value?'peak':'')+'" style="height:'+Math.max(value?1:0,value/high*100)+'%">'+(!dense&&value?'<b>'+pretty(value)+'</b>':'')+'</div><span>'+((i%step===Math.floor((Math.min(n,step)-1)/2)&&i+Math.floor(step/2)<n)?d.slice(5).replace('-','/'):'')+'</span></button>';
  }).join(''):'<p>'+t('noData')+'</p>')+'</div>';
  const rest=()=>{$('dayRead').textContent=lang('日均 ','Avg. ')+pretty(currentMetrics.burnRate)+' tokens'};
  rest();
  qa('[data-day]').forEach(b=>{
    const i=+b.dataset.day,d=days[i];
    b.onmouseenter=b.onfocus=()=>{$('dayRead').textContent=d.slice(5)+'  '+pretty(now[d]||0)+'  ·  '+lang('上期 ','Prior ')+pretty(past[prev[i]]||0)};
    b.onmouseleave=b.onblur=rest;
    b.onclick=()=>{state.range='custom';$('start-date').value=$('end-date').value=state.start=state.end=d;state.page=0;syncRangeControls();render()};
  });
}
function renderOutliers(tasks){
  if(state.screen!=='distribution')return;
  qa('[data-axis]').forEach(b=>{b.classList.toggle('on',b.dataset.axis===state.scale);b.textContent=b.dataset.axis==='log'?lang('对数','Log'):lang('线性','Linear')});
  const chart=$('outlier-chart'),W=Math.max(320,Math.floor(q('.outlier-frame').clientWidth)-4),H=355,l=79,r=W-64,top=25,h=275;
  chart.setAttribute('viewBox','0 0 '+W+' '+H);
  const sorted=[...tasks].sort((a,b)=>b.total-a.total),max=sorted[0]?.total||1;
  const log=state.scale==='log',floor=Math.floor(Math.log10(Math.max(1,sorted.at(-1)?.total||1))),cap=Math.max(floor+1,Math.ceil(Math.log10(max)));
  const pos=v=>l+(r-l)*(log?(Math.log10(Math.max(v,1))-floor)/(cap-floor):v/max);
  const count=Math.max(2,Math.min(7,Math.floor((r-l)/115)));
  const ticks=log?Array.from({length:cap-floor+1},(_,i)=>10**(floor+i)).filter((_,i)=>i%Math.ceil((cap-floor)/count)===0):Array.from({length:count+1},(_,i)=>max*i/count);
  const low=Math.max(0,Math.floor((Math.min(...tasks.map(t=>t.cacheRate),.9)-.02)*10)*10);
  let svg='';
  for(let i=0;i<=4;i++){
    const y=top+h*i/4;
    svg+='<path class="gridline" d="M'+l+' '+y+'H'+r+'"/><text x="'+(l-16)+'" y="'+(y+5)+'" text-anchor="end">'+(100-(100-low)*i/4)+'%</text>';
  }
  for(const v of ticks){
    const x=pos(v);
    svg+='<path class="gridline" d="M'+x+' '+top+'v'+h+'"/><text x="'+x+'" y="339" text-anchor="middle">'+pretty(v)+'</text>';
  }
  const tap=(i)=>{const a=sorted[i];return '<b>'+esc(a.task)+'</b><span>'+pretty(a.total)+' tokens</span><span>'+lang('命中 ','Cache ')+formatPercent(a.cacheRate*100)+'</span><span>'+lang(a.count+' 轮',a.count+' turns')+'</span>'};
  sorted.forEach((a,i)=>{
    const y=top+h*(100-a.cacheRate*100)/(100-low);
    svg+='<circle tabindex="0" role="button" aria-label="'+esc(a.task)+'" data-pt="'+i+'" class="spot '+(i<5?'hot':'')+'" cx="'+pos(a.total)+'" cy="'+y+'" r="'+Math.min(12,4+Math.sqrt(a.count))+'"/>';
  });
  chart.innerHTML=svg;
  $('point-read').innerHTML=sorted.length?tap(0):t('noData');
  $('point-list').innerHTML=sorted.slice(0,5).map((a,i)=>'<button data-pt="'+i+'"><i>'+(i+1)+'</i>'+tap(i)+'</button>').join('');
  qa('[data-pt]').forEach(b=>{
    const i=+b.dataset.pt;
    b.onclick=()=>openTask(sorted[i].taskId);
    b.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();b.onclick()}};
    b.onpointerenter=b.onfocus=()=>{
      $('point-read').innerHTML=tap(i);
      qa('[data-pt].chosen').forEach(x=>x.classList.remove('chosen'));
      qa('[data-pt="'+i+'"]').forEach(x=>x.classList.add('chosen'));
    };
  });
}

const fpPalette=['#a36180','#0b9987','#e19727','#9455d3','#ce5074','#338eae','#999844','#167d93','#ce6a2b','#3e66d2'];
const fpColor=id=>id==='unknown'?'#8795a5':fpPalette[MODELS.indexOf(id)%fpPalette.length];
const fpName=id=>id==='unknown'?lang('未标记','Unknown'):id;
const fpPercent=(n,total)=>!total?'—':n>0&&n/total<.001?'<0.1%':formatPercent(100*n/total,1);
const fpDot=id=>`<i class="fp-dot" style="background:${fpColor(id)}"></i>`;
const fpNumber=n=>`<span title="${formatNumber(n)} tokens">${pretty(n)}</span>`;
function fpGroup(rows){
  const g=new Map();
  for(const r of rows){
    if(!g.has(r.model))g.set(r.model,{id:r.model,total:0,direct:0,context:0,cached:0,input:0,output:0,snap:0,first:r.date,last:r.date,sessions:new Set()});
    const a=g.get(r.model);
    a.total+=r.total;a.cached+=r.cached;a.input+=r.input;a.output+=r.output;
    a.sessions.add(r.taskId);a.last=r.date;
    if(r.modelSource==='request')a.direct+=r.total;
    if(r.modelSource==='context')a.context+=r.total;
    if(r.usageSource==='snapshot')a.snap+=r.total;
  }
  return [...g.values()].sort((a,b)=>b.total-a.total);
}
let fpHistory;
function setupFingerprints(){
  fpHistory=fpGroup(records);
  q('.filter-controls .segmented').insertAdjacentHTML('beforeend','<button data-range="history"></button>');
  q('.filter-controls').insertAdjacentHTML('beforeend','<button class="plain" id="fp-clear"></button>');
  q('.model-card').insertAdjacentHTML('beforebegin','<section class="panel" id="fp-detail"></section>');
  $('fp-clear').onclick=()=>{state.model='all';state.directOnly=false;$('model-filter').value='all';state.page=0;populateTaskOptions();render()};
}
function fpDrill(id){
  state.model=id;$('model-filter').value=id;
  state.page=0;state.search='';$('task-search').value='';state.descending=true;
  populateTaskOptions();state.screen='sessions';render();navigate('sessions');
}
function fpStrip(rows,total){
  if(!total)return '';
  return '<div class="fp-strip" aria-hidden="true">'+rows.map(a=>`<i style="width:${a.total*100/total}%;background:${fpColor(a.id)}"></i>`).join('')+'</div>';
}
function fingerprintView(){
  const groups=fpGroup(filteredRecords), total=currentMetrics.total;
  const history=q('[data-range="history"]');history.textContent=lang('全部历史','All time');
  const clear=$('fp-clear');
  clear.hidden=!state.directOnly&&state.model==='all';
  clear.textContent=[state.model!=='all'?fpName(state.model):'',state.directOnly?lang('仅直接标记','Direct only'):''].filter(Boolean).join(' · ')+'  ×';
  clear.title=lang('清除模型和来源筛选','Clear model and source filters');
  const count=lang(`本期 ${groups.length} / 历史 ${fpHistory.length}`,`${groups.length} in view / ${fpHistory.length} all time`);
  let teaser=$('fp-brief');
  if(!teaser){
    $('brief').insertAdjacentHTML('afterend','<button id="fp-brief" class="panel"></button>');
    teaser=$('fp-brief');teaser.onclick=()=>navigate('models');
  }
  teaser.innerHTML=`<div class="fp-title"><strong>${lang('主任务模型','Task models')}</strong><span>${count}　→</span></div>
    <div class="fp-key">${groups.slice(0,4).map(a=>`<span>${fpDot(a.id)}${esc(fpName(a.id))} <b>${fpPercent(a.total,total)}</b></span>`).join('')||t('noData')}${groups.length>4?' +'+(groups.length-4):''}</div>${fpStrip(groups,total)}`;
  const agentTotal=sum(filteredRecords.filter(r=>r.agent),'total');
  if(agentTotal)teaser.querySelector('.fp-key').insertAdjacentHTML('beforeend','<span>'+lang('其中子 Agent ','Includes subagents ')+fpNumber(agentTotal)+' Token</span>');
  const unseen=fpHistory.filter(x=>!groups.some(a=>a.id===x.id));
  const label=lang('点击模型查看会话','Select a model to see its sessions');
  const card=a=>{
    const attribution=!a.context&&!a.direct?lang('未标记','Unknown'):!a.context?lang('请求直接标记','Direct label'):!a.direct?lang('上下文推定','Context only'):lang('含推定','Mixed sources');
    const foot=a.id==='codex-auto-review'?lang('自动审核标识，底层模型未披露','Auto-review alias; underlying model unavailable'):attribution;
    return `<article class="fp-row">
      <button class="fp-open" data-model-open="${esc(a.id)}" title="${label}">
        <span>${fpDot(a.id)}<b>${esc(fpName(a.id))}</b></span>
        <span class="fp-small">${a.sessions.size} ${lang('个会话','sessions')}</span>
        <strong>${fpNumber(a.total)}</strong><strong class="fp-pct">${fpPercent(a.total,total)}</strong><span aria-hidden="true">→</span>
      </button>
      <details><summary>${foot}　·　${lang('查看构成','Breakdown')}</summary>
        <div class="fp-numbers">${[[lang('缓存输入','Cached input'),a.cached],[lang('非缓存输入','Uncached input'),a.input-a.cached],[lang('输出','Output'),a.output],[lang('直接标记','Direct label'),a.direct],[lang('上下文推定','From context'),a.context],[lang('最后使用','Last seen'),a.last]].map(([k,v])=>`<div>${k}<b>${typeof v==='string'?esc(v):fpNumber(v)}</b></div>`).join('')}</div>
        ${a.snap?'<p>'+lang('其中 '+pretty(a.snap)+' Token 来自旧式用量快照。',pretty(a.snap)+' tokens from legacy snapshots.')+'</p>':''}
      </details></article>`
  };
  $('fp-detail').innerHTML=`<div class="fp-title"><h2>${lang('哪些模型用了主任务 Token','Task tokens by model')}</h2><span>${count}</span></div>
    ${fpStrip(groups,total)}<div class="fp-title fp-hint"><span>${label}</span><label><input id="fp-direct" type="checkbox" ${state.directOnly?'checked':''}> ${lang('仅看请求直接标记','Direct labels only')}</label></div>
    ${groups.map(card).join('')||'<p>'+t('noData')+'</p>'}
    ${agentTotal?'<p>'+lang('其中子 Agent ','Includes subagents ')+fpNumber(agentTotal)+' Token</p>':''}
    ${unseen.length?`<div class="fp-inactive"><div class="fp-title"><button id="fp-toggle" class="plain" aria-expanded="false">▸ ${lang('其他历史模型','Other historical IDs')} · ${unseen.length}</button><button class="plain" id="fp-all">${lang('查看全部历史','Show all history')} →</button></div>${unseen.map(a=>`<div>${fpDot(a.id)}<b>${esc(fpName(a.id))}</b><span>${lang('历史累计 ','All time ')}${fpNumber(a.total)}</span><span>${lang('最后使用 ','Last seen ')}${esc(a.last)}</span></div>`).join('')}</div>`:''}
    <p class="fp-note">${lang('按本机日志中的模型标识归类。请求未写明模型时，按当轮上下文推定。占比包含缓存输入，不代表订阅额度扣减。','Local model IDs, with context fallback for missing labels. Shares include cached input and do not measure quota charges.')}</p>`;
  $('fp-direct').onchange=e=>{state.directOnly=e.target.checked;state.page=0;render()};
  if($('fp-toggle'))$('fp-toggle').onclick=e=>{
    const open=q('.fp-inactive').classList.toggle('open');
    e.target.setAttribute('aria-expanded',String(open));
    e.target.textContent=(open?'▾':'▸')+e.target.textContent.slice(1);
  };
  if($('fp-all'))$('fp-all').onclick=()=>{state.directOnly=false;state.project=state.task=state.model='all';$('model-filter').value=$('project-filter').value='all';populateTaskOptions();history.click()};
  qa('[data-model-open]').forEach(btn=>btn.onclick=()=>fpDrill(btn.dataset.modelOpen));
}
function drawerFingerprints(task,node){
  const rows=filteredRecords.filter(r=>r.taskId===task.taskId);
  const grouped=fpGroup(rows);
  node.insertAdjacentHTML('beforebegin','<div class="fp-drawer"><h3>'+lang('模型指纹','Model fingerprints')+'</h3>'+fpStrip(grouped,task.total)+grouped.map(a=>`<div>${fpDot(a.id)}<b>${esc(fpName(a.id))}</b><span>${fpNumber(a.total)} · ${fpPercent(a.total,task.total)}</span></div>`).join('')+'</div>');
  const turns=new Map();
  for(const r of rows){
    if(!turns.has(r.turnId))turns.set(r.turnId,[]);
    turns.get(r.turnId).push(r);
  }
  const sorted=[...task.turns].sort((a,b)=>b.total-a.total);
  node.querySelectorAll('.turn-line').forEach((line,i)=>{
    const events=turns.get(sorted[i].turnId)||[];
    const models=fpGroup(events);
    const calls=events.filter(r=>r.usageSource==='request').length;
    const agents=sum(events.filter(r=>r.agent),'total');
    const detail=lang(formatNumber(calls)+' 次请求',formatNumber(calls)+' requests')+(events.length>calls?lang(' · 含旧快照',' · legacy snapshots'):'')+(agents?lang(' · 其中子 Agent ',' · Includes subagents ')+pretty(agents)+' Token':'');
    line.insertAdjacentHTML('beforeend','<div class="fp-turn"><b>'+detail+'</b>'+models.map(a=>`<span>${fpDot(a.id)}${esc(fpName(a.id))}${a.context?lang('（含推定）',' (inferred)'):''}${models.length>1?' · '+pretty(a.total):''}</span>`).join('')+'</div>');
  });
}

function setupChannels(){
  $('fp-detail').insertAdjacentHTML('afterend','<section class="panel channel" id="sources"></section><section id="background" class="channel"></section><section id="review" class="channel"></section><section id="check" class="channel"></section>');
  q('.main').addEventListener('click',ev=>{
    const b=ev.target.closest('[data-jump]');
    if(b)navigate(b.dataset.jump);
  });
}
function splitBy(rows,key){
  const groups=new Map();
  for(const r of rows){
    const id=r[key];
    if(!groups.has(id))groups.set(id,{id,total:0,count:0});
    const a=groups.get(id);a.total+=r.total;a.count++;
  }
  return [...groups.values()].sort((a,b)=>b.total-a.total);
}
function renderChannels(){
  const x=EXTERNAL_PAYLOAD.supplement,c=EXTERNAL_PAYLOAD.meta.cache;
  const [start,end]=rangeBounds(),within=r=>r.date>=start&&r.date<=end;
  const success=x.background.filter(r=>within(r)&&r.status==='success');
  const other=x.background.filter(r=>within(r)&&r.status!=='success');
  const checks=x.review.filter(within), dup=x.duplicates.filter(within), unsure=x.unverified.filter(within);
  const total=rows=>rows.reduce((n,r)=>n+r.total,0),num=formatNumber;
  const models=rows=>splitBy(rows,'model').map(a=>esc(fpName(a.id))).join(' · ');
  const assist=lang('后台辅助','Background'),auto=lang('自动审核','Auto Review');
  const noPlan=lang('ChatGPT 登录下不扣套餐额度','Free with ChatGPT sign-in');
  const empty=lang('所选日期没有独立用量记录','No separate usage records for these dates');
  const barRows=(groups,labels={},base=0)=>{
    const max=base||Math.max(...groups.map(a=>a.total),1);
    return groups.map(a=>'<div class="ch-row"><div><b>'+esc(Object.hasOwn(labels,a.id)?labels[a.id]:a.id)+'</b><span>'+num(a.count)+lang(' 次',' calls')+'</span><strong>'+num(a.total)+'</strong></div><div class="ch-track"><i style="width:'+100*a.total/max+'%"></i></div></div>').join('')||'<p>'+empty+'</p>';
  };
  const features={thread_title:lang('会话标题','Title'),thread_summary:lang('会话摘要','Summary'),thread_description:lang('会话描述','Description')};
  const tiles=[[assist,success,'background'],[auto,checks,'review']];
  const headline=(rows,name,caption)=>{
    const input=sum(rows,'input'),cached=sum(rows,'cached');
    return '<div class="panel ch-head"><h2>'+name+'</h2><p>'+caption+'</p><div class="ch-totals">'+
      [[lang('独立记录','Records'),num(rows.length)],['Token',rows.length?num(total(rows)):'—'],[lang('输入缓存率','Input cache hit'),input?fpPercent(cached,input):'—']].map(([a,b])=>'<div>'+a+'<strong>'+b+'</strong></div>').join('')+'</div></div>';
  };
  const panel=(title,content)=>'<div class="panel"><h2>'+title+'</h2>'+content+'</div>';
  const byDay=rows=>rows.length?'<details class="panel"><summary>'+lang('每日明细','Daily breakdown')+'</summary>'+barRows(splitBy(rows,'date').sort((a,b)=>b.id.localeCompare(a.id)))+'</details>':'';
  const detail=rows=>rows.length?'<div class="ch-parts">'+[[lang('缓存输入','Cached input'),sum(rows,'cached')],[lang('非缓存输入','New input'),sum(rows,'input')-sum(rows,'cached')],[lang('输出','Output'),sum(rows,'output')]].map(([k,v])=>'<span>'+k+' <b>'+num(v)+'</b></span>').join('')+'</div>':'';
  const status=x.desktop.available?'':lang('桌面日志不可用。','Desktop logs unavailable. ');
  $('background').innerHTML=headline(success,models(success)||assist,status+lang('仅统计有时间戳的成功调用。按日期筛选，单独展示，不推算套餐用量。','Dated successful calls only. Separate from tasks and quota.'))+
    panel(lang('后台用途 · Token','Tokens by feature'),barRows(splitBy(success,'feature'),features,total(success))+detail(success))+
    (new Set(success.map(r=>r.model)).size>1?panel(lang('按模型','By model'),barRows(splitBy(success,'model'))):'')+
    (other.length?'<details class="panel"><summary>'+lang('空结果与错误 · 已单列','Empty results and errors · excluded')+'　'+num(total(other))+' Token</summary>'+barRows(splitBy(other,'status'),{empty:lang('空结果','Empty'),error:lang('错误','Error')})+'</details>':'')+byDay(success);
  $('review').innerHTML=headline(checks,'Auto Review　·　'+auto.replace('Auto Review','Guardian'),noPlan+lang('。审核会反复读取操作上下文，缓存输入已包含在总数里。','. Repeated safety checks reuse context. Cached input is included once.'))+
    panel(lang('审核请求 · Token','Review requests · Tokens'),barRows(splitBy(checks,'model'))+detail(checks))+
    panel(lang('已排除的记录','Excluded records'),'<p>'+lang('重复快照或副本','Duplicates')+'　<b>'+num(dup.length)+lang(' 条',' records')+'　·　'+num(total(dup))+' Token</b></p>'+
    (unsure.length?'<p>'+lang('缺少独立请求，待核实','Unverified snapshots')+'　'+num(unsure.length)+'　·　'+num(total(unsure))+' Token</p>':'')+
    '<p>'+lang('先按响应 ID 去重。新审核线程的首条快照与其他线程先前请求的五项用量完全一致时，只保留原请求。','Response IDs are counted once. An initial snapshot matching all five values of a prior request in another review thread is excluded.')+'</p>')+byDay(checks);
  const signals=[...new Set(x.runtime.filter(within).map(r=>r.model))].map(v=>esc(fpName(v))).join(' · ');
  const coverage=EXTERNAL_PAYLOAD.meta.coverage;
  const warnings=(c.failedArchives||0)+(c.unreadable||0)+coverage.malformedLines+(x.desktop.unreadable||0)+x.desktop.bad;
  $('sources').innerHTML='<h2>'+lang('其他模型记录','Other model records')+'</h2><p>'+lang('以下仅跟随日期，不计入主任务占比。','Date filter only. Excluded from task shares.')+'</p>'+
    tiles.map(([name,rows,id])=>'<button data-jump="'+id+'"><b>'+name+'</b><span>'+(models(rows)||'—')+'</span><strong>'+(rows.length?fpNumber(total(rows)):'—')+' →</strong></button>').join('')+
    (signals?'<p>'+lang('运行日志另见 ','Runtime also observed ')+signals+lang('。仅有累计值的记录不相加。','. Cumulative counters excluded.')+'</p>':'')+
    '<details><summary>'+lang('数据覆盖与缺口','Data coverage')+'　·　'+num(coverage.filesSeen)+lang(' 份会话日志',' session files')+(warnings||x.missing.length||!x.desktop.available?'　⚠':'')+'</summary>'+
    '<p>'+lang('含压缩历史 ','Compressed files ')+num((c.archives||0)-(c.failedArchives||0))+lang(' 份，无法读取的文件或行 ',' · Unreadable files or lines ')+warnings+lang('。同名目录已按路径指纹区分。','. Matching folder names split by local path fingerprint.')+'</p>'+
    (x.missing.length||!x.desktop.available?'<p>'+lang('不可用的数据源 ','Unavailable ')+x.missing.concat(x.desktop.available?[]:['desktop']).join(', ')+'</p>':'')+
    (x.history.length?'<p>'+lang('以下历史线程仅有索引，缺少可核对的用量明细。全历史列示，不加入合计。','Indexed threads without usage records, all time. Excluded.')+'</p>'+x.history.map(a=>'<div class="ch-missing">'+esc(fpName(a.model))+'<b>'+num(a.count)+lang(' 个线程',' threads')+'</b></div>').join(''):'')+'</details>';
}

let probePending=false, probeReport=null;
function compareRequest(r){
  if(r.agent)return 'agent';
  if(r.rerouted)return 'route';
  if(r.modelSource!=='request'||!r.expected)return 'unknown';
  if(r.model!==r.expected)return 'model';
  if(r.reportedEffort&&r.effort&&r.effort!==r.reportedEffort)return 'effort';
  return 'match';
}
function renderCheck(){
  const probe=EXTERNAL_PAYLOAD.probe;
  const ordered=filteredRecords.filter(r=>!r.agent).sort((a,b)=>recordEpoch(b)-recordEpoch(a));
  const flagged=ordered.filter(r=>['route','model','effort'].includes(compareRequest(r)));
  const matched=ordered.filter(r=>compareRequest(r)==='match').length;
  const unknown=ordered.length-flagged.length-matched;
  const latest=ordered[0],target=latest?.expected||'',effort=latest?.effort||'';
  const chosen=probe.efforts.includes(effort)?effort:'high';
  const can=probe.available&&!probe.demo&&!probe.custom&&probe.models.includes(target);
  const disabledReason=probe.demo?lang('演示模式不发送请求。','Live sampling is disabled in demo mode.'):
    probe.custom?lang('自定义 CODEX_HOME 下仅支持离线评分。','Custom CODEX_HOME uses offline scoring only.'):
    !probe.available && probe.models.length?lang('数字抽检需要 Node.js 24，安装后请重启应用。','For numerical checks install Node.js 24 and reopen the app.'):
    !probe.available?lang('抽检可选。请安装 Node.js 24 并运行 python3 scripts/install_fingerprint.py。','Optional. Install Node.js 24 and run python3 scripts/install_fingerprint.py.'):
    lang('指纹库没有相应型号。','No supported target in this selection.');
  const status=flagged.length?lang('发现记录差异','Review differences'):matched?lang('设置与记录的型号一致','Recorded models match'):lang('可核对记录不足','Insufficient evidence');
  const metric=(a,b)=>'<div>'+a+'<strong>'+esc(b)+'</strong></div>';
  const reasons={model:lang('型号不同','Model differs'),route:lang('发生改路','Rerouted'),effort:lang('档位不同','Effort differs')};
  const heading=lang('最近一次主请求','Latest main request');
  const differences=flagged.length?'<details><summary>'+lang('查看近期差异','Inspect differences')+'</summary>'+flagged.slice(0,12).map(r=>'<button class="issue plain" data-issue="'+esc(r.taskId)+'">'+esc(r.date+' '+r.time)+'　'+reasons[compareRequest(r)]+'　'+esc(compareRequest(r)==='effort'?r.effort+' → '+r.reportedEffort:(r.expected||'—')+' → '+r.model)+'　↗</button>').join('')+'</details>':'';
  const saved=[...document.querySelectorAll('#sample-input textarea')].map(el=>el.value);
  const wasOpen=$('sample-input')?.open;
  $('check').innerHTML='<div id="check-summary" class="panel"><h2><i class="check-dot '+(flagged.length?'attention':matched?'good':'')+'"></i>'+status+'</h2>'+
    '<p>'+lang('按当前筛选核对主请求，跳过子 Agent。日志只能核对型号与改路，无法证明实际算力。','Checks main requests, excluding subagents. Logs cannot establish compute or quality.')+'</p>'+
    '<div class="ch-totals">'+metric(lang('一致','Matched'),formatNumber(matched))+metric(lang('差异或改路','Differences'),formatNumber(flagged.length))+metric(lang('信息不足','Unknown'),formatNumber(unknown))+'</div>'+
    (latest?'<div class="ch-parts"><b>'+heading+'　'+esc(latest.date+' '+latest.time)+'</b><span>'+lang('设置 ','Set ')+esc(target||'—')+'　→　'+lang('记录 ','Reported ')+esc(latest.modelSource==='request'?latest.model:'—')+'</span><span>'+lang('设置档位 ','Set effort ')+esc(effort||'—')+'</span></div>':'')+differences+'</div>'+
    '<div class="panel"><h2>'+lang('手动抽检','Manual check')+'　·　Dubias</h2>'+
    '<p>'+lang('用 3 道数字题对照本机指纹库。只发题目，不携带原对话。会消耗套餐额度，不自动重试。','Three separate numeric prompts. Uses quota, without chat history or automatic retries.')+'</p>'+
    '<div class="ch-parts"><b>'+esc(target||lang('未找到设置型号','No target'))+'</b><span>'+lang('抽检档位 ','Test effort ')+esc(chosen)+'</span><button id="probe-run" class="plain" '+(!can?'disabled':'')+'>'+lang('发起 3 次抽检','Send 3 probes')+'</button></div>'+
    (can&&effort!==chosen?'<p>'+lang('原档位无法直接复现，独立抽检使用 high。','Original mode unavailable. Probes use high.')+'</p>':'')+
    (!can?'<p>'+disabledReason+'</p>':'')+
    '<div id="probe-result" role="status"></div><details id="sample-input"><summary>'+lang('已有数字样本？在本机评分','Score existing samples offline')+'</summary>'+
    '<p>'+lang('按 301、317、329 个数字的题目顺序粘贴，取值 1 到 355。不发送请求。','Paste 301, 317 and 329 numbers respectively, each from 1 to 355. No requests.')+'</p>'+
    [301,317,329].map(n=>'<textarea maxlength="8000" placeholder="'+n+lang(' 个数字',' numbers')+'"></textarea>').join('')+
    '<button class="plain" id="probe-local">'+lang('本地评分','Score offline')+'</button></details></div>';
  qa('#check [data-issue]').forEach(el=>el.onclick=()=>openTask(el.dataset.issue));
  if(wasOpen)$('sample-input').open=true;
  qa('#sample-input textarea').forEach((el,i)=>el.value=saved[i]||'');
  $('probe-run').dataset.allowed=can?'yes':'no';
  const start=(ev,mode)=>{
    if(!ev.isTrusted||probePending)return;
    if(mode==='manual'&&!can)return;
    probeUpdate({progress:0,offline:mode==='offline'});
    bridge.postMessage(JSON.stringify({probe:mode,model:target,effort:chosen,
      samples:mode==='offline'?qa('#sample-input textarea').map(el=>el.value):undefined}));
  };
  $('probe-run').onclick=e=>start(e,'manual');
  $('probe-local').onclick=e=>start(e,'offline');
  probeUpdate(probeReport||probe.last||{});
}
function probeUpdate(info){
  probeReport=info;
  probePending='progress' in info;
  $('probe-local').disabled=probePending||!EXTERNAL_PAYLOAD.probe.available;
  $('probe-run').disabled=probePending||$('probe-run').dataset.allowed!=='yes';
  $('refresh-button').disabled=probePending;
  const box=$('probe-result');
  const tokens=info.tokens?' · '+formatNumber(info.tokens)+' Token':'';
  if(probePending){
    box.innerHTML=info.offline?lang('本地评分中…','Scoring locally…'):lang('抽检完成 ','Completed ')+info.progress+' / 3　<button class="plain" id="probe-stop">'+lang('停止','Stop')+'</button>';
    if($('probe-stop'))$('probe-stop').onclick=()=>bridge.postMessage(JSON.stringify({probe:'stop'}));
  }else if(info.error){
    const messages={cli:lang('未找到 Codex CLI','CLI unavailable'),engine:lang('评分组件不可用','Scorer unavailable'),model:lang('型号或档位不支持','Unsupported target'),cancelled:lang('已停止，已发出的请求可能产生用量','Stopped. Sent requests may count.'),request:lang('请求未完成，请检查 CLI 登录及型号。没有自动重试。','Incomplete. Check CLI sign-in and model. No retry.'),samples:lang('没有得到 3 组有效且不同的数字，暂不判断。','Three distinct valid numeric samples required.')};
    box.textContent=(messages[info.error]||messages.engine)+tokens;
  }else if(info.top?.length){
    const [a,b]=info.top;
    const enough=Number.isFinite(a.score)&&Number.isFinite(b?.score)&&a.score>=.75&&a.score-b.score>=.40&&EXTERNAL_PAYLOAD.probe.models.includes(info.model);
    const verdict=!enough?lang('证据不足','Inconclusive'):a.name===info.model?lang('样本接近目标','Similar to target'):lang('样本更接近其他型号，建议复核','Closer to another candidate. Verify separately.');
    box.innerHTML='<b>'+verdict+'</b><p>'+esc(info.model||'—')+' · '+(info.offline?lang('本地样本','Offline'):esc(info.effort)+' · '+new Date(info.time).toLocaleString())+tokens+'</p>'+
      info.top.map(r=>'<div class="ch-missing">'+esc(r.name)+'<b>'+(Number.isFinite(r.score)?formatPercent(100*r.score,1):'—')+'</b></div>').join('')+
      '<p>'+lang('百分比仅反映库内相对匹配度，不能认证模型身份或推理能力。首位至少 75% 且领先 40 个百分点才作提示。','Relative scores within the bank only. They cannot verify identity or reasoning. Requires 75% and a 40-point lead.')+'</p>';
  }else box.textContent=lang('尚未抽检。打开页面和刷新均不发送请求。','No probe yet. Opening and refreshing are offline.');
}
