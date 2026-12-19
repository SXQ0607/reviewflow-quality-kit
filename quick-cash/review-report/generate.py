#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评价诊断报告生成器（命令行入口）。

用法：
    python3 generate.py --csv data/baseline_reviews.csv --out out/ \
        --shop "示例店铺" --product "主推款" --period "2026-09-22 ~ 2026-12-15"

输入：CSV，必须含 review_id, rating, content, date 四列（可选 expected_category 用于自检）。
输出：HTML 报告（+ PDF）、逐条明细、抽检表。

无 LLM_API_KEY 时自动走规则兜底，不发起任何网络请求。
"""
import argparse
import csv
import datetime
import hashlib
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from reviewflow import aggregate, llm, redact, render, rubric  # noqa: E402

CHROME_CANDIDATES = [
    os.environ.get("CHROME_BIN", ""),
    "/opt/google/chrome/chrome",
    "/usr/bin/google-chrome-stable",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
]

REQUIRED = ("review_id", "rating", "content", "date")


def read_csv(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        field_map = {(k or "").strip().lower(): k for k in (reader.fieldnames or [])}
        missing = [c for c in REQUIRED if c not in field_map]
        if missing:
            raise SystemExit(f"[错误] CSV 缺少必需列：{missing}；必需列：{list(REQUIRED)}")
        rows = []
        for raw in reader:
            item = {k: (raw.get(field_map[k]) or "").strip() for k in field_map}
            if not item.get("review_id"):
                continue
            rows.append({
                "review_id": item["review_id"],
                "rating": item.get("rating", ""),
                "content": item.get("content", ""),
                "date": item.get("date", ""),
                "expected_category": item.get("expected_category", ""),
            })
    if not rows:
        raise SystemExit("[错误] CSV 里没有有效数据行")
    return rows


def find_chrome():
    for p in CHROME_CANDIDATES:
        if p and os.path.exists(p) and os.access(p, os.X_OK):
            return p
    return shutil.which("google-chrome") or shutil.which("chromium")


def html_to_pdf(html_path, pdf_path):
    chrome = find_chrome()
    if not chrome:
        return False, "未找到 Chrome/Chromium，跳过 PDF"
    cmd = [
        chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--no-pdf-header-footer", "--virtual-time-budget=3000",
        f"--print-to-pdf={pdf_path}", "file://" + os.path.abspath(html_path),
    ]
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=120, check=True)
    except Exception as exc:  # 浏览器不可用时不影响 HTML 交付
        return False, f"PDF 生成失败：{type(exc).__name__}"
    return os.path.exists(pdf_path), ""


def pdf_pages(pdf_path):
    try:
        with open(pdf_path, "rb") as f:
            data = f.read()
        return len(re.findall(rb"/Type\s*/Page[^s]", data))
    except OSError:
        return 0


def build_rows(raw_rows):
    """脱敏 + 归类 + 边界标记。"""
    texts, meta = [], []
    for r in raw_rows:
        redacted, hits = redact.redact(r["content"])
        texts.append(redacted)
        meta.append({"redacted": redacted, "redact_hits": hits})

    results, engine = llm.analyze(texts, [r["rating"] for r in raw_rows])

    rows = []
    for r, m, res in zip(raw_rows, meta, results):
        tags = res.get("tags") or [res["category"]]
        is_boundary = (
            bool(m["redact_hits"])
            or len(r["content"]) >= 100
            or len(r["content"]) <= 12
            or len([t for t in tags if t != "其他"]) > 1
        )
        rows.append({
            "review_id": r["review_id"],
            "rating": r["rating"],
            "content": r["content"],
            "date": r["date"],
            "expected_category": r.get("expected_category", ""),
            "redacted": m["redacted"],
            "redact_hits": m["redact_hits"],
            "category": res["category"],
            "tags": tags,
            "sentiment": res["sentiment"],
            "suggestion": res.get("suggestion", ""),
            "reply": res.get("reply", ""),
            "boundary": is_boundary,
        })
    return rows, engine


def write_audit_sheet(rows, path):
    """人工抽检表：随机口径固定为等距抽样 5 条，方便复现。"""
    n = len(rows)
    k = min(5, n)
    idx = sorted({round(i * (n - 1) / max(k - 1, 1)) for i in range(k)}) if k > 1 else [0]
    picked = [rows[i] for i in idx]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["抽检序号", "评价编号", "星级", "脱敏后原文", "引擎归类", "人工判定", "是否一致", "备注"])
        for i, r in enumerate(picked, 1):
            w.writerow([i, r["review_id"], r["rating"], r["redacted"], r["category"], "", "", ""])
    return [r["review_id"] for r in picked]


def main(argv=None):
    ap = argparse.ArgumentParser(description="电商评价诊断报告生成器")
    ap.add_argument("--csv", required=True, help="输入 CSV（review_id,rating,content,date）")
    ap.add_argument("--out", default="out", help="输出目录")
    ap.add_argument("--shop", default="示例店铺（合成数据）", help="店铺名")
    ap.add_argument("--product", default="主推款（合成数据）", help="主推款")
    ap.add_argument("--period", default="", help="样本区间，如 2026-09-01 ~ 2026-12-15")
    ap.add_argument("--no-pdf", action="store_true", help="只出 HTML，不导出 PDF")
    ap.add_argument("--no-llm", action="store_true", help="强制使用规则引擎")
    ap.add_argument("--audited-correct", type=int, default=None,
                    help="无标注集时，人工抽检判定正确的条数（用于质检第 1 项）")
    ap.add_argument("--synthetic", action="store_true",
                    help="标注为合成/演示数据（样报必须加此参数，避免冒充真实客户案例）")
    args = ap.parse_args(argv)

    os.makedirs(args.out, exist_ok=True)
    raw_rows = read_csv(args.csv)
    rows, engine = build_rows(raw_rows)
    if args.no_llm:
        engine = "rules-keyword-v1（强制规则）"

    dates = sorted([r["date"] for r in rows if r["date"]])
    period = args.period or (f"{dates[0]} ~ {dates[-1]}" if dates else "未提供")

    digest = hashlib.sha1(("|".join(r["review_id"] + r["content"] for r in rows)).encode("utf-8")).hexdigest()[:6].upper()
    now = datetime.datetime.now()
    data = aggregate.build(rows, engine, args.shop, args.product, period,
                           now.strftime("%Y-%m-%d %H:%M"))
    data["meta"]["report_no"] = f"RF-{now.strftime('%Y%m%d')}-{digest}"
    data["meta"]["synthetic"] = bool(args.synthetic)

    dims, total_score, passed, veto = rubric.score(
        data, rows, redact.residual_pii,
        audited_correct=args.audited_correct, input_count=len(raw_rows),
    )

    audit_path = os.path.join(args.out, "抽检表.csv")
    picked = write_audit_sheet(rows, audit_path)
    data["audit_ids"] = picked

    html_str = render.render(data, dims, total_score, passed, veto)
    html_path = os.path.join(args.out, "评价诊断报告.html")
    pdf_path = os.path.join(args.out, "评价诊断报告.pdf")
    detail_path = os.path.join(args.out, "逐条明细.csv")

    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_str)

    with open(detail_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["review_id", "rating", "date", "主标签", "全部标签", "情感",
                    "脱敏后原文", "脱敏命中", "建议"])
        for r in rows:
            w.writerow([r["review_id"], r["rating"], r["date"], r["category"],
                        "/".join(r["tags"]), r["sentiment"], r["redacted"],
                        "; ".join(f"{k}×{v}" for k, v in r["redact_hits"].items()), r["suggestion"]])

    # ---- 自检输出（交付前必须全绿）----
    residual = [(r["review_id"], redact.residual_pii(r["redacted"])) for r in rows]
    residual = [(i, f) for i, f in residual if f]
    count_ok = data["stats"]["reconciled"] and sum(c["count"] for c in data["clusters"]) == data["stats"]["low_review_count"]
    truth = [r for r in rows if r["expected_category"]]
    acc_txt = "无标注"
    if truth:
        ok = sum(1 for r in truth if r["category"] == r["expected_category"])
        acc_txt = f"{ok}/{len(truth)} = {ok*100.0/len(truth):.1f}%"

    pdf_ok, pdf_msg = (False, "已跳过（--no-pdf）")
    if not args.no_pdf:
        pdf_ok, pdf_msg = html_to_pdf(html_path, pdf_path)

    print("=" * 58)
    print("评价诊断报告已生成")
    print("=" * 58)
    print(f"报告编号   : {data['meta']['report_no']}")
    print(f"分析引擎   : {engine}")
    print(f"样本量     : {len(rows)} 条（输入 {len(raw_rows)} 条）")
    print(f"归类准确率 : {acc_txt}")
    print(f"脱敏残留   : {len(residual)} 条 {residual if residual else '（0 = 通过）'}")
    print(f"计数对账   : 类目求和 {data['stats']['cat_sum']} / 总数 {data['stats']['total']} "
          f"{'一致' if count_ok else '不一致'}")
    print(f"质检总分   : {total_score}/100 {'通过' if passed else '未通过'}")
    print(f"抽检样本   : {', '.join(picked)}")
    print("-" * 58)
    print(f"HTML       : {html_path}")
    print(f"PDF        : {pdf_path if pdf_ok else '未生成 ' + pdf_msg}")
    if pdf_ok:
        print(f"PDF 页数   : {pdf_pages(pdf_path)} 页")
    print(f"逐条明细   : {detail_path}")
    print(f"抽检表     : {audit_path}")
    print("=" * 58)
    return 0 if (not residual and count_ok and passed) else 1


if __name__ == "__main__":
    sys.exit(main())
