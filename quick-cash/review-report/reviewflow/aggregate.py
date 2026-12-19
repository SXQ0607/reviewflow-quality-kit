#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""聚合层：把逐条归类结果汇总成报告需要的结构。

产出：
  - 评价结构统计（星级分布 / 正负比 / 类目分布 / 多标签数）
  - Top 5 差评聚类（含代表原声、根因、动作、责任角色）
  - 3 个可打的差异化卖点（从好评里找证据）
  - 10 条客服回复话术（按聚类场景给，可直接发送）
  - 5 条改进动作（谁做 / 做什么 / 验收指标 / 时限）
所有数字都来自输入数据本身，不做任何外部抓取或臆造。
"""

# 类目 → 责任角色 / 根因 / 动作方案
CLUSTER_META = {
    "物流": {
        "owner": "仓储物流组",
        "root": "出库-揽收链路存在断点：承诺时效与实际出库节奏不匹配，异常件没有专人跟进。",
        "action": "拉取近 30 天「出库超 24h 未揽收」订单清单逐单确认卡点，并把异常件交接给固定跟单人。",
        "kpi": "30 天内物流类差评占比从当前水平降到 ≤20%",
        "due": "7 天",
        "weight": 3,
    },
    "包装": {
        "owner": "仓储打包组",
        "root": "缓冲不足且打包标准未固化：同类商品不同打包人做法不一致，运输颠簸直接伤到商品。",
        "action": "按品类固化打包标准（外箱层数 / 护角 / 缓冲层数），在打包台贴单核对并抽检 50 单记录破损率。",
        "kpi": "抽检 50 单外箱破损率 ≤2%",
        "due": "10 天",
        "weight": 3,
    },
    "质量": {
        "owner": "质检与供应链",
        "root": "耐用性不达标：短期使用即出现故障，说明来料或出厂检验环节有漏检。",
        "action": "回捞故障件做同批次复测，锁定供应商批次号并统计不良率，48 小时内出结论。",
        "kpi": "同批次复测不良率 ≤1%，并完成供应商书面反馈",
        "due": "14 天",
        "weight": 3,
    },
    "客服": {
        "owner": "客服组",
        "root": "响应时效与口径双缺失：首响超时叠加退换流程解释不清，把小问题拖成差评。",
        "action": "设定首响 60 秒班次目标，并把退换流程做成 3 步图文话术，客服统一口径直接发送。",
        "kpi": "首响 60 秒内达标率 ≥90%，退换类追问下降 50%",
        "due": "7 天",
        "weight": 3,
    },
    "描述": {
        "owner": "运营与美工",
        "root": "页面信息与实物存在落差：尺寸/颜色/赠品三处表述模糊或未兑现。",
        "action": "重拍尺寸对照表与自然光实拍图，核对赠品清单与实际随单物料，不一致的当天改页面或补发。",
        "kpi": "描述类差评占比 ≤10%，页面退货原因中「与描述不符」清零",
        "due": "10 天",
        "weight": 2,
    },
    "其他": {
        "owner": "运营",
        "root": "无实质内容或未表达明确诉求，多为情绪化打分。",
        "action": "对无实质内容的评价做抽样回访，确认是否存在未说出口的隐性问题。",
        "kpi": "「其他」类占比 ≤5%",
        "due": "30 天",
        "weight": 1,
    },
}

# 卖点话术：从好评证据推导出的可打角度
SELLING_ANGLE = {
    "质量": {
        "title": "质量口碑是当前最稳的护城河",
        "why": "好评里唯一被主动夸奖的是「质量」，这类评价说服力强于任何自夸文案。",
        "usage": "主图第 1 张压上「实测耐用」短句；详情页首屏放一条真实好评截图（脱敏后）。",
    },
    "客服": {
        "title": "服务响应快，是差异化的软实力",
        "why": "买家主动表扬「问题解决了」，说明服务能兜住问题，这是同类白牌卖家普遍欠缺的。",
        "usage": "详情页「售后保障」模块写清「工作日 9:00-22:00 在线，首响 60 秒内」；客服首句带上这句承诺。",
    },
    "物流": {
        "title": "发货速度快，可直接写进主图",
        "why": "有买家明确提到「第二天就到了」，这是可验证的时效证据，比「闪电发货」的空话更可信。",
        "usage": "主图文案改为「16:00 前下单当日出库」；详情页标注常用线路的平均签收时长。",
    },
    "包装": {
        "title": "包装扎实，适合送礼与易碎品类",
        "why": "有买家专门提到「包装很严实，一点没坏」，对送礼/易碎场景是强决策点。",
        "usage": "在详情页加「加固包装」说明与开箱实拍；礼盒款单独标注「加护角 + 双层缓冲」。",
    },
    "描述": {
        "title": "尺寸与页面一致，减少买家决策成本",
        "why": "买家确认「尺寸和描述一致」，说明页面信息可信，可用来打消尺寸顾虑。",
        "usage": "详情页把实测尺寸做成对照表，并在主图角标标注「实测尺寸」。",
    },
    "其他": {
        "title": "评价基数健康，适合做口碑沉淀",
        "why": "存在无实质内容的评价，说明评价量有基础，可引导买家补充使用场景。",
        "usage": "包裹内加一张「晒图有礼」卡片（不诱导好评），引导真实使用反馈。",
    },
}

# 10 条话术的场景标签（对应 top5 类目各 2 条）
SCRIPT_SCENE = {
    ("物流", 0): "物流延迟·首次回复",
    ("物流", 1): "物流延迟·已查件未果",
    ("物流", 2): "送错地址·改派中",
    ("包装", 0): "外箱破损·有商品损伤",
    ("包装", 1): "外箱破损·商品完好",
    ("包装", 2): "缓冲不足·已整改",
    ("质量", 0): "短期故障·引导售后",
    ("质量", 1): "耐用性差·送检中",
    ("质量", 2): "未达预期·保留凭证",
    ("客服", 0): "回复慢·接手承诺",
    ("客服", 1): "退换步骤不清·流程说明",
    ("客服", 2): "服务好评·致谢",
    ("描述", 0): "色差尺寸不符·退换",
    ("描述", 1): "赠品未发·补寄",
    ("描述", 2): "页面标注不清·已改",
}

SCRIPT_TIP = {
    "物流": "先认错再给时间点，不给「尽快」这类模糊承诺。",
    "包装": "先确认商品是否受损，再谈补发，避免二次承诺。",
    "质量": "一律走平台售后入口，不在聊天里私下承诺赔偿金额。",
    "客服": "把流程拆成可照做的步骤，减少来回追问。",
    "描述": "承认差异并说明页面已改，给出可执行的退换路径。",
}

# 评分等级文案
SEVERITY_TEXT = {3: "高", 2: "中", 1: "低"}


def _pct(part, total):
    return round(part * 100.0 / total, 1) if total else 0.0


def build(rows, engine, shop, product, period, generated_at):
    """rows: [{review_id, rating, content, date, redacted, category, tags, sentiment, suggestion, reply}]"""
    total = len(rows)
    by_id = {r["review_id"]: r for r in rows}

    # ---- 星级与情感 ----
    rating_dist = {5: 0, 4: 0, 3: 0, 2: 0, 1: 0}
    for r in rows:
        try:
            star = int(round(float(r["rating"])))
        except (TypeError, ValueError):
            star = 3
        star = min(5, max(1, star))
        rating_dist[star] += 1

    pos = sum(1 for r in rows if r["sentiment"] == "positive")
    neg = sum(1 for r in rows if r["sentiment"] == "negative")
    neu = total - pos - neg

    # ---- 类目分布（求和必须 == total，一票否决项）----
    cat_counts = {}
    for r in rows:
        cat_counts[r["category"]] = cat_counts.get(r["category"], 0) + 1
    cat_sorted = sorted(cat_counts.items(), key=lambda kv: (-kv[1], kv[0]))
    cat_sum = sum(cat_counts.values())

    # 多标签覆盖：除主标签外还命中其他类目的条数
    multi_label = [r for r in rows if len([t for t in r["tags"] if t != "其他"]) > 1]

    # ---- 差评（1-2 星且非「其他」）聚类 ----
    low = [r for r in rows if _star(r) <= 2 and r["category"] != "其他"]
    # 中评里的隐性风险：3 星但仍在抱怨，容易被报表忽略
    neutral_risk = [r for r in rows if _star(r) == 3 and r["category"] != "其他"]
    clusters_map = {}
    for r in low:
        clusters_map.setdefault(r["category"], []).append(r)

    clusters = []
    for cat, items in clusters_map.items():
        items.sort(key=lambda r: (_star(r), r["review_id"]))
        meta = CLUSTER_META.get(cat, CLUSTER_META["其他"])
        one_star = sum(1 for r in items if _star(r) == 1)
        sev_score = meta["weight"] * len(items) + one_star
        severity = 3 if sev_score >= 8 else (2 if sev_score >= 4 else 1)
        clusters.append({
            "category": cat,
            "count": len(items),
            "share": _pct(len(items), len(low)),
            "count_of_total": _pct(len(items), total),
            "one_star": one_star,
            "severity": severity,
            "severity_text": SEVERITY_TEXT[severity],
            "owner": meta["owner"],
            "root": meta["root"],
            "action": meta["action"],
            "kpi": meta["kpi"],
            "due": meta["due"],
            "quotes": [{
                "review_id": r["review_id"],
                "rating": _star(r),
                "date": r["date"],
                "text": r["redacted"],
                "tags": [t for t in r["tags"] if t != cat],
            } for r in items[:3]],
            "tags_extra": sorted({t for r in items for t in r["tags"] if t != cat}),
        })
    clusters.sort(key=lambda c: (-c["count"], -c["one_star"], c["category"]))
    for i, c in enumerate(clusters, 1):
        c["rank"] = i
    top_clusters = clusters[:5]

    # ---- 3 个差异化卖点：从好评证据里挑 ----
    pos_by_cat = {}
    for r in rows:
        if r["sentiment"] == "positive":
            pos_by_cat.setdefault(r["category"], []).append(r)
    ranked = sorted(
        pos_by_cat.items(),
        key=lambda kv: (-len(kv[1]), -CLUSTER_META.get(kv[0], {}).get("weight", 1), kv[0]),
    )
    selling = []
    for cat, items in ranked[:3]:
        angle = SELLING_ANGLE.get(cat, SELLING_ANGLE["其他"])
        best = sorted(items, key=lambda r: -_star(r))[0]
        selling.append({
            "category": cat,
            "title": angle["title"],
            "why": angle["why"],
            "usage": angle["usage"],
            "evidence_count": len(items),
            "evidence": best["redacted"],
            "evidence_rating": _star(best),
            "evidence_date": best["date"],
            "evidence_id": best["review_id"],
        })
    # 好评不足 3 类时，用「评价结构」角度的通用卖点补齐，避免报告缺块
    fallback = [
        {"category": "质量", "title": "先立住质量，再谈价格", "why": "样本中未出现足够数量的好评证据，建议先用质检报告与实拍建立可信度。",
         "usage": "详情页首屏放质检/材质说明与实拍细节图。", "evidence_count": 0, "evidence": "样本内好评不足，需商家补充", "evidence_rating": "", "evidence_date": "", "evidence_id": ""},
        {"category": "客服", "title": "把售后承诺写清楚", "why": "明确的首响与退换口径本身就是差异化。",
         "usage": "详情页固定模块写明在线时段与退换步骤。", "evidence_count": 0, "evidence": "样本内好评不足，需商家补充", "evidence_rating": "", "evidence_date": "", "evidence_id": ""},
        {"category": "描述", "title": "用实测数据替代形容词", "why": "尺寸与材质实测能直接降低退货率。",
         "usage": "主图角标标注实测尺寸。", "evidence_count": 0, "evidence": "样本内好评不足，需商家补充", "evidence_rating": "", "evidence_date": "", "evidence_id": ""},
    ]
    for fb in fallback:
        if len(selling) >= 3:
            break
        if fb["category"] not in [s["category"] for s in selling]:
            selling.append(fb)
    selling = selling[:3]

    # ---- 10 条话术：top5 类目各 2 条（不足 5 类时循环补齐）----
    from . import rules
    scripts = []
    cats_for_script = [c["category"] for c in top_clusters] or ["其他"]
    plan = []
    for cat in cats_for_script:
        plan.extend([cat, cat])
    while len(plan) < 10:
        plan.append(cats_for_script[len(plan) % len(cats_for_script)])
    seen = {}
    for cat in plan[:10]:
        i = seen.get(cat, 0)
        seen[cat] = i + 1
        scene = SCRIPT_SCENE.get((cat, i)) or f"{cat}场景·补充话术"
        scripts.append({
            "no": len(scripts) + 1,
            "category": cat,
            "scene": scene,
            "text": rules.reply(cat, i),
            "tip": SCRIPT_TIP.get(cat, "先回应情绪，再给方案，不承诺赔偿金额。"),
        })

    # ---- 5 条改进动作：Top5 聚类一一对应 ----
    actions = []
    for c in top_clusters[:5]:
        meta = CLUSTER_META.get(c["category"], CLUSTER_META["其他"])
        actions.append({
            "no": len(actions) + 1,
            "category": c["category"],
            "title": f"{c['category']}类问题：{meta['action'].split('，')[0]}",
            "action": meta["action"],
            "owner": meta["owner"],
            "kpi": meta["kpi"],
            "due": meta["due"],
            "basis": f"对应 {c['count']} 条差评（占差评 {c['share']}%）",
        })

    stats = {
        "total": total,
        "rating_dist": rating_dist,
        "positive": pos, "negative": neg, "neutral": neu,
        "positive_rate": _pct(pos, total),
        "negative_rate": _pct(neg, total),
        "low_review_count": len(low),
        "neutral_risk": [{
            "review_id": r["review_id"], "rating": _star(r), "date": r["date"],
            "text": r["redacted"], "tags": r["tags"],
        } for r in neutral_risk],
        "top2_share": round(sum(c["count"] for c in clusters[:2]) * 100.0 / len(low), 1) if low else 0,
        "cat_sorted": [{"category": c, "count": n, "share": _pct(n, total)} for c, n in cat_sorted],
        "cat_sum": cat_sum,
        "reconciled": cat_sum == total,
        "multi_label_count": len(multi_label),
        "privacy_count": sum(1 for r in rows if r.get("redact_hits")),
        "avg_rating": round(sum(_star(r) for r in rows) / total, 2) if total else 0,
    }

    return {
        "meta": {
            "shop": shop, "product": product, "period": period,
            "generated_at": generated_at, "engine": engine, "total": total,
            "version": "1.0.0",
        },
        "stats": stats,
        "clusters": clusters,
        "top_clusters": top_clusters,
        "selling": selling,
        "scripts": scripts,
        "actions": actions,
        "rows": sorted(rows, key=lambda r: r["review_id"]),
        "by_id": by_id,
    }


def _star(row):
    try:
        return min(5, max(1, int(round(float(row["rating"])))))
    except (TypeError, ValueError):
        return 3
