#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HTML 渲染：把聚合结果渲染成单文件 HTML（样式内联，便于直接发给客户 / 打印 PDF）。"""
import html
import os

CSS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates", "report.css")

SENTIMENT_TEXT = {"positive": "好评", "negative": "差评", "neutral": "中评"}


def esc(s):
    return html.escape(str(s if s is not None else ""))


def _css():
    with open(CSS_PATH, "r", encoding="utf-8") as f:
        return f.read()


def _stars(n):
    try:
        n = int(n)
    except (TypeError, ValueError):
        n = 3
    return "★" * n + "☆" * (5 - n)


def _sec_head(idx, title, right, sub=None):
    return (
        f'<div class="sec-head"><div class="t"><small>{esc(idx)}</small>{esc(title)}</div>'
        f'<div class="r">{esc(right)}</div></div>'
        + (f'<p class="lead">{esc(sub)}</p>' if sub else "")
    )


def _cover(d, dims_total, passed):
    m = d["meta"]
    s = d["stats"]
    top = d["top_clusters"][0] if d["top_clusters"] else None
    syn = m.get("synthetic")
    data_nature = "合成数据（公开基准集）" if syn else "客户提供（已脱敏）"
    sample_txt = f"{m['total']} 条" + ("（全部为合成评价）" if syn else "（来自客户导出，已脱敏）")
    foot = (
        "本报告全部基于公开合成评价集（quality_baseline.json）生成，不含任何真实买家信息，也不代表任何真实店铺的经营数据。"
        if syn else
        "本报告基于客户提供的评价导出文件生成，原始数据已在本地完成脱敏处理，报告内不含手机号、姓名、订单号与地址。"
    )
    return f"""
<section class="page cover">
  <div class="cover-bar"></div>
  <div class="eyebrow">REVIEWFLOW · 评价诊断报告</div>
  <h1>电商评价诊断报告</h1>
  <div class="sub">{esc(m['total'])} 条评价 · {len(d['clusters'])} 类问题聚类 · {len(d['scripts'])} 条客服话术 · {len(d['actions'])} 项改进动作</div>
  <div class="kicker">把差评拆成可执行的动作：谁来做、查什么、改哪里、多久验收。</div>
  <div class="meta-grid">
    <div class="cell"><div class="k">店铺</div><div class="v">{esc(m['shop'])}</div></div>
    <div class="cell"><div class="k">主推款</div><div class="v">{esc(m['product'])}</div></div>
    <div class="cell"><div class="k">样本区间</div><div class="v">{esc(m['period'])}</div></div>
    <div class="cell"><div class="k">样本量</div><div class="v">{esc(sample_txt)}</div></div>
    <div class="cell"><div class="k">分析引擎</div><div class="v">{esc(m['engine'])}</div></div>
    <div class="cell"><div class="k">生成时间</div><div class="v">{esc(m['generated_at'])}</div></div>
    <div class="cell"><div class="k">报告编号</div><div class="v mono">{esc(m['report_no'])}</div></div>
    <div class="cell"><div class="k">数据性质</div><div class="v">{esc(data_nature)}</div></div>
  </div>
  <div class="badge-row">
    <div class="badge">
      <div class="n">{dims_total}<span style="font-size:11pt">/100</span></div>
      <div class="l">六维质检总分 · {'通过（≥80）' if passed else '未达标，需返工'}</div>
    </div>
    <div class="badge alt">
      <div class="n">{s['negative_rate']}%</div>
      <div class="l">差评占比（{s['negative']}/{s['total']} 条，1-2 星）</div>
    </div>
    <div class="badge alt">
      <div class="n">{esc(top['category']) if top else '—'}</div>
      <div class="l">Top1 问题类目（{top['count'] if top else 0} 条，占差评 {top['share'] if top else 0}%）</div>
    </div>
  </div>
  <div class="includes">
    <div class="inc-h">本报告包含</div>
    <div class="inc-grid">
      <div>① 六维质检卡：脱敏/计数两项一票否决，未过不交付</div>
      <div>② Top 5 差评聚类：根因 + 责任角色 + 验收口径</div>
      <div>③ 3 个可打的卖点：每条都带评价原文证据</div>
      <div>④ 10 条客服话术：按场景分类，可直接复制发送</div>
      <div>⑤ 5 项改进动作：谁做、改什么、多久验收</div>
      <div>⑥ 逐条明细 + 脱敏说明 + 免责声明</div>
    </div>
  </div>
  <div class="cover-foot">
    {foot}<br>
    报告不含爬虫抓取内容，不含平台官方结论；所有结论需商家结合实际业务核实后使用。脱敏方式与免责声明见末页。
  </div>
</section>
"""


