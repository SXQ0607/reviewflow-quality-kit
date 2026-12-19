#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LLM 接入层：复用仓库 analyzer.py 的 llm_classify / repair_json。

analyzer.py 原样引用（未修改），只在此处补两件事：
  1) 给请求加 Authorization 头（OpenAI 兼容网关需要 LLM_API_KEY）；
  2) 分批调用 + 失败逐条回落规则，保证任何一条评价都不会丢。

环境变量：
  LLM_ENDPOINT  默认 http://127.0.0.1:11434/v1/chat/completions
  LLM_API_KEY   未设置 → 视为无 key，直接走规则兜底，不发任何请求
  LLM_MODEL     默认 qwen2.5:7b
  LLM_TIMEOUT   默认 120 秒
"""
import json
import os
import urllib.request

from . import analyzer
from . import rules

BATCH_SIZE = 20


def llm_available():
    """有 key 且设置了 endpoint 才认为可用；避免无 key 时误发请求。"""
    return bool(os.environ.get("LLM_API_KEY"))


def _install_http_patch():
    """给 analyzer 注入带鉴权头的请求函数（不改动 analyzer.py 源文件）。"""
    endpoint = os.environ.get("LLM_ENDPOINT", "http://127.0.0.1:11434/v1/chat/completions")
    model = os.environ.get("LLM_MODEL", "qwen2.5:7b")
    timeout = int(os.environ.get("LLM_TIMEOUT", "120"))
    api_key = os.environ.get("LLM_API_KEY", "")

    def _llm_raw(prompt):
        payload = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "stream": False,
        }, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = "Bearer " + api_key
        req = urllib.request.Request(endpoint, data=payload, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        try:
            return json.loads(raw)["choices"][0]["message"]["content"]
        except Exception:
            return raw

    analyzer._llm_raw = _llm_raw


def analyze(texts, ratings=None, allow_llm=True):
    """返回 (逐条结果列表, 引擎标识)。逐条结果字段：category/tags/sentiment/scores/suggestion/reply。

    LLM 可用时：LLM 给 category/suggestion/reply，规则补 tags 与 sentiment；
    LLM 单条解析失败或返回非法类目 → 该条回落规则，不影响整批。
    """
    if ratings is None:
        ratings = [None] * len(texts)
    results = [rules.classify_one(t, r) for t, r in zip(texts, ratings)]
    engine = "rules-keyword-v1"

    if not (allow_llm and llm_available()):
        for i, r in enumerate(results):
            r["suggestion"] = rules.suggest(r["category"], i)
            r["reply"] = rules.reply(r["category"], i)
        return results, engine

    _install_http_patch()
    engine = "llm+" + os.environ.get("LLM_MODEL", "qwen2.5:7b")
    llm_ok = 0
    for start in range(0, len(texts), BATCH_SIZE):
        batch = texts[start:start + BATCH_SIZE]
        out = analyzer.llm_classify(batch)
        if not out:
            continue
        for local_i, item in out.items():
            idx = start + local_i - 1
            if not (0 <= idx < len(results)):
                continue
            cat = item.get("category") or "其他"
            results[idx]["category"] = cat
            if cat not in results[idx]["tags"]:
                results[idx]["tags"] = [cat] + [t for t in results[idx]["tags"] if t != "其他"]
            results[idx]["suggestion"] = item.get("suggestion") or rules.suggest(cat, idx)
            results[idx]["reply"] = item.get("reply") or rules.reply(cat, idx)
            llm_ok += 1

    for i, r in enumerate(results):
        r.setdefault("suggestion", rules.suggest(r["category"], i))
        r.setdefault("reply", rules.reply(r["category"], i))
        if not r["suggestion"]:
            r["suggestion"] = rules.suggest(r["category"], i)
        if not r["reply"]:
            r["reply"] = rules.reply(r["category"], i)

    # LLM 一条都没成功 → 明确回落为规则版，报告里如实标注引擎
    if llm_ok == 0:
        engine = "rules-keyword-v1 (LLM 调用失败回落)"
    return results, engine
