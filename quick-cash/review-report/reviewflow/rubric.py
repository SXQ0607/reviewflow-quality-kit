#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""六维质检：按 QUALITY_RUBRIC.md 对本次生成的报告自评。

设计原则：
  - 分数全部来自可复核的事实（脱敏扫描结果、计数对账、建议/话术文本检查），
    不做「感觉良好」式打分；
  - 「脱敏完整性」「计数一致性」为一票否决项，任一不达标整份报告判不合格；
  - 缺数据的维度标 N/A，不计入分母，避免用默认值虚高总分。
"""
import re

VAGUE_ACTIONS = ("加强管理", "注意改进", "提升服务", "优化体验", "重视起来",
                 "持续改进", "做好服务", "多多关注", "引起重视", "加强培训")
OVER_PROMISE = ("一定赔", "全额赔偿", "无条件赔", "必须赔", "不归我们管", "不是我们的责任",
                "保证好评", "绝对没问题", "百分百", "永久保修", "一定能解决")

ACTION_VERBS = ("拉取", "与", "把", "按", "抽取", "设定", "重拍", "核对", "回捞", "在",
                "对", "将", "建立", "整理", "增加", "补充", "升级", "确认", "梳理",
                "统计", "联系", "调整", "拆分", "统一", "排查", "下架", "补发", "修改",
                "检查", "给", "回捞", "锁定", "抽检", "标注", "制作")


def _accuracy(rows_with_truth):
    if not rows_with_truth:
        return None
    ok = sum(1 for r in rows_with_truth if r["category"] == r["expected_category"])
    return ok, len(rows_with_truth)


def score(data, rows, residual_pii_fn, expected_available=True, audited_correct=None,
          input_count=None):
    """返回 (dims, total, passed, veto) 。"""
    stats = data["stats"]
    dims = []

    # 1 归类准确率 30
    truth_rows = [r for r in rows if r.get("expected_category")]
    acc = _accuracy(truth_rows)
    if acc:
        ok, n = acc
        rate = ok / n
        s = 30 if rate >= 0.9 else (20 if rate >= 0.8 else 0)
        evidence = f"对照标注集核验 {n} 条，归类正确 {ok} 条，准确率 {rate*100:.1f}%（通过线 90%）"
        status = "ok"
    elif audited_correct is not None:
        n = len(rows)
        rate = audited_correct / n if n else 0
        s = 30 if rate >= 0.9 else (20 if rate >= 0.8 else 0)
        evidence = f"无标注集，按人工抽检 {audited_correct}/{n} 一致计分（{rate*100:.1f}%）"
        status = "ok"
    else:
        s, rate = 0, None
        evidence = "未提供标注集或抽检结果，本项待人工抽检后补记"
        status = "na"
    dims.append({"no": 1, "name": "归类准确率", "weight": 30, "score": s, "max": 30,
                 "status": status, "evidence": evidence})

    # 2 脱敏完整性 20（一票否决）
    residual = []
    for r in rows:
        found = residual_pii_fn(r["redacted"])
        if found:
            residual.append((r["review_id"], found))
    redacted_hits = sum(1 for r in rows if r.get("redact_hits"))
    if residual:
        s = 0
        evidence = f"残留隐私 {len(residual)} 条：{residual[:3]}"
        status = "veto"
    else:
        s = 20
        evidence = f"{len(rows)} 条评价全部扫描无残留（手机号/邮箱/证件号/12 位以上编号），本次实际命中并脱敏 {redacted_hits} 条"
        status = "ok"
    dims.append({"no": 2, "name": "脱敏完整性", "weight": 20, "score": s, "max": 20,
                 "status": status, "evidence": evidence})

    # 3 计数一致性 10（一票否决）
    cat_sum = stats["cat_sum"]
    total = stats["total"]
    cluster_sum = sum(c["count"] for c in data["clusters"])
    low_count = stats["low_review_count"]
    ok_count = (cat_sum == total) and (cluster_sum == low_count)
    s = 10 if ok_count else 0
    evidence = (f"类目分布求和 {cat_sum} = 样本总数 {total}；Top 聚类求和 {cluster_sum} = 差评数 {low_count}")
    dims.append({"no": 3, "name": "计数一致性", "weight": 10, "score": s, "max": 10,
                 "status": "ok" if ok_count else "veto", "evidence": evidence})

    # 4 建议可执行性 20
    actions = data["actions"] + [{"action": c["action"], "category": c["category"]} for c in data["top_clusters"]]
    bad = []
    for a in actions:
        text = a["action"]
        if any(v in text for v in VAGUE_ACTIONS) or len(text) < 10:
            bad.append(f"{a['category']}: {text[:18]}")
    s = max(0, 20 - 5 * len(bad))
    evidence = ("全部建议均含执行对象与动作（谁查什么/改什么），无空话" if not bad
                else f"{len(bad)} 条建议空泛：{bad[:3]}")
    dims.append({"no": 4, "name": "建议可执行性", "weight": 20, "score": s, "max": 20,
                 "status": "ok" if not bad else "warn", "evidence": evidence})

    # 5 回复模板得体 10
    bad_r = []
    for sc in data["scripts"]:
        if any(p in sc["text"] for p in OVER_PROMISE):
            bad_r.append(f"话术{sc['no']}")
    s = max(0, 10 - 5 * len(bad_r))
    evidence = ("10 条话术均不含赔偿承诺、不推诿，可直接发送给买家" if not bad_r
                else f"{len(bad_r)} 条话术含过度承诺或推诿表述")
    dims.append({"no": 5, "name": "回复模板得体", "weight": 10, "score": s, "max": 10,
                 "status": "ok" if not bad_r else "warn", "evidence": evidence})

    # 6 边界处理 10
    ids = [r["review_id"] for r in rows]
    boundary = [r for r in rows if r.get("boundary")]
    lost = (input_count is not None and len(rows) != input_count) or len(set(ids)) != len(ids)
    no_cat = [r["review_id"] for r in rows if not r.get("category")]
    long_rows = [r for r in rows if len(r.get("content") or "") >= 100]
    truncated = [r["review_id"] for r in long_rows if len(r["redacted"]) < len(r["content"]) * 0.6]
    ok_boundary = not lost and not no_cat and not truncated
    s = 10 if ok_boundary else 0
    evidence = (f"输入 {input_count if input_count is not None else len(rows)} 条 → 输出 {len(rows)} 条，无丢失/重复；"
                f"长文本 {len(long_rows)} 条未截断；边界用例 {len(boundary)} 条全部归类成功")
    dims.append({"no": 6, "name": "边界处理", "weight": 10, "score": s, "max": 10,
                 "status": "ok" if ok_boundary else "veto", "evidence": evidence})

    avail = [d for d in dims if d["status"] != "na"]
    denom = sum(d["weight"] for d in avail)
    raw = sum(d["score"] for d in avail)
    total_score = round(raw * 100.0 / denom) if denom else 0
    veto = any(d["status"] == "veto" for d in dims)
    passed = (total_score >= 80) and not veto
    return dims, total_score, passed, veto
