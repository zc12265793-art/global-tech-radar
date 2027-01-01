#!/usr/bin/env python3
"""Generate single-file responsive Phase 5 tech dashboard site/index.html."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
HUB_DIR = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from site_assets import HTML_HEAD_AND_BODY

APP_JS = r"""
const SEED_TIER1 = JSON.parse(document.getElementById('radar-seed').textContent || '{}');
const CACHE = { tier1: SEED_TIER1, tier2: null };
let DATA = SEED_TIER1;
const S = {
  tier: 'tier1', view: 'feed', cat: 'ALL', hours: 72, minHeat: 1, lang: 'all',
  sort: 'time', topics: new Set(), onlySource: '', hStatus: 'all', hSort: 'kept',
  selected: new Set(), muted: new Set(JSON.parse(localStorage.getItem('radar_muted_sources') || '[]'))
};
const CAT_ORDER = ['big_tech_labs','x_kol_realtime','hard_tech_frontier','intl_tech_media','kol_bloggers_podcasts','research_think_tanks','realtime_boards_aggregators','github_awesome_lists','chinese_global_tech'];
const CAT_LABELS = {big_tech_labs:'大厂与AI实验室',x_kol_realtime:'X核心博主雷达',hard_tech_frontier:'前沿硬科技',intl_tech_media:'国际科技媒体',kol_bloggers_podcasts:'顶级博主与播客',research_think_tanks:'论文与智库',realtime_boards_aggregators:'实时榜单与社区',github_awesome_lists:'GitHub开源精选',chinese_global_tech:'中文国际硬核'};
const X_SIG_LABELS = {hard_fact:'硬事实',conflict:'高信息差',user_impact:'切身利害',resonance:'独立共振',single_source:'单源爆料',org_signal:'组织动向',unverified_rumor:'待核实传闻'};
const TRACKS = ['大模型/LLM','Agent/编程','芯片/算力','具身/机器人','航天/太空','能源/核聚变','量子计算','AI生物','自动驾驶/XR','开源发布','商业/融资','政策/安全'];
const catRank = c => {const i = CAT_ORDER.indexOf(c); return i === -1 ? 999 : i};
const catName = c => CAT_LABELS[c] || c || '未分类';
const esc = s => String(s||'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const qAttr = s => esc(s).replace(/'/g, "\\'");
function fmtTime(iso){try{return new Date(iso).toLocaleString('zh-CN',{month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false})}catch{return iso||''}}
function toast(msg){const el=document.getElementById('toast');el.textContent=msg;el.classList.add('show');setTimeout(()=>el.classList.remove('show'),2400)}
function saveMuted(){localStorage.setItem('radar_muted_sources', JSON.stringify([...S.muted]))}
function currentFile(kind){return S.tier==='tier2'?(kind==='brief'?'tier2_brief.md':'tier2_latest.json'):(kind==='brief'?'latest_brief.md':'latest.json')}
function copyText(txt, okMsg){(navigator.clipboard?navigator.clipboard.writeText(txt):Promise.reject()).then(()=>toast(okMsg)).catch(()=>toast('复制受限，请手动复制'))}
function copyCurrent(kind){const f=currentFile(kind),u=location.protocol.startsWith('http')?new URL(f,location.href).href:f;copyText(u,'已复制: '+u)}
function setView(v){
  S.view=v;
  document.getElementById('btnViewFeed').classList.toggle('active',v==='feed');
  document.getElementById('btnViewHealth').classList.toggle('active',v==='health');
  document.getElementById('feedView').style.display=v==='feed'?'block':'none';
  document.getElementById('healthView').style.display=v==='health'?'block':'none';
  if(v==='health') renderHealth();
}
function renderGroup(id, opts, cur, fn){
  document.getElementById(id).innerHTML = opts.map(([v,lbl])=>`<button class="fbtn ${cur===v?'active':''}" onclick="${fn}(${typeof v==='number'?v:`'${v}'`})">${lbl}</button>`).join('');
}
function renderControls(){
  renderGroup('fgTime', [[6,'6h'],[12,'12h'],[24,'24h'],[72,'72h']], S.hours, 'setHours');
  renderGroup('fgHeat', [[1,'全部'],[2,'🔥≥2源'],[3,'🔥🔥≥3源']], S.minHeat, 'setHeat');
  renderGroup('fgLang', [['all','全部语种'],['en','纯英文'],['zh','仅中文']], S.lang, 'setLang');
  renderGroup('fgSort', [['heat','按共振热度'],['time','按最新发布']], S.sort, 'setSort');
  const tc = {};
  for(const it of (DATA.items||[])){for(const t of (it.topics||[])) tc[t]=(tc[t]||0)+1}
  document.getElementById('topicChips').innerHTML = TRACKS.map(t=>
    `<button class="chip ${S.topics.has(t)?'active':''}" onclick="toggleTopic('${qAttr(t)}')">${esc(t)} (${tc[t]||0})</button>`
  ).join('');
  const pills = [];
  if(S.onlySource) pills.push(`<button class="btn active" onclick="clearSource()">仅看信源: ${esc(S.onlySource)} ✕</button>`);
  if(S.topics.size) pills.push(`<button class="btn" onclick="clearTopics()">清空赛道 (${S.topics.size})</button>`);
  if(S.muted.size) pills.push(`<button class="btn" onclick="restoreMuted()">已屏蔽 ${S.muted.size} 个源 · 一键还原</button>`);
  document.getElementById('activePills').innerHTML = pills.join('');
}
function setHours(h){S.hours=h;renderControls();renderList()}
function setHeat(n){S.minHeat=n;renderControls();renderList()}
function setLang(l){S.lang=l;renderControls();renderList()}
function setSort(s){S.sort=s;renderControls();renderList()}
function toggleTopic(t){S.topics.has(t)?S.topics.delete(t):S.topics.add(t);renderControls();renderList()}
function clearTopics(){S.topics.clear();renderControls();renderList()}
function clearSource(){S.onlySource='';renderControls();renderList()}
function muteSource(name){S.muted.add(name);saveMuted();toast('已屏蔽来源: '+name);renderControls();renderList()}
function restoreMuted(){S.muted.clear();saveMuted();toast('已还原全部屏蔽来源');renderControls();renderList()}
function jumpSource(name){S.onlySource=name;S.cat='ALL';setView('feed');renderControls();renderList();window.scrollTo({top:0,behavior:'smooth'})}
function toggleSelect(url){S.selected.has(url)?S.selected.delete(url):S.selected.add(url);updateSelBar();renderList()}
function clearSelected(){S.selected.clear();updateSelBar();renderList()}
function updateSelBar(){
  const n = S.selected.size;
  document.getElementById('selCount').textContent = `已选 ${n} 条素材`;
  document.getElementById('selBar').classList.toggle('show', n > 0);
}
function copySelectedForAgent(){
  const byUrl = new Map((DATA.items||[]).map(x=>[x.url,x]));
  const picked = [...S.selected].map(u=>byUrl.get(u)).filter(Boolean);
  if(!picked.length) return;
  const lines = [`# 精选科技情报素材包（共 ${picked.length} 条 · 来源 Global Tech Radar）`, ''];
  picked.forEach((it, idx)=>{
    lines.push(`## ${idx+1}. ${it.title}`);
    lines.push(`- 时间: ${fmtTime(it.published_at)} | 分类: ${catName(it.category)} | 赛道: ${(it.topics||[]).join(', ')||'未打标'} | 来源: ${it.source_name}${it.report_count>=2?` (🔥${it.report_count}源共振)`:''}`);
    lines.push(`- 主链接: ${it.url}`);
    const body = it.full_excerpt || it.summary || '';
    if(body) lines.push(`- 正文摘录:\n${body}`);
    const also = it.also_reported_by || [];
    if(also.length) lines.push(`- 同事件其他报道:\n${also.map(a=>`  - [${a.source_name}] ${a.title} (${a.url})`).join('\n')}`);
    lines.push('');
  });
  copyText(lines.join('\n'), `已复制 ${picked.length} 条完整素材包，可直接贴给 Agent！`);
}
function cardHtml(it){
  const rc = it.report_count || 1, also = it.also_reported_by || [], topics = it.topics || [];
  const checked = S.selected.has(it.url);
  const ex = it.full_excerpt || '';
  const exHtml = ex ? `<details class="box"><summary>📖 展开正文摘录 (${ex.length}字)</summary><div class="excerpt-body">${esc(ex)}</div></details>` : '';
  const alsoHtml = also.length ? `<details class="box"><summary>🔗 展开其余 ${also.length} 家同事件报道</summary><ul>${also.map(a=>`<li><a href="${esc(a.url)}" target="_blank" rel="noopener">[${esc(a.source_name)}] ${esc(a.title)}</a></li>`).join('')}</ul></details>` : '';
  const xGradeHtml = it.x_grade && it.x_grade !== 'unverified_rumor' ? `<span class="bxgrade">${esc(it.x_grade)}级${it.x_score!=null?'·'+esc(it.x_score)+'分':''}</span>` : '';
  const xSigHtml = (it.x_signals||[]).slice(0,3).map(s=>`<span class="bxsig">${esc(X_SIG_LABELS[s]||s)}</span>`).join('');
  return `<article class="item ${checked?'selected':''}"><input class="chk" type="checkbox" ${checked?'checked':''} onchange="toggleSelect('${qAttr(it.url)}')"><div class="body"><div class="meta">${rc>=2?`<span class="badge bhot">🔥 ${rc} 源报道</span>`:''}${xGradeHtml}<span class="badge">${esc(catName(it.category))}</span>${it.is_24h?'<span class="badge b24">24h</span>':''}${xSigHtml}${topics.map(t=>`<span class="btopic">${esc(t)}</span>`).join('')}<span>${esc(it.source_name)}</span><span>· ${fmtTime(it.published_at)}</span></div><a class="title" href="${esc(it.url)}" target="_blank" rel="noopener noreferrer">${esc(it.title)}</a>${it.summary?`<div class="summary">${esc(it.summary)}</div>`:''}${exHtml}${alsoHtml}<div class="card-ops"><button class="link-btn mute" onclick="muteSource('${qAttr(it.source_name)}')">🚫 屏蔽此来源</button></div></div></article>`;
}
function renderAll(){
  const m = DATA.meta || {}, cl = m.clustering || {}, ex = m.excerpts || {}, xk = m.x_kol || {}, items = DATA.items || [];
  document.getElementById('btnTier1').classList.toggle('active', S.tier==='tier1');
  document.getElementById('btnTier2').classList.toggle('active', S.tier==='tier2');
  document.getElementById('openBrief').href = './' + currentFile('brief');
  document.getElementById('subInfo').textContent = `[${S.tier.toUpperCase()}] 更新(UTC+8): ${m.generated_at_cst || '-'} · 正文摘录: ${ex.enriched ?? 0} 篇 · 数据池: ${m.config_file || '-'}`;
  const folded = (cl.l1_url_deduped||0) + (cl.l2_cluster_folded||0);
  const xStatVal = xk.status && xk.status !== 'disabled'
    ? `${xk.items_kept ?? 0} 条${xk.is_stale ? ' (⚠️陈旧)' : (xk.age_minutes != null ? ` (${Math.round(xk.age_minutes)}m前)` : '')}`
    : '未接入';
  document.getElementById('stats').innerHTML = [
    ['过去 24h / 72h 事件', `${m.total_items_24h ?? 0} / ${m.total_items_72h ?? items.length}`],
    ['跨源共振 / 折叠重复', `${cl.multi_source_events ?? 0} 起 / -${folded}`],
    ['X 核心博主雷达', xStatVal],
    ['已摘录正文', `${ex.enriched ?? 0} 篇`],
    ['源健康率', `${m.sources_ok ?? 0}/${m.sources_total ?? 0} (${m.health_rate_pct ?? 0}%)`],
  ].map(([k,v])=>`<div class="stat"><div class="k">${k}</div><div class="v">${esc(v)}</div></div>`).join('');

  const hot = items.filter(x=>(x.report_count||1)>=2 && !S.muted.has(x.source_name)).sort((a,b)=>(b.report_count-a.report_count)||(b.published_ts-a.published_ts)).slice(0,20);
  const hotBox = document.getElementById('hotBox');
  if(hot.length){
    hotBox.style.display = 'block';
    hotBox.innerHTML = `<summary>🔥 跨源热点共振 Top ${hot.length}（点击可折叠/展开）</summary><div class="list">${hot.map(cardHtml).join('')}</div>`;
  } else { hotBox.style.display = 'none'; }

  const rumors = DATA.unverified_x_rumors || [];
  const rumorBox = document.getElementById('rumorBox');
  if(rumorBox){
    if(rumors.length){
      rumorBox.style.display = 'block';
      rumorBox.innerHTML = `<summary>⚠️ 待核实 X 传闻隔离区（${rumors.length} 条，严禁混入已核实正榜，点击展开）</summary><div class="list">${rumors.map(cardHtml).join('')}</div>`;
    } else { rumorBox.style.display = 'none'; }
  }

  const counts = {};
  for(const it of items){const c=it.category||'未分类';counts[c]=(counts[c]||0)+1}
  const cats = Object.entries(counts).sort((a,b)=>catRank(a[0])-catRank(b[0])||a[0].localeCompare(b[0]));
  document.getElementById('tabs').innerHTML = [['ALL', items.length], ...cats].map(([c,n])=>
    `<button class="tab ${S.cat===c?'active':''}" onclick="setCat('${qAttr(c)}')">${c==='ALL'?'全部':esc(catName(c))} (${n})</button>`
  ).join('');
  renderControls();
  renderList();
  if(S.view==='health') renderHealth();
}
function setCat(c){S.cat=c;renderAll()}
function renderList(){
  const rawQ = (document.getElementById('q').value||'').trim().toLowerCase();
  const terms = rawQ ? rawQ.split(/\s+/).filter(Boolean) : [];
  const pos = terms.filter(t=>!t.startsWith('-') || t.length<2);
  const neg = terms.filter(t=>t.startsWith('-') && t.length>=2).map(t=>t.slice(1));
  const refMs = Date.parse((DATA.meta||{}).generated_at_utc || '') || Date.now();
  const cutoffTs = Math.floor((refMs - S.hours*3600*1000)/1000);

  const items = (DATA.items||[]).filter(it=>{
    if(S.muted.has(it.source_name)) return false;
    if(S.onlySource && it.source_name !== S.onlySource) return false;
    if(S.hours < 72 && (it.published_ts||0) < cutoffTs) return false;
    if((it.report_count||1) < S.minHeat) return false;
    if(S.lang !== 'all' && (it.lang||'en') !== S.lang) return false;
    if(S.cat !== 'ALL' && (it.category||'未分类') !== S.cat) return false;
    if(S.topics.size && !(it.topics||[]).some(t=>S.topics.has(t))) return false;
    if(pos.length || neg.length){
      const hay = `${it.title} ${it.source_name} ${it.summary} ${it.full_excerpt||''} ${(it.topics||[]).join(' ')} ${it.category}`.toLowerCase();
      if(pos.some(t=>!hay.includes(t))) return false;
      if(neg.some(t=>hay.includes(t))) return false;
    }
    return true;
  }).sort((a,b)=>{
    if(S.sort==='heat'){
      const d = (b.report_count||1)-(a.report_count||1);
      if(d!==0) return d;
    } else if(S.cat==='ALL' && !S.onlySource){
      const oa=a.category==='chinese_global_tech'?1:0, ob=b.category==='chinese_global_tech'?1:0;
      if(oa!==ob) return oa-ob;
    }
    return (b.published_ts||0)-(a.published_ts||0);
  });
  const el = document.getElementById('list');
  el.innerHTML = items.length ? items.slice(0,300).map(cardHtml).join('') : '<div class="empty">当前筛选条件下暂无动态</div>';
}
function setHStatus(v){S.hStatus=v;renderHealth()}
function setHSort(v){S.hSort=v;renderHealth()}
function renderHealth(){
  renderGroup('hgStatus', [['all','全部状态'],['ok','正常(含空)'],['error','异常']], S.hStatus, 'setHStatus');
  renderGroup('hgSort', [['kept','按抓取条数'],['latency','按延迟'],['status','按状态']], S.hSort, 'setHSort');
  const q = (document.getElementById('hq').value||'').trim().toLowerCase();
  const rows = (DATA.sources_health||[]).filter(h=>{
    if(S.hStatus==='ok' && h.status==='error') return false;
    if(S.hStatus==='error' && h.status!=='error') return false;
    if(!q) return true;
    return `${h.name} ${h.category} ${h.error} ${h.collect_url}`.toLowerCase().includes(q);
  }).sort((a,b)=>{
    if(S.hSort==='kept') return (b.items_kept-a.items_kept)||(a.latency_ms-b.latency_ms);
    if(S.hSort==='latency') return (b.latency_ms-a.latency_ms);
    return (a.status==='error'?0:1)-(b.status==='error'?0:1);
  });
  document.getElementById('healthTable').innerHTML = rows.length ? `<table><thead><tr><th>信源（点击只看该源）</th><th>分类</th><th>状态</th><th>保留/拉取</th><th>延迟</th><th>错误信息</th></tr></thead><tbody>${rows.slice(0,500).map(h=>`<tr><td><button class="link-btn" onclick="jumpSource('${qAttr(h.name)}')">${esc(h.name)}</button></td><td>${esc(catName(h.category))}</td><td class="st-${h.status==='error'?'err':(h.status==='empty'?'empty':'ok')}">${esc(h.status)}</td><td>${h.items_kept} / ${h.items_fetched}</td><td>${h.latency_ms}ms</td><td>${esc(h.error||'')}</td></tr>`).join('')}</tbody></table>` : '<div class="empty">无匹配信源</div>';
}
async function loadTier(tier, force){
  S.tier = tier; S.cat = 'ALL'; S.onlySource = '';
  if(!force && CACHE[tier]){ DATA = CACHE[tier]; renderAll(); if(!location.protocol.startsWith('http')) return; }
  if(!location.protocol.startsWith('http')){ toast(tier==='tier2'?'请通过 HTTP 或 GitHub Pages 查看 Tier 2':'本地文件模式已加载内置 Tier 1'); return; }
  try{
    const res = await fetch((tier==='tier2'?'./tier2_latest.json':'./latest.json')+'?t='+Date.now(), {cache:'no-store'});
    if(!res.ok) throw new Error(res.status);
    CACHE[tier] = await res.json();
    DATA = CACHE[tier];
    renderAll();
    if(force) toast(`已刷新 ${tier.toUpperCase()}`);
  }catch(e){ toast(tier==='tier2'?'Tier 2 广谱池加载失败':'拉取失败，继续展示内置快照'); }
}
renderAll();
if(location.protocol.startsWith('http')) loadTier('tier1', false);
"""


def render_site(site_dir: Path) -> Path:
    """Read site/latest.json and write standalone site/index.html."""
    latest_path = site_dir / "latest.json"
    if not latest_path.exists():
        raise FileNotFoundError(f"Missing {latest_path}")
    payload = json.loads(latest_path.read_text(encoding="utf-8"))
    seed_payload = {
        "meta": payload.get("meta", {}),
        "items": payload.get("items", [])[:400],
        "sources_health": payload.get("sources_health", [])[:350],
    }
    seed_json = json.dumps(seed_payload, ensure_ascii=False).replace("</", "<\\/")
    html_text = HTML_HEAD_AND_BODY.replace("__SEED_JSON__", seed_json).replace("__APP_JS__", APP_JS)
    out = site_dir / "index.html"
    out.write_text(html_text, encoding="utf-8")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Render Phase 5 static radar dashboard")
    parser.add_argument("--site-dir", default=str(HUB_DIR / "site"), help="Site directory containing latest.json")
    args = parser.parse_args()
    out = render_site(Path(args.site_dir))
    print(f"[Render] Generated {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