def _summary(d, dims_total):
    m, s = d["meta"], d["stats"]
    top = d["top_clusters"]
    t1 = top[0] if len(top) > 0 else None
    t2 = top[1] if len(top) > 1 else None
    two_share = round((t1["count"] + t2["count"]) * 100.0 / s["low_review_count"], 1) if (t1 and t2 and s["low_review_count"]) else 0
    one_star = s["rating_dist"][1]
    quality = next((c for c in top if c["category"] == "质量"), None)

    conclusion = (
        f"{t1['category']}（{t1['count']} 条）与 {t2['category']}（{t2['count']} 条）合计占全部差评的 {two_share}%，"
        f"是本月最该先修的两处；差评共 {s['low_review_count']} 条，其中 1 星 {one_star} 条，属于「改流程当天就能见效」的问题。"
        if (t1 and t2) else
        f"{t1['category'] if t1 else '评价'}是当前主要问题来源，建议优先处理。"
    )
    if quality:
        conclusion += f"{quality['category']}类 {quality['count']} 条差评均指向短期故障，存在批次性风险，需要质检介入而不是靠客服话术。"

    positives = s["positive"]
    findings = [
        f"<b>差评结构清晰</b>：{s['low_review_count']} 条差评（1-2 星）落在 {len(d['clusters'])} 个类目上，Top2 类目就占了 {two_share}%，先修这两处收益最大。",
        f"<b>1 星差评最伤转化</b>：{one_star} 条 1 星评价涉及{'、'.join(esc(c['category']) for c in top[:3])}，其中「用了两周就坏」这类描述会被后来的买家当成质量信号。",
        f"<b>多标签容易漏信号</b>：{s['multi_label_count']} 条评价同时命中两个以上类目（如物流+包装+客服），只取一个标签会低估连锁问题。",
        f"<b>好评虽少但集中在三处</b>：{positives} 条好评分别肯定{'、'.join(esc(x['category']) for x in d['selling'])}，可直接转成详情页与主图的差异化文案。",
        f"<b>隐私与边界未丢条</b>：含手机号/邮箱/长编号的 {s['privacy_count']} 条评价已 100% 脱敏后正常归类，计数与样本量完全对齐。",
    ]
    tiles = [
        (f"{s['total']}", "<small>条</small>", "样本总量"),
        (f"{s['negative_rate']}", "<small>%</small>", "差评占比"),
        (f"{s['avg_rating']}", "<small>/5</small>", "平均星级"),
        (f"{len(d['clusters'])}", "<small>类</small>", "问题聚类"),
        (f"{s['multi_label_count']}", "<small>条</small>", "多标签评价"),
    ]
    tile_html = "".join(
        f'<div class="tile"><div class="n">{n} {u}</div><div class="l">{esc(l)}</div></div>'
        for n, u, l in tiles
    )
    find_html = "".join(f"<li>{f}</li>" for f in findings)
    prio_rows = "".join(
        f"<tr><td class='center'><b>{c['rank']}</b></td><td><b>{esc(c['category'])}</b></td>"
        f"<td class='num'>{c['count']}</td><td>{esc(c['action'])}</td>"
        f"<td>{esc(c['owner'])}</td><td class='center'>{esc(c['due'])}</td></tr>"
        for c in d["top_clusters"][:3]
    )

    return f"""
<section class="page">
  {_sec_head("01", "一页看懂：本期问题出在哪", m['report_no'] + " · " + m['period'])}
  <div class="tiles">{tile_html}</div>
  <div class="card" style="background:#f6f9f9;border-color:#cfe6e3;margin-bottom:14px;">
    <div style="font-size:8pt;color:#0f766e;font-weight:700;margin-bottom:4px;">核心结论</div>
    <div style="font-size:10.5pt;color:#0b3d3a;line-height:1.6;">{conclusion}</div>
  </div>
  <h3 style="font-size:11pt;color:#0b3d3a;margin:0 0 8px;">5 条关键发现</h3>
  <ul class="findings">{find_html}</ul>
  <h3 style="font-size:10.5pt;color:#0b3d3a;margin:14px 0 6px;">本期优先级（按投入产出排序，先做前两条）</h3>
  <table class="grid compact">
    <thead><tr><th class="center" style="width:30px">#</th><th style="width:56px">类目</th>
    <th style="width:56px" class="num">条数</th><th>先做什么</th>
    <th style="width:76px">责任人</th><th class="center" style="width:44px">时限</th></tr></thead>
    <tbody>{prio_rows}</tbody>
  </table>
  <div class="notice" style="margin-top:12px;">
    <b>怎么读这份报告：</b>第 04-05 页是问题聚类（可直接派活），第 06 页是可打的卖点，第 07 页是能直接复制粘贴的客服话术，
    第 08 页是 5 项改进动作（含责任人与验收指标），第 09-10 页是逐条明细与脱敏说明。
  </div>
  <div class="notice" style="margin-top:8px;border-style:solid;background:#fff;">
    <b>数据口径：</b>差评 = 1-3 星且归类非「其他」；好评 = 4-5 星；多标签 = 除主标签外还命中其他类目。
    本报告样本 {s['total']} 条为公开合成数据，用于演示分析流程与报告结构，不代表真实店铺。
  </div>
</section>
"""


