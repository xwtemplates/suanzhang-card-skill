#!/usr/bin/env python3
"""算账图卡自动体检 v0.3.0：查来源/核查日期/失效/负例/AI标识/承诺词/复算/配文。

用法：
    python3 check_card.py examples/定存利率对比.json [--png 卡.png] [--caption 配文.txt]
退出码：0=全部通过（可有警告），1=有不合格项，2=文件问题。
"""
import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_card import PROMISE_WORDS, SIZES, CardError, build_context, fill  # noqa: E402

DIRECTIVE_WORDS = ["别", "不要", "赶紧", "马上", "必买", "必存", "快抢"]
NEG_HINTS = ["0", "负", "不适用", "反而", "没有", "无"]


def check(data, png=None, caption_text=None, expect_size=None):
    errors, warnings = [], []
    ctx = {}
    try:
        ctx = build_context(data)
    except CardError as e:
        errors.append(f"复算：{e}")

    def filled(key):
        try:
            return fill(data.get(key, ""), ctx)
        except CardError as e:
            errors.append(str(e))
            return ""

    # 来源 / 核查日期 / 失效 / 负例 / AI标识：缺一不合格
    if not data.get("source"):
        errors.append("来源缺失")
    checked = data.get("checked_date", "")
    try:
        d = datetime.strptime(checked, "%Y-%m-%d").date()
        if d > date.today():
            warnings.append(f"核查日期 {checked} 在未来，请核对")
    except ValueError:
        errors.append(f"核查日期缺失或格式错（须 YYYY-MM-DD）：{checked!r}")
    expiry = filled("expiry")
    if not expiry:
        errors.append("失效时间缺失")
    elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", expiry) and \
            datetime.strptime(expiry, "%Y-%m-%d").date() < date.today():
        warnings.append(f"失效日 {expiry} 已过期")
    negative = filled("negative_example")
    if not negative:
        errors.append("负例缺失")
    elif not any(h in negative for h in NEG_HINTS):
        warnings.append("负例未见 0/负/不适用等字样，确认它真是差为0或反向情形")
    if not data.get("ai_label"):
        errors.append("AI标识缺失")
    if not data.get("formula"):
        errors.append("公式缺失")
    if data.get("example"):
        blob = json.dumps(data, ensure_ascii=False)
        if "示例" not in blob:
            errors.append("example=true 但全文无「示例」标注")

    # 标题中性 + 承诺词
    title = filled("title")
    if not title:
        errors.append("标题缺失")
    hit = [w for w in DIRECTIVE_WORDS if w in title]
    if hit:
        warnings.append(f"标题含指令式词 {hit}，建议改中性结论式")
    blob = json.dumps(data, ensure_ascii=False)
    hit = [w for w in PROMISE_WORDS if w in blob]
    if hit:
        errors.append(f"含承诺词 {hit}")

    # rows 占位符能填、数值非空
    rows = data.get("rows", [])
    if not (1 <= len(rows) <= 4):
        errors.append(f"rows 行数 {len(rows)} 不在 1–4")
    for r in rows:
        if not fill(r.get("value", ""), ctx):
            errors.append(f"行 {r.get('label')} 数值为空")

    # PNG 尺寸
    if png:
        try:
            from PIL import Image
            with Image.open(png) as im:
                if im.size not in SIZES.values():
                    errors.append(f"PNG 尺寸 {im.size}，须为 {list(SIZES.values())} 之一")
                if expect_size and im.size != SIZES[expect_size]:
                    errors.append(f"PNG 尺寸 {im.size} 与期望 {expect_size} {SIZES[expect_size]} 不符")
                extrema = im.convert("RGB").getextrema()
                if all(lo == hi for lo, hi in extrema):
                    errors.append("PNG 为纯色空白图，不是卡图")
        except Exception as e:  # noqa: BLE001
            errors.append(f"PNG 读取失败：{e}")

    # 配文须含来源/核查日期/失效/AI标识（纯文本可核查）
    if caption_text is not None:
        for name, needle in [("来源", data.get("source", "")),
                             ("核查日期", checked),
                             ("失效", expiry),
                             ("AI标识", data.get("ai_label", ""))]:
            if needle and needle not in caption_text:
                errors.append(f"配文缺{name}：{needle!r}")
    return errors, warnings


def main(argv=None):
    ap = argparse.ArgumentParser(description="算账图卡自动体检")
    ap.add_argument("data", help="JSON 数据文件路径")
    ap.add_argument("--png", help="同时检查 PNG 尺寸")
    ap.add_argument("--caption", help="同时检查配文 txt")
    ap.add_argument("--pptx", help="同时检查可编辑 PPTX（文本框非贴图）")
    ap.add_argument("--expect-size", choices=sorted(SIZES), help="PNG 期望尺寸")
    args = ap.parse_args(argv)

    data_path = Path(args.data)
    if not data_path.is_file():
        print(f"错误：数据文件不存在：{data_path}", file=sys.stderr)
        return 2
    data = json.loads(data_path.read_text(encoding="utf-8"))
    caption_text = None
    if args.caption:
        cap = Path(args.caption)
        if not cap.is_file():
            print(f"错误：配文文件不存在：{cap}", file=sys.stderr)
            return 2
        caption_text = cap.read_text(encoding="utf-8")
    errors, warnings = check(data, png=args.png, caption_text=caption_text, expect_size=args.expect_size)
    if args.pptx:
        import zipfile
        try:
            import xml.etree.ElementTree as ET
            with zipfile.ZipFile(args.pptx) as z:
                for name in z.namelist():
                    if name.endswith(".xml") or name.endswith(".rels"):
                        ET.fromstring(z.read(name))  # 任一 XML 坏即报错
                slide = z.read("ppt/slides/slide1.xml").decode("utf-8")
            if "<p:pic>" in slide: errors.append("PPTX 是贴图，不是可编辑文本")
            ctx2 = build_context(data)
            needles = [fill(data.get(k,""), ctx2) for k in
                       ("title","formula","negative_example","source","expiry","ai_label")]
            needles += [fill(r.get("value",""), ctx2) for r in data.get("rows",[])]
            for needle in needles:
                if needle and needle not in slide: errors.append(f"PPTX 缺文本：{needle!r}")
        except Exception as e: errors.append(f"PPTX 读取失败：{e}")
    for w in warnings:
        print(f"警告：{w}")
    for e in errors:
        print(f"不合格：{e}")
    if errors:
        print(f"体检结果：FAIL（{len(errors)} 项不合格，{len(warnings)} 项警告）")
        return 1
    print(f"体检结果：PASS（{len(warnings)} 项警告）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
