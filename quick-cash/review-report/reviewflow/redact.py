#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""隐私脱敏（PII redaction）。

对应 QUALITY_RUBRIC.md 第 2 项「脱敏完整性」：手机号/邮箱/长编号 100% 脱敏，
漏一项即整份报告不合格。因此本模块采取「宁多勿漏」策略：
只要命中可疑模式就替换为占位符，并统计替换次数，供报告与自检使用。

只依赖标准库；不做任何网络请求。
"""
import re

# 占位符统一格式：【类型】，便于商家一眼看出哪里被脱敏
TOKEN = {
    "手机号": "【手机号】",
    "邮箱": "【邮箱】",
    "证件号": "【证件号】",
    "电话": "【电话】",
    "单号": "【单号】",
    "姓名": "【姓名】",
    "地址": "【地址】",
    "账号": "【账号】",
}

# 命中顺序有讲究：先长后短、先强特征后弱特征，避免号码被截断成两段
PATTERNS = [
    ("邮箱", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    ("证件号", re.compile(r"(?:身份证|证件号|身份号)[号码：:\s]{0,3}\d{15,18}[\dXx]?")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d[\*xX]{2,6}\d{4}(?!\d)")),  # 138****1234
    ("电话", re.compile(r"(?<!\d)0\d{2,3}[\-— ]?\d{7,8}(?!\d)")),
    ("账号", re.compile(r"(?:微信|weixin|QQ|qq|VX|vx|V信)[号：:\s]{0,3}[A-Za-z][A-Za-z0-9_\-]{4,19}")),
    # 12 位以上纯数字：订单号 / 快递单号 / 流水号（评价场景里最常见的长编号）
    ("单号", re.compile(r"(?<!\d)\d{12,}(?!\d)")),
]

# 带标签的姓名：收货人：张三 / 联系人 李四
NAME_LABELED = re.compile(
    r"((?:收货人|收件人|联系人|姓名|买家|客户|我是)[：:\s]{0,2})"
    r"([\u4e00-\u9fa5]{2,4})"
)
# 姓氏 + 称谓：张先生 / 王女士 / 李同学
NAME_TITLED = re.compile(r"([\u4e00-\u9fa5]{1,2})(先生|女士|小姐|同学)")

# 地址：带标签的直接整段抹掉
ADDRESS_LABELED = re.compile(
    r"((?:收货地址|地址|住址|寄到|送到)[：:\s]{0,2})([^\n，。；;！!？?]{4,60})"
)
ADDR_MARKERS = ("省", "市", "区", "县", "镇", "乡", "街道", "路", "街", "巷",
                "村", "小区", "号", "栋", "幢", "单元", "室", "楼", "层", "大厦", "广场")
# 拆分文本用的分隔符（地址一般成块出现）
SPLIT_RE = re.compile(r"([\s，。；;！!？?、,]+)")


def _redact_address_block(text, hits):
    """按「词块」判断地址：块内命中 >=2 个地址标记，或 1 个标记 + 数字。"""
    parts = SPLIT_RE.split(text)
    out = []
    for part in parts:
        if not part or SPLIT_RE.fullmatch(part):
            out.append(part)
            continue
        markers = sum(1 for m in ADDR_MARKERS if m in part)
        has_digit = bool(re.search(r"\d", part))
        if len(part) >= 4 and (markers >= 2 or (markers >= 1 and has_digit)):
            out.append(TOKEN["地址"])
            hits["地址"] = hits.get("地址", 0) + 1
        else:
            out.append(part)
    return "".join(out)


def redact(text):
    """返回 (脱敏后文本, 命中统计 dict)。输入为空时原样返回。"""
    if not text:
        return "", {}
    hits = {}
    s = text

    for label, pat in PATTERNS:
        def _sub(m, label=label):
            hits[label] = hits.get(label, 0) + 1
            return TOKEN[label]
        s = pat.sub(_sub, s)

    def _sub_name_labeled(m):
        hits["姓名"] = hits.get("姓名", 0) + 1
        return m.group(1) + TOKEN["姓名"]

    s = NAME_LABELED.sub(_sub_name_labeled, s)

    def _sub_name_titled(m):
        hits["姓名"] = hits.get("姓名", 0) + 1
        return TOKEN["姓名"] + m.group(2)

    s = NAME_TITLED.sub(_sub_name_titled, s)

    def _sub_addr_labeled(m):
        hits["地址"] = hits.get("地址", 0) + 1
        return m.group(1) + TOKEN["地址"]

    s = ADDRESS_LABELED.sub(_sub_addr_labeled, s)
    s = _redact_address_block(s, hits)

    # 脱敏后可能拼出新的连续数字（如【手机号】【单号】相邻），再扫一遍强特征
    for label, pat in PATTERNS[:1]:
        s = pat.sub(lambda m: TOKEN[label], s)
    return s, hits


RESIDUAL_PATTERNS = [
    ("邮箱", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
    ("证件号", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("长编号", re.compile(r"(?<!\d)\d{12,}(?!\d)")),
]


def residual_pii(text):
    """扫描脱敏后的文本，返回仍可能残留的隐私类型列表（应为空）。"""
    found = []
    for label, pat in RESIDUAL_PATTERNS:
        if pat.search(text or ""):
            found.append(label)
    return found