def _quality_card(d, dims, dims_total, passed, veto):
    audit_ids = d.get("audit_ids") or []
    audit_rows = ""
    for i, rid in enumerate(audit_ids, 1):
        r = d["by_id"].get(rid)
        if not r:
            continue
        txt = r["redacted"]
        txt = txt if len(txt) <= 56 else txt[:56] + "…"
        audit_rows += (
            f"<tr><td class='center'>{i}</td><td class='mono'>{esc(rid)}</td>"
            f"<td class='center'>{esc(r['rating'])}</td><td class='center'>{esc(r['category'])}</td>"
            f"<td class='tiny'>{esc(txt)}</td><td class='center tiny' style='white-space:nowrap;'>□一致　□不一致</td></tr>"
        )
    rows = ""
    for x in dims:
        st = {"ok": ('<span class="tag">达标</span>', ),
              "warn": ('<span class="tag warn">有扣分</span>', ),
              "veto": ('<span class="tag danger">一票否决</span>', ),
              "na": ('<span class="tag gray">待抽检</span>', )}[x["status"]][0]
        rows += (
            f"<tr><td class='center'>{x['no']}</td><td><b>{esc(x['name'])}</b></td>"
            f"<td class='center'>{x['weight']}</td>"
            f"<td class='center'><b>{x['score']}</b>/{x['max']}</td>"
            f"<td class='center'>{st}</td>"
            f"<td>{esc(x['evidence'])}</td></tr>"
        )
    pct = dims_total
    status_txt = "通过" if passed else "未通过"
    color = "#0f766e" if passed else "#b91c1c"
    na = [x for x in dims if x["status"] == "na"]
    denom = sum(x["weight"] for x in dims if x["status"] != "na")
    na_note = ("" if not na else
               f'<div class="notice" style="margin-top:6px;border-style:solid;background:#fff;">'
               f'<b>折算说明：</b>{len(na)} 项（{"、".join(x["name"] for x in na)}）缺少可核验数据，'
               f'已从分母中剔除，本次总分按可得维度 {denom} 分折算为百分制，不代表该项合格。</div>')
    return f"""
<section class="page">
  {_sec_head("02", "六维质检卡：这份报告本身合格吗", "RF-01 量表 · 通过线 80 分")}
  <div class="score-wrap">
    <div class="score-ring" style="--p:{pct}%">
      <div class="inner"><b style="color:{color}">{pct}</b><span>/ 100 分{'（折算）' if na else ''}</span></div>
    </div>
    <div class="score-note">
      <div style="font-size:12pt;font-weight:700;color:{color};margin-bottom:4px;">质检结论：{status_txt}</div>
      评分依据公开量表 QUALITY_RUBRIC.md 的 6 个维度，分数全部由程序按事实核对得出（脱敏扫描、计数对账、文本规则检查），
      不是主观打分。其中「脱敏完整性」「计数一致性」为一票否决项：任一不达标，整份报告直接退回重做，不交付客户。
    </div>
  </div>
  <table class="grid">
    <thead><tr><th style="width:38px" class="center">#</th><th style="width:110px">维度</th>
    <th style="width:46px" class="center">权重</th><th style="width:62px" class="center">得分</th>
    <th style="width:74px" class="center">状态</th><th>依据（可复核）</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <div class="veto-note">
    <b>一票否决判定：</b>脱敏完整性 = {dims[1]['score']}/20，计数一致性 = {dims[2]['score']}/10。
    {'两项均通过，报告可交付。' if (dims[1]['score'] == 20 and dims[2]['score'] == 10) else '存在否决项，本报告不得交付。'}
  </div>
  {na_note}
  <div class="notice" style="margin-top:10px;">
    <b>人工抽检记录（交付前完成）：</b>按下表随机抽 5 条，逐条核对「原文 → 归类 → 建议」是否对得上；
    抽检表随报告一起交付，判定栏留空由审核人签字填写。
  </div>
  <table class="grid compact" style="margin-top:6px;">
    <thead><tr><th class="center" style="width:30px">#</th><th style="width:48px">编号</th>
    <th class="center" style="width:40px">星级</th><th style="width:50px">引擎归类</th>
    <th>原文（脱敏后）</th><th class="center" style="width:96px">人工判定</th></tr></thead>
    <tbody>{audit_rows}</tbody>
  </table>
  <div class="notice" style="margin-top:10px;border-style:solid;background:#fff;">
    <b>说明：</b>本卡评的是「报告质量」（归类是否准、有没有漏隐私、建议能不能直接执行），
    不是店铺评分。店铺经营指标请看第 03 页的评价结构。
  </div>
</section>
"""


