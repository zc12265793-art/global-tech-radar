#!/usr/bin/env python3
"""HTML & CSS shell for Global Tech Radar Hub Phase 5 dashboard."""

HTML_HEAD_AND_BODY = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Global Tech Radar Hub · 0-Token 实时情报站</title>
<style>
:root{--bg:#0b0f17;--panel:#111827;--card:#151e2e;--border:#243047;--text:#e6edf7;--muted:#8b9bb4;--accent:#38bdf8;--ok:#22c55e;--err:#ef4444;--hot:#fb923c}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:14px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"PingFang SC","Microsoft YaHei",sans-serif}
a{color:inherit;text-decoration:none}a:hover{color:var(--accent)}
.wrap{max-width:1220px;margin:0 auto;padding:18px 16px 84px}
.top{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:12px;padding-bottom:14px;border-bottom:1px solid var(--border)}
.brand h1{margin:0;font-size:20px;display:flex;align-items:center;gap:8px}
.dot{width:9px;height:9px;border-radius:50%;background:var(--ok);box-shadow:0 0 10px var(--ok)}
.sub{color:var(--muted);font-size:12px;margin-top:3px}
.actions,.bar{display:flex;flex-wrap:wrap;gap:7px;align-items:center}
.btn{background:var(--card);border:1px solid var(--border);color:var(--text);padding:6px 11px;border-radius:8px;font-size:12px;cursor:pointer;display:inline-flex;align-items:center;gap:5px}
.btn:hover,.btn.active{border-color:var(--accent);color:var(--accent);background:#12243a}
.btn.primary{background:#0c4a6e;border-color:var(--accent);color:#fff}
.tier-bar{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;margin:12px 0 4px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:12px 0}
.stat{background:var(--panel);border:1px solid var(--border);border-radius:10px;padding:10px 12px}
.stat .k{font-size:11px;color:var(--muted)}.stat .v{font-size:16px;font-weight:700;margin-top:2px}
.filter-panel{background:var(--panel);border:1px solid var(--border);border-radius:12px;padding:12px;margin:12px 0;display:grid;gap:10px}
.filter-row{display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.fgroup{display:inline-flex;align-items:center;gap:4px;background:var(--bg);border:1px solid var(--border);padding:3px;border-radius:8px}
.fbtn{background:transparent;border:0;color:var(--muted);padding:4px 9px;border-radius:6px;font-size:12px;cursor:pointer}
.fbtn.active,.fbtn:hover{background:#12243a;color:var(--accent)}
.search{flex:1;min-width:240px;background:var(--bg);border:1px solid var(--border);color:var(--text);padding:8px 12px;border-radius:8px;font-size:13px;outline:none}
.search:focus{border-color:var(--accent)}
.chips,.tabs{display:flex;flex-wrap:wrap;gap:6px}
.chip,.tab{background:var(--bg);border:1px solid var(--border);color:var(--muted);padding:4px 10px;border-radius:999px;font-size:12px;cursor:pointer}
.chip.active,.tab.active,.chip:hover,.tab:hover{border-color:var(--accent);color:var(--text);background:#12243a}
.hot-box{background:#161925;border:1px solid #4a2d1b;border-radius:12px;padding:12px 14px;margin:14px 0}
.hot-box summary{cursor:pointer;font-size:15px;font-weight:700;color:#fdba74;user-select:none}
.list{display:grid;gap:10px;margin-top:10px}
.item{background:var(--card);border:1px solid var(--border);border-radius:11px;padding:12px 14px;display:flex;gap:11px;align-items:flex-start}
.item:hover{border-color:#3b5278}.item.selected{border-color:var(--accent);background:#142338}
.chk{margin-top:4px;width:16px;height:16px;accent-color:var(--accent);cursor:pointer;flex:0 0 auto}
.body{flex:1;min-width:0}
.meta{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:12px;color:var(--muted);margin-bottom:5px}
.badge{background:#18263d;color:var(--accent);padding:1px 7px;border-radius:5px;font-size:11px}
.b24{background:#113224;color:var(--ok)}.bhot{background:#3b1f12;color:var(--hot);font-weight:600}
.btopic{background:#1e1b4b;color:#c4b5fd;padding:1px 6px;border-radius:5px;font-size:11px}
.bxgrade{background:#3f1d2e;color:#f9a8d4;font-weight:700;padding:1px 6px;border-radius:5px;font-size:11px}
.bxsig{background:#2a2210;color:#fcd34d;padding:1px 6px;border-radius:5px;font-size:11px}
.rumor-box{background:#1c1610;border:1px solid #6b4423;border-radius:12px;padding:12px 14px;margin:16px 0}
.rumor-box summary{cursor:pointer;font-size:14px;font-weight:700;color:#fbbf24;user-select:none}
.title{font-size:15px;font-weight:600;line-height:1.4;display:block;margin-bottom:4px}
.summary{font-size:13px;color:var(--muted);display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.card-ops{display:flex;flex-wrap:wrap;gap:10px;align-items:center;margin-top:7px;font-size:12px}
.link-btn{background:none;border:0;color:#93c5fd;cursor:pointer;padding:0;font-size:12px}
.link-btn:hover{text-decoration:underline}.link-btn.mute{color:var(--muted)}.link-btn.mute:hover{color:var(--err)}
details.box{margin-top:7px;font-size:12px;color:var(--muted)}
details.box summary{cursor:pointer;color:#93c5fd;user-select:none}
.excerpt-body{margin-top:7px;padding:10px 12px;background:#0e1522;border:1px solid var(--border);border-radius:8px;color:#cbd5e1;white-space:pre-wrap;line-height:1.6;font-size:13px}
details.box ul{margin:6px 0 0;padding-left:18px;display:grid;gap:4px}
.table-wrap{overflow-x:auto;background:var(--panel);border:1px solid var(--border);border-radius:12px;margin-top:10px}
table{width:100%;border-collapse:collapse;font-size:12px}
th,td{text-align:left;padding:9px 11px;border-bottom:1px solid var(--border)}
th{color:var(--muted);background:#0f1623;position:sticky;top:0}
.st-ok{color:var(--ok)}.st-err{color:var(--err)}.st-empty{color:#f59e0b}
.empty{text-align:center;color:var(--muted);padding:36px 12px;border:1px dashed var(--border);border-radius:12px}
.sel-bar{position:fixed;bottom:14px;left:50%;transform:translateX(-50%);background:#0f2942;border:1px solid var(--accent);border-radius:12px;padding:9px 14px;display:none;align-items:center;gap:10px;box-shadow:0 8px 30px rgba(0,0,0,.55);z-index:40}
.sel-bar.show{display:flex}
.toast{position:fixed;bottom:66px;right:18px;background:#0f2942;border:1px solid var(--accent);color:var(--text);padding:9px 14px;border-radius:9px;font-size:13px;opacity:0;pointer-events:none;transition:opacity .2s;z-index:50}
.toast.show{opacity:1}
</style>
</head>
<body>
<div class="wrap">
  <header class="top">
    <div class="brand">
      <h1><span class="dot"></span>Global Tech Radar Hub</h1>
      <div class="sub" id="subInfo">0-Token 全球前沿科技实时情报站 · 跨源去重聚类 · 正文摘录</div>
    </div>
    <div class="actions">
      <button class="btn" onclick="copyCurrent('brief')">复制 Brief</button>
      <button class="btn" onclick="copyCurrent('json')">复制 JSON</button>
      <a class="btn" id="openBrief" href="./latest_brief.md" target="_blank">Brief.md</a>
      <a class="btn" href="./feed.xml" target="_blank">RSS</a>
      <button class="btn" onclick="loadTier(S.tier, true)">刷新</button>
    </div>
  </header>
  <div class="tier-bar">
    <div class="bar">
      <button class="btn active" id="btnTier1" onclick="loadTier('tier1', false)">⚡ Tier 1 核心（30分钟）</button>
      <button class="btn" id="btnTier2" onclick="loadTier('tier2', false)">🌐 Tier 2 广谱（6小时）</button>
    </div>
    <div class="bar">
      <button class="btn active" id="btnViewFeed" onclick="setView('feed')">📰 实时情报流</button>
      <button class="btn" id="btnViewHealth" onclick="setView('health')">📊 数据与信源监控</button>
    </div>
  </div>
  <section class="stats" id="stats"></section>
  <div id="feedView">
    <section class="filter-panel">
      <div class="filter-row">
        <input class="search" id="q" type="search" placeholder="搜索关键词（空格=AND，-词=排除，如 AI -trump -politics）" oninput="renderList()">
        <div class="fgroup" id="fgTime"></div>
        <div class="fgroup" id="fgHeat"></div>
        <div class="fgroup" id="fgLang"></div>
        <div class="fgroup" id="fgSort"></div>
      </div>
      <div class="chips" id="topicChips"></div>
      <div class="bar" id="activePills"></div>
    </section>
    <details class="hot-box" id="hotBox" open style="display:none"></details>
    <nav class="tabs" id="tabs"></nav>
    <main class="list" id="list"></main>
    <details class="rumor-box" id="rumorBox" style="display:none"></details>
  </div>
  <div id="healthView" style="display:none">
    <section class="filter-panel">
      <div class="filter-row">
        <input class="search" id="hq" type="search" placeholder="筛选信源名称 / 分类 / 错误原因..." oninput="renderHealth()">
        <div class="fgroup" id="hgStatus"></div>
        <div class="fgroup" id="hgSort"></div>
      </div>
    </section>
    <div class="table-wrap" id="healthTable"></div>
  </div>
</div>
<div class="sel-bar" id="selBar">
  <span id="selCount">已选 0 条</span>
  <button class="btn primary" onclick="copySelectedForAgent()">📋 复制所选素材包给 Agent</button>
  <button class="btn" onclick="clearSelected()">清空</button>
</div>
<div class="toast" id="toast"></div>
<script id="radar-seed" type="application/json">__SEED_JSON__</script>
<script>__APP_JS__</script>
</body>
</html>
"""