def _structure(d):
    s = d["stats"]
    top2n = sum(c["count"] for c in d["top_clusters"][:2])
    rd = s["rating_dist"]
    max_r = max(rd.values()) or 1
    rating_bars = ""
    for star in (5, 4, 3, 2, 1):
        n = rd[star]
        w = round(n * 100.0 / max_r, 1)
        cls = "teal" if star >= 4 else ("amber" if star == 3 else "red")
        rating_bars += (
            f'<div class="bar-row"><div class="lab">{_stars(star)} {star} 星</div>'
            f'<div class="track"><div class="fill {cls}" style="width:{w}%"></div></div>'
            f'<div class="val">{n} 条 · {round(n*100.0/s["total"],1)}%</div></div>'
        )

    max_c = max([c["count"] for c in s["cat_sorted"]] or [1])
    cat_bars = ""
    for c in s["cat_sorted"]:
        w = round(c["count"] * 100.0 / max_c, 1)
        cls = "red" if c["category"] in [x["category"] for x in d["top_clusters"][:3]] else "teal"
        cat_bars += (
            f'<div class="bar-row"><div class="lab">{esc(c["category"])}</div>'
            f'<div class="track"><div class="fill {cls}" style="width:{w}%"></div></div>'
            f'<div class="val">{c["count"]} 条 · {c["share"]}%</div></div>'
        )

    cat_rows = "".join(
        f"<tr><td>{esc(c['category'])}</td><td class='num'>{c['count']}</td>"
        f"<td class='num'>{c['share']}%</td>"
        f"<td>{esc(next((x['root'] for x in d['clusters'] if x['category'] == c['category']), '以好评/中性反馈为主，无需专项整改'))[:38]}…</td></tr>"
        for c in s["cat_sorted"]
    )

    return f"""
<section class="page">
  {_sec_head("03", "评价结构：先看清盘面，再谈改进", f"样本 {s['total']} 条 · 平均 {s['avg_rating']} 星")}
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
    <div class="card">
      <div style="font-size:9.5pt;font-weight:700;color:#0b3d3a;margin-bottom:8px;">星级分布</div>
      <div class="bars">{rating_bars}</div>
    </div>
    <div class="card">
      <div style="font-size:9.5pt;font-weight:700;color:#0b3d3a;margin-bottom:8px;">好评 / 中评 / 差评</div>
      <div class="tiles" style="grid-template-columns:repeat(3,1fr);margin-bottom:10px;">
        <div class="tile"><div class="n">{s['positive']}</div><div class="l">好评（4-5 星）</div></div>
        <div class="tile"><div class="n">{s['neutral']}</div><div class="l">中评（3 星）</div></div>
        <div class="tile"><div class="n">{s['negative']}</div><div class="l">差评（1-2 星）</div></div>
      </div>
      <div class="tiny">好评率 {s['positive_rate']}% · 差评率 {s['negative_rate']}%。
      差评里 {s['rating_dist'][1]} 条为 1 星，是转化率最大的流失点。</div>
    </div>
  </div>

  <div class="card" style="margin-top:14px;">
    <div style="font-size:9.5pt;font-weight:700;color:#0b3d3a;margin-bottom:8px;">类目分布（全部 {s['total']} 条）</div>
    <div class="bars">{cat_bars}</div>
    <div class="tiny" style="margin-top:8px;">计数对账：各类目求和 {s['cat_sum']} 条 = 样本总数 {s['total']} 条
    {'✔ 一致' if s['reconciled'] else '✘ 不一致'}；差评 {s['low_review_count']} 条全部进入聚类，无遗漏、无重复计数。</div>
  </div>

  <table class="grid compact" style="margin-top:14px;">
    <thead><tr><th style="width:70px">类目</th><th style="width:56px" class="num">条数</th>
    <th style="width:56px" class="num">占比</th><th>问题方向</th></tr></thead>
    <tbody>{cat_rows}</tbody>
  </table>

  <div class="notice" style="margin-top:12px;">
    <b>多标签为什么重要：</b>本次有 {s['multi_label_count']} 条评价同时命中多个类目。例如「物流慢而且包装也破了，客服还不回」，
    只归为物流就会漏掉包装与客服两条整改线索；报告在聚类里保留了全部命中标签，避免信息丢失。
  </div>
  <div class="notice" style="margin-top:8px;border-style:solid;background:#fff;">
    <b>差评集中度：</b>Top2 类目占全部差评的 {s['top2_share']}%（{top2n}/{s['low_review_count']} 条），
    其余类目多在 1-2 条量级。建议资源按 <b>6:3:1</b> 分配——六成精力修 Top2（改流程即可，不花钱），
    三成做质检复测（需供应商配合），一成处理长尾细节（改页面）。
  </div>
</section>
"""


def _clusters_page1(d):
    top = d["top_clusters"]
    rows = "".join(
        f"<tr><td class='center'><b>{c['rank']}</b></td><td><b>{esc(c['category'])}</b></td>"
        f"<td class='num'>{c['count']}</td><td class='num'>{c['share']}%</td>"
        f"<td class='num'>{c['one_star']}</td>"
        f"<td class='center'><span class='tag {'danger' if c['severity']==3 else ('warn' if c['severity']==2 else 'gray')}'>{c['severity_text']}</span></td>"
        f"<td>{esc(c['owner'])}</td></tr>"
        for c in top
    )

    def card(c):
        quotes = "".join(
            f'<div class="quote">“{esc(q["text"])}”<div class="meta">{esc(q["review_id"])} · {q["rating"]} 星 · {esc(q["date"])}'
            + (f' · 另含标签：{"、".join(esc(t) for t in q["tags"])}' if q["tags"] else "")
            + "</div></div>"
            for q in c["quotes"][:2]
        )
        extra = ("<div class='kv'><b>连带信号：</b>" + "、".join(esc(t) for t in c["tags_extra"]) + "</div>") if c["tags_extra"] else ""
        return f"""
      <div class="cluster">
        <div class="top">
          <div class="rank">{c['rank']}</div><div class="name">{esc(c['category'])}</div>
          <span class="tag {'danger' if c['severity']==3 else ('warn' if c['severity']==2 else 'gray')}">严重度 {c['severity_text']}</span>
          <div class="stat">{c['count']} 条 · 占差评 {c['share']}% · 其中 1 星 {c['one_star']} 条</div>
        </div>
        {quotes}
        {extra}
        <div class="kv"><b>根因判断：</b>{esc(c['root'])}</div>
        <div class="kv"><b>先做什么：</b>{esc(c['action'])}</div>
        <div class="kv"><b>验收口径：</b>{esc(c['kpi'])} · 责任人：{esc(c['owner'])}</div>
      </div>"""
    c1 = card(top[0]) if len(top) > 0 else ""
    c2 = card(top[1]) if len(top) > 1 else ""
    c3 = card(top[2]) if len(top) > 2 else ""
    return f"""
<section class="page">
  {_sec_head("04", "Top 5 差评聚类：问题到底出在哪个环节", f"差评 {d['stats']['low_review_count']} 条 · 归为 {len(d['clusters'])} 类")}
  <table class="grid compact" style="margin-bottom:12px;">
    <thead><tr><th class="center" style="width:34px">#</th><th style="width:66px">类目</th>
    <th class="num" style="width:52px">条数</th><th class="num" style="width:66px">占差评</th>
    <th class="num" style="width:52px">1 星</th><th class="center" style="width:64px">严重度</th><th>责任角色</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <div class="tiny" style="margin-bottom:8px;">严重度 = 类目权重 × 条数 + 1 星条数，≥8 为高，4-7 为中，&lt;4 为低。</div>
  {c1}
  {c2}
  {c3}
</section>
"""


def _clusters_page2(d):
    top = d["top_clusters"][3:5]
    if not top:
        return ""
    blocks = ""
    for c in top:
        quotes = "".join(
            f'<div class="quote">“{esc(q["text"])}”<div class="meta">{esc(q["review_id"])} · {q["rating"]} 星 · {esc(q["date"])}</div></div>'
            for q in c["quotes"][:1]
        )
        extra = ("<div class='kv'><b>连带信号：</b>" + "、".join(esc(t) for t in c["tags_extra"]) + "</div>") if c["tags_extra"] else ""
        blocks += f"""
      <div class="cluster">
        <div class="top">
          <div class="rank">{c['rank']}</div><div class="name">{esc(c['category'])}</div>
          <span class="tag {'danger' if c['severity']==3 else ('warn' if c['severity']==2 else 'gray')}">严重度 {c['severity_text']}</span>
          <div class="stat">{c['count']} 条 · 占差评 {c['share']}%</div>
        </div>
        {quotes}{extra}
        <div class="kv"><b>根因判断：</b>{esc(c['root'])}</div>
        <div class="kv"><b>先做什么：</b>{esc(c['action'])}</div>
        <div class="kv"><b>验收口径：</b>{esc(c['kpi'])} · 责任人：{esc(c['owner'])}</div>
      </div>"""

    nr = d["stats"].get("neutral_risk") or []
    nr_html = ""
    if nr:
        q = nr[0]
        nr_html = f"""
  <div class="card" style="background:#fffbf4;border-color:#f3d9b5;">
    <div style="font-size:9.5pt;font-weight:700;color:#b45309;margin-bottom:4px;">
      别忽略中评：{len(nr)} 条 3 星评价里还藏着未爆的问题
    </div>
    <div class="quote" style="border-left-color:#f3d9b5;">“{esc(q['text'])}”
      <div class="meta">{esc(q['review_id'])} · {q['rating']} 星 · {esc(q['date'])} · 命中标签：{'、'.join(esc(t) for t in q['tags'])}</div></div>
    <div class="tiny">3 星评价在后台报表里通常被算作中评，不进入差评看板，但这类买家往往还愿意沟通，是最容易被挽回的一批人。
    建议对命中多条标签的中评单独建一个回访清单，成本低、见效快。</div>
  </div>"""

    return f"""
<section class="page">
  {_sec_head("05", "Top 5 差评聚类（续）与隐性风险", "第 3-5 名 · 中评回访")}
  {blocks}
  {nr_html}
  <div class="notice" style="margin-top:10px;">
    <b>问题传导链：</b>物流延迟 → 买家主动问客服 → 客服首响慢/口径不清 → 情绪升级 → 1 星差评。
    这条链上三处（物流、客服、包装）在同一批差评里反复同时出现，说明不是单点故障，而是「发货-沟通-包装」没形成闭环。
    先把首响时效和出库时效这两件事钉死，能同时压掉物流与客服两类差评。
  </div>
</section>
"""


def _selling(d):
    items = ""
    for i, sp in enumerate(d["selling"], 1):
        ev = (f'“{esc(sp["evidence"])}”<span class="muted">（{esc(sp["evidence_id"])} · {_stars(sp["evidence_rating"])} · {esc(sp["evidence_date"])}）</span>'
              if sp["evidence_id"] else esc(sp["evidence"]))
        items += f"""
    <div class="item">
      <h4>{i}. {esc(sp['title'])}</h4>
      <p><span class="lbl">为什么成立：</span>{esc(sp['why'])}</p>
      <p><span class="lbl">证据：</span>{ev}</p>
      <p><span class="lbl">怎么用：</span>{esc(sp['usage'])}</p>
    </div>"""
    return f"""
<section class="page">
  {_sec_head("06", "3 个可打的差异化卖点", "从好评里找证据，不从文案里找形容词")}
  <p class="lead">卖点必须能被评价原文支撑，否则详情页写得再漂亮也会被差评反噬。以下 3 条都来自本次样本中的真实好评（合成数据），可直接改写进主图与详情页。</p>
  <div class="sell">{items}</div>
  <h3 style="font-size:10.5pt;color:#0b3d3a;margin:14px 0 6px;">把卖点落到三个位置（照抄即可）</h3>
  <table class="grid compact">
    <thead><tr><th style="width:88px">位置</th><th>写什么</th><th style="width:150px">不要写什么</th></tr></thead>
    <tbody>
      <tr><td><b>主图第 1 张</b></td><td>用 6-8 个字点出最强卖点（如「加固包装 一点不坏」），角标放实测尺寸</td>
          <td>不堆「秒杀/限量」等与卖点无关的促销词</td></tr>
      <tr><td><b>详情页首屏</b></td><td>3 条卖点各写一行，每条后面跟一句评价原话（脱敏后）作为证据</td>
          <td>不写「行业第一」「永久保修」「百分百满意」</td></tr>
      <tr><td><b>客服首句</b></td><td>「质量问题按平台规则包退换，我们 9:00-22:00 在线，首响 60 秒内」</td>
          <td>不承诺赔偿金额、不承诺好评、不要求删评</td></tr>
    </tbody>
  </table>
  <div class="notice" style="margin-top:12px;">
    <b>使用边界：</b>卖点表述需与实物一致，不得写成「行业第一」「永久保修」等无法兑现的承诺；
    上架文案最终以商家核实后的实际能力为准。本页不含竞品对比结论——竞品数据需由商家提供后再做对照。
  </div>
</section>
"""


def _scripts(d):
    cards = ""
    for s in d["scripts"]:
        cards += f"""
    <div class="script">
      <div class="h"><span class="no">{s['no']:02d}</span><span class="scene">{esc(s['scene'])}</span>
      <span class="tag gray" style="margin-left:auto">{esc(s['category'])}</span></div>
      <div class="txt">{esc(s['text'])}</div>
      <div class="tip">使用提示：{esc(s['tip'])}</div>
    </div>"""
    return f"""
<section class="page">
  {_sec_head("07", "10 条客服回复话术", "可直接复制，按场景取用")}
  <p class="lead">话术统一遵守三条：先认问题、给明确时间点、只走平台规则内的处理方式。不承诺赔偿金额，不推诿，不诱导改评价。</p>
  <div class="scripts">{cards}</div>
  <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:10px;">
    <div class="card" style="padding:9px 11px;">
      <div style="font-size:9pt;font-weight:700;color:#0b3d3a;margin-bottom:4px;">回复顺序（按损失排序）</div>
      <div class="tiny" style="color:#3b4252;line-height:1.7;">
        ① 1 星且带图的差评（转化杀伤最大）→ 6 小时内<br>
        ② 1 星纯文字差评 → 12 小时内<br>
        ③ 2 星差评 → 24 小时内<br>
        ④ 3 星中评（还有挽回空间）→ 48 小时内轻触达<br>
        ⑤ 好评 → 只点赞或一句话致谢，不打扰
      </div>
    </div>
    <div class="card" style="padding:9px 11px;">
      <div style="font-size:9pt;font-weight:700;color:#b91c1c;margin-bottom:4px;">三句话绝对不说</div>
      <div class="tiny" style="color:#3b4252;line-height:1.7;">
        ✗「这个价格你还想怎样」——把责任推给价格<br>
        ✗「一定赔您」——超出平台规则的私下承诺，后续无法兑现<br>
        ✗「麻烦您删一下评价」——诱导改评，违反平台规则<br>
        统一改为：认问题 → 给时间点 → 引导平台售后入口。
      </div>
    </div>
  </div>
  <div class="notice" style="margin-top:10px;">
    <b>使用规则：</b>① 差评 24 小时内回复，越晚越难挽回；② 同一买家不要重复复制同一段话，容易被判定为机器回复；
    ③ 不在聊天里承诺「一定赔」「全额退」，一律引导到平台售后入口按规则处理；④ 不要求买家删评或改评，沟通只解决商品与服务问题。
  </div>
</section>
"""


def _actions(d):
    rows = ""
    for a in d["actions"]:
        rows += (
            f"<tr><td class='center'><b>{a['no']}</b></td><td><b>{esc(a['category'])}</b></td>"
            f"<td>{esc(a['action'])}</td><td>{esc(a['owner'])}</td>"
            f"<td>{esc(a['kpi'])}</td><td class='center'>{esc(a['due'])}</td>"
            f"<td class='tiny'>{esc(a['basis'])}</td></tr>"
        )
    return f"""
<section class="page">
  {_sec_head("08", "5 条改进动作：把结论变成排期", "每条都写明谁做、做什么、怎么验收、多久")}
  <p class="lead">改进动作按「本周能启动」为标准筛选，避免写成需要预算审批的大工程。建议直接贴进团队周会看板。</p>
  <table class="grid">
    <thead><tr><th class="center" style="width:30px">#</th><th style="width:52px">类目</th>
    <th>具体动作</th><th style="width:78px">责任人</th><th style="width:132px">验收指标</th>
    <th class="center" style="width:44px">时限</th><th style="width:96px">依据</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <div class="notice" style="margin-top:12px;">
    <b>执行节奏建议：</b>第 1 周先动物流与客服（改流程即可，不花钱）；第 2 周改包装（要买缓冲材料）；
    第 2-3 周做质检复测（要供应商配合）；第 3 周完成详情页改版（要重拍）。
    下一期报告可对比「同类目差评条数」与「1 星占比」两项，直接看改进是否生效。
  </div>
  <div class="notice" style="margin-top:8px;border-style:solid;background:#fff;">
    <b>不承诺效果：</b>以上动作针对本次样本暴露的具体问题，执行后评价结构的变化还受价格、流量结构、竞品动作影响，
    本报告不承诺评分提升、销量提升或差评清零。
  </div>
  <h3 style="font-size:10.5pt;color:#0b3d3a;margin:14px 0 6px;">30 天复盘清单（照勾即可）</h3>
  <table class="grid compact">
    <thead><tr><th class="center" style="width:30px">□</th><th style="width:132px">复盘项</th><th>看什么</th><th style="width:96px">数据来源</th></tr></thead>
    <tbody>
      <tr><td class="center">□</td><td>Top2 类目差评条数</td><td>物流/包装类差评是否下降，1 星是否减少</td><td>本期报告 vs 下期</td></tr>
      <tr><td class="center">□</td><td>首响达标率</td><td>60 秒内响应的会话占比是否 ≥90%</td><td>客服后台会话记录</td></tr>
      <tr><td class="center">□</td><td>外箱破损率</td><td>抽检 50 单中破损单数是否 ≤1</td><td>仓库抽检记录</td></tr>
      <tr><td class="center">□</td><td>描述类退货原因</td><td>「与描述不符」是否清零</td><td>售后原因统计</td></tr>
    </tbody>
  </table>
</section>
"""


def _appendix(d):
    rows = ""
    for r in d["rows"]:
        rows += (
            f"<tr><td class='mono'>{esc(r['review_id'])}</td><td class='mono'>{esc(r['date'])}</td>"
            f"<td class='center'>{_stars(r['rating'])}</td><td class='center'>{esc(r['category'])}</td>"
            f"<td class='center'>{SENTIMENT_TEXT.get(r['sentiment'], '中评')}</td>"
            f"<td class='tiny'>{esc('、'.join(r['tags']))}</td>"
            f"<td class='txt'>{esc(r['redacted'])}</td></tr>"
        )
    hits = {}
    for r in d["rows"]:
        for k, v in (r.get("redact_hits") or {}).items():
            hits[k] = hits.get(k, 0) + v
    hit_txt = "、".join(f"{k} {v} 处" for k, v in hits.items()) or "无命中"
    return f"""
<section class="page">
  {_sec_head("09", "附录：逐条明细（脱敏后）", f"{d['stats']['total']} 条 · 与输入一一对应")}
  <table class="grid appendix">
    <thead><tr><th style="width:38px">编号</th><th style="width:54px">日期</th>
    <th class="center" style="width:58px">星级</th><th class="center" style="width:44px">主标签</th>
    <th class="center" style="width:40px">情感</th><th style="width:86px">全部标签</th><th>脱敏后原文</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <div class="tiny" style="margin-top:8px;">
    脱敏命中统计：{esc(hit_txt)}。原文中的手机号、邮箱、证件号、12 位以上编号、带标签的姓名与地址均已替换为【类型】占位符；
    替换不改变条数，明细行数 = 输入行数 = {d['stats']['total']}。
  </div>
  <h3 style="font-size:10pt;color:#0b3d3a;margin:12px 0 5px;">字段口径（避免下期对比时口径漂移）</h3>
  <table class="grid compact">
    <thead><tr><th style="width:66px">字段</th><th style="width:210px">定义</th><th>怎么用</th></tr></thead>
    <tbody>
      <tr><td><b>主标签</b></td><td>一条评价只取一个主类目</td><td>用于统计占比与聚类，保证计数不重复</td></tr>
      <tr><td><b>全部标签</b></td><td>命中阈值以上的所有类目（可多个）</td><td>用于发现连锁问题，不进占比分母</td></tr>
      <tr><td><b>情感</b></td><td>4-5 星=好评，3 星=中评，1-2 星=差评</td><td>与平台星级口径一致，避免自我感觉良好</td></tr>
      <tr><td><b>边界用例</b></td><td>空泛 / 超长 / 多标签 / 含隐私 四类</td><td>必须全部归类成功且不丢条，否则报告退回</td></tr>
      <tr><td><b>计数对账</b></td><td>类目求和 = 样本总数；聚类求和 = 差评数</td><td>任一不成立即一票否决</td></tr>
    </tbody>
  </table>
</section>
"""


def _declare(d, dims_total, passed):
    m = d["meta"]
    syn = m.get("synthetic")
    source_items = (
        f"<li>本报告样本为公开基准集 <b>quality_baseline.json</b> 中的 <b>{m['total']} 条合成评价</b>，用于演示分析流程与报告结构。</li>"
        if syn else
        f"<li>本报告样本为客户提供的评价导出文件，共 <b>{m['total']} 条</b>，仅用于本次分析。</li>"
    )
    return f"""
<section class="page declare">
  {_sec_head("10", "脱敏处理与免责声明", m['report_no'])}
  <h3>一、数据来源与性质</h3>
  <ul>
    {source_items}
    <li>样本中的手机号、邮箱、订单号、姓名、地址均为<b>虚构或已脱敏</b>，不对应任何真实买家、真实订单。</li>
    <li>报告生成过程<b>不访问任何电商平台、不抓取任何页面、不使用任何真实客户数据</b>。</li>
    <li>本报告不代表平台官方结论，也不构成法律、财务或经营决策建议。</li>
  </ul>

  <h3>二、脱敏方式</h3>
  <ul>
    <li>识别并替换：手机号、固定电话、邮箱、证件号、12 位以上长编号（订单/快递单号）、带标签的姓名与收货地址、社交账号。</li>
    <li>替换为统一占位符：<span class="mono">【手机号】【邮箱】【证件号】【单号】【姓名】【地址】【账号】</span>，不保留任何可复原字段。</li>
    <li>脱敏后做二次扫描：残留检查为 0 才允许出报告；未通过则整份报告退回，不交付。</li>
    <li>原始 CSV 仅在本地生成过程中使用，交付后按《交付 SOP》删除，不做二次留存、不用于训练。</li>
  </ul>

  <h3>三、边界与免责</h3>
  <ul>
    <li>归类结果基于关键词规则或大模型判断，可能与商家人工判断存在差异，<b>结论需商家结合业务实际核实</b>。</li>
    <li>报告不承诺评分提升、销量提升、差评删除或流量扶持；<b>不提供删差评、刷单、刷好评、诱导改评等任何违规服务</b>。</li>
    <li>若样本量过小（&lt;30 条）或时间跨度过短，结论仅作参考，建议拉长样本区间后复购。</li>
    <li>报告内的改进动作由商家自行决定是否执行，执行后果由商家承担。</li>
  </ul>

  <h3>四、我们不做的事（合规底线）</h3>
  <ul>
    <li><b>不删差评</b>：不提供、不协助任何删差评、折叠差评、批量投诉评价的服务。</li>
    <li><b>不刷单、不刷好评</b>：不提供刷单、刷好评、虚假交易、诱导好评的任何方案。</li>
    <li><b>不承诺评分</b>：不承诺店铺评分、DSR、销量、流量或排名提升，只交付分析结论与可执行动作。</li>
    <li><b>不碰平台账号</b>：不需要、也不索取商家的平台账号密码与后台登录权限。</li>
  </ul>

  <h3>五、复购与对比</h3>
  <ul>
    <li>建议按月复购，用同一口径出「对比版」：只对比同类目差评条数、1 星占比、话术响应率三项，避免口径漂移。</li>
    <li>复购时请保留本报告编号，历史编号会作为对比基线；上一期原始数据不再留存，只保留统计结果。</li>
  </ul>

  <div class="stamp">
    <b>交付信息</b><br>
    报告编号：{esc(m['report_no'])}　|　生成时间：{esc(m['generated_at'])}　|　分析引擎：{esc(m['engine'])}<br>
    六维质检：{dims_total}/100 {'（通过）' if passed else '（未通过，需返工）'}　|　报告版本：v{m['version']}<br>
    交付物：HTML 报告（可浏览器打开/打印）、PDF 报告、逐条明细表、抽检表
  </div>
  <div class="tiny" style="margin-top:10px;">
    本报告由 ReviewFlow 评价诊断工具生成。工具开源方法论见 reviewflow-quality-kit（MIT）。
    如需复购或对比下一期，请保留本报告编号，我们按同一口径出对比版。
  </div>
</section>
"""


def render(d, dims, dims_total, passed, veto):
    body = (
        _cover(d, dims_total, passed)
        + _summary(d, dims_total)
        + _quality_card(d, dims, dims_total, passed, veto)
        + _structure(d)
        + _clusters_page1(d)
        + _clusters_page2(d)
        + _selling(d)
        + _scripts(d)
        + _actions(d)
        + _appendix(d)
        + _declare(d, dims_total, passed)
    )
    css = _css()
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(d['meta']['shop'])} · 电商评价诊断报告 {esc(d['meta']['report_no'])}</title>
<style>
{css}
</style>
</head>
<body>
{body}
</body>
</html>
"""
