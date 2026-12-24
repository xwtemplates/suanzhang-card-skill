#!/usr/bin/env python3
"""算账图卡生成器 v0.3.0（样品，未发布）。

参数化：所有卡面文字来自 JSON 数据文件；数字由 vars + calc 计算后
通过 {占位符} 真驱动卡面，改变量卡面数字跟着变。
用法：
    python3 make_card.py examples/定存利率对比.json [-o 输出.png] [--force]
依赖：Pillow（pip install Pillow）。不联网。
字体：找不到中文字体直接报错退出，禁止静默降级为默认小字体。
"""
import argparse
import ast
import json
import math
import os
import sys
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

VERSION = "0.3.0"
SIZES = {"portrait": (1080, 1350), "square": (1080, 1080), "landscape": (1920, 1080)}
STYLES = {
 "dark": dict(bg=(18,24,38),card=(30,42,66),accent=(140,180,255),title=(255,255,255),body=(220,228,240),label=(170,195,230),value=(255,209,102),foot=(150,165,190),neg_bg=(52,40,30),neg=(240,214,180)),
 "light": dict(bg=(247,248,250),card=(255,255,255),accent=(37,99,235),title=(17,24,39),body=(55,65,81),label=(75,85,99),value=(180,83,9),foot=(107,114,128),neg_bg=(254,243,199),neg=(146,64,14)),
 "warm": dict(bg=(43,32,24),card=(62,46,32),accent=(251,191,36),title=(255,251,235),body=(254,243,199),label=(253,224,171),value=(252,211,77),foot=(214,188,150),neg_bg=(69,26,3),neg=(254,215,170)),
}


REQUIRED = ["title", "rows", "formula", "negative_example",
            "source", "checked_date", "expiry", "ai_label"]
PROMISE_WORDS = ["保证", "必赚", "稳赚", "最低价", "全网最低", "清零", "包过", "零风险"]
# ai_label 写成这些等于没标识（字符串 "false" 是真值，曾误判 PASS）
FALSE_LABELS = {"false", "true", "0", "none", "null", "无", "没有", "否", "n/a", "na"}


def is_text(v):
    return isinstance(v, str) and bool(v.strip())


def is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def promise_hits(text):
    """承诺词命中；紧跟否定（不保证/无保证/没有保证）是免责不算，
    但「不得不保证」是肯定语气，仍算命中。"""
    hits = []
    for w in PROMISE_WORDS:
        i = text.find(w)
        while i != -1:
            before = text[:i]
            negated = before.endswith(("不", "无", "未", "没有", "并非")) and \
                not before.endswith(("不得不", "无不", "非不"))
            if not negated:
                hits.append(w)
                break
            i = text.find(w, i + len(w))
    return hits


def load_data(path):
    """读 JSON 数据文件：容忍 BOM，非 UTF-8/坏 JSON/非对象给中文错误不抛堆栈。"""
    try:
        raw = Path(path).read_bytes()
    except OSError as e:
        raise CardError(f"数据文件读取失败：{e}")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except UnicodeDecodeError:
        raise CardError("数据文件不是 UTF-8 编码，请另存为 UTF-8 后重试")
    except json.JSONDecodeError as e:
        raise CardError(f"数据文件不是合法 JSON：{e}")
    if not isinstance(data, dict):
        raise CardError(f"数据须为 JSON 对象（{{...}}），收到：{type(data).__name__}")
    return data


class CardError(Exception):
    pass


# ---------- 字体：明确 Regular/Bold 两档，找不到报错 ----------
_FONT_CANDIDATES = {
    "regular": [
        os.environ.get("CARD_FONT_REGULAR", ""),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ],
    "bold": [
        os.environ.get("CARD_FONT_BOLD", ""),
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
        "/System/Library/Fonts/PingFang.ttc",
        "C:/Windows/Fonts/msyhbd.ttc",
        "C:/Windows/Fonts/simhei.ttf",
    ],
}
_font_paths = {}
_font_cache = {}


def font_path(weight):
    if weight not in _font_paths:
        searched = [p for p in _FONT_CANDIDATES[weight] if p]
        for p in searched:
            if Path(p).is_file():
                _font_paths[weight] = p
                break
        else:
            raise CardError(
                f"找不到中文字体（{weight}），已查：{searched}。"
                "请安装 Noto Sans CJK，或用环境变量 CARD_FONT_REGULAR / "
                "CARD_FONT_BOLD 指定字体文件路径。拒绝静默降级出豆腐块图。")
    return _font_paths[weight]


def font(weight, size):
    key = (weight, size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(font_path(weight), size)
    return _font_cache[key]


# ---------- 安全计算：calc 表达式只许四则运算与 vars 变量 ----------
def safe_eval(expr, variables):
    if not is_text(expr):
        raise CardError(f"calc 表达式须是非空文本，收到：{expr!r}")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as e:
        raise CardError(f"calc 表达式语法错：{expr!r}（{e.msg}）")

    def ev(node):
        if isinstance(node, ast.Expression):
            return ev(node.body)
        if isinstance(node, ast.Constant) and is_number(node.value):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in variables:
                return variables[node.id]
            raise CardError(f"calc 表达式用了未定义变量：{node.id}")
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            v = ev(node.operand)
            return v if isinstance(node.op, ast.UAdd) else -v
        if isinstance(node, ast.BinOp) and isinstance(
                node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Div) and b == 0:
                raise CardError(f"calc 表达式除数为 0：{expr!r}")
            return {ast.Add: a + b, ast.Sub: a - b,
                    ast.Mult: a * b, ast.Div: a / b}[type(node.op)]
        raise CardError(f"calc 表达式不允许的语法：{ast.dump(node)}")

    return ev(tree)


def build_context(data):
    """vars + calc 计算结果 = 占位符上下文；verify 与计算值比对（容差0.01）。"""
    for key in ("vars", "calc", "verify"):
        if key in data and not isinstance(data[key], dict):
            raise CardError(f"{key} 须为 JSON 对象，收到：{data[key]!r}")
    ctx = {}
    for name, v in data.get("vars", {}).items():
        if not is_number(v):
            raise CardError(f"vars.{name} 须为有限数字，收到：{v!r}")
        ctx[name] = v
    for name, expr in data.get("calc", {}).items():
        ctx[name] = safe_eval(expr, ctx)
        if not is_number(ctx[name]):
            raise CardError(f"calc.{name} 计算结果不是有限数字：{ctx[name]!r}")
    for name, expected in data.get("verify", {}).items():
        if not is_number(expected):
            raise CardError(f"verify.{name} 须为有限数字，收到：{expected!r}")
        if name not in ctx:
            raise CardError(f"verify 里的 {name} 没有对应的 vars/calc 值")
        if abs(ctx[name] - expected) > 0.01:
            raise CardError(
                f"复算不一致：{name} 计算得 {ctx[name]}，verify 期望 {expected}。"
                "改了变量请同步核对期望值，拒绝出对不上账的图。")
    return ctx


def fill(text, ctx):
    if not isinstance(text, str):
        raise CardError(f"卡面文字须为文本，收到：{text!r}")
    if "{" not in text:
        return text
    try:
        return text.format(**ctx)
    except (KeyError, IndexError, ValueError) as e:
        raise CardError(f"占位符填充失败：{text!r}（{e}）；可用变量：{sorted(ctx)}")


# ---------- 数据校验 ----------
def validate(data):
    if not isinstance(data, dict):
        raise CardError(f"数据须为 JSON 对象，收到：{type(data).__name__}")
    text_required = ["title", "formula", "negative_example",
                     "source", "checked_date", "expiry", "ai_label"]
    bad = [k for k in text_required if not is_text(data.get(k))]
    if bad:
        raise CardError(f"必填文本字段缺失或不是非空文本：{bad}"
                        "（来源/核查日期/失效/负例/AI标识缺一不可，数字/true/空格不算）")
    if data["ai_label"].strip().lower() in FALSE_LABELS:
        raise CardError(f"ai_label={data['ai_label']!r} 等于没有 AI 标识，请写明如「AI辅助生成」")
    for k in ("subtitle", "kicker", "formula_subst"):
        if k in data and data[k] is not None and not isinstance(data[k], str):
            raise CardError(f"{k} 须为文本，收到：{data[k]!r}")
    if "example" in data and not isinstance(data["example"], bool):
        raise CardError(f"example 须为 true/false，收到：{data['example']!r}")
    try:
        datetime.strptime(data["checked_date"].strip(), "%Y-%m-%d")
    except ValueError:
        raise CardError(f"checked_date 格式须为 YYYY-MM-DD，收到：{data['checked_date']!r}")
    rows = data.get("rows")
    if not isinstance(rows, list) or not (1 <= len(rows) <= 4) or any(
            not isinstance(r, dict) or not is_text(r.get("label"))
            or not is_text(r.get("value")) for r in rows):
        raise CardError("rows 须为 1–4 行列表，每行含非空文本 label 与 value")
    all_text = json.dumps(data, ensure_ascii=False)
    hit = promise_hits(all_text)
    if hit:
        raise CardError(f"含承诺词 {hit}，违反合规红线，拒绝出图")


# ---------- 文本测量：溢出检查 / 自动缩字号 / 换行 ----------
def text_w(draw, text, fnt):
    box = draw.textbbox((0, 0), text, font=fnt)
    return box[2] - box[0]


def fit_font(draw, text, weight, size, max_w, min_size):
    """超宽自动缩字号；缩到下限仍超宽则报错，不许溢出画布。"""
    while size > min_size and text_w(draw, text, font(weight, size)) > max_w:
        size -= 2
    if text_w(draw, text, font(weight, size)) > max_w:
        raise CardError(f"文本溢出：{text!r} 在最小字号 {min_size} 下仍超过 {max_w}px，请缩短文案")
    return font(weight, size), size


def wrap(draw, text, fnt, max_w, max_lines, what):
    lines, cur = [], ""
    for ch in text:
        if text_w(draw, cur + ch, fnt) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        raise CardError(f"{what} 换行后 {len(lines)} 行超过上限 {max_lines} 行：{text!r}，请缩短")
    return lines


# ---------- 出图 ----------
def make_card(data, out_path, size="portrait", style="dark"):
    if size not in SIZES: raise CardError(f"未知尺寸 {size}，可选 {sorted(SIZES)}")
    if style not in STYLES: raise CardError(f"未知风格 {style}，可选 {sorted(STYLES)}")
    W,H=SIZES[size]; C=STYLES[style]; sc=min(W/1080,H/1350); MARGIN=int(60*sc) if size!="landscape" else 90; INNER_W=W-2*MARGIN
    F=lambda w,sz: font(w,max(18,int(sz*sc)))  # noqa
    validate(data)
    ctx = build_context(data)
    g = lambda key, default="": fill(data.get(key, default), ctx)  # noqa: E731
    title, subtitle = g("title"), g("subtitle")
    kicker = g("kicker", "算账示例")
    if data.get("example") and "示例" not in kicker:
        kicker += " · 示例"
    rows = [(fill(r["label"], ctx), fill(r["value"], ctx)) for r in data["rows"]]
    formula, subst = g("formula"), g("formula_subst")
    negative = g("negative_example")
    foot_lines = [
        f"来源：{g('source')} · 核查：{data['checked_date']}",
        f"失效：{g('expiry')}",
        g("ai_label") + (" · 示例数字，非真实价格/利率" if data.get("example") else ""),
    ]

    img = Image.new("RGB", (W, H), C["bg"])
    d = ImageDraw.Draw(img)
    y = int(56*sc)
    d.text((MARGIN, y), kicker, font=F("bold",34), fill=C["accent"])
    y += int(64*sc)
    # 标题：先缩字号，仍超宽则换行（最多2行）
    if text_w(d, title, F("bold",68)) <= INNER_W:
        d.text((MARGIN, y), title, font=F("bold",68), fill=C["title"])
        y += int(96*sc)
    else:
        lines = wrap(d, title, F("bold",60), INNER_W, 2, "标题")
        for line in lines:
            d.text((MARGIN, y), line, font=F("bold",60), fill=C["title"])
            y += int(84*sc)
        y += int(12*sc)
    if subtitle:
        fnt, _ = fit_font(d, subtitle, "regular", int(40*sc), INNER_W, int(30*sc))
        d.text((MARGIN, y), subtitle, font=fnt, fill=C["body"])
        y += int(76*sc)
    y += int(8*sc)
    # 主数行：标签左对齐、数值右对齐，宽度互斥检查
    for label, value in rows:
        d.rounded_rectangle([MARGIN, y, W - MARGIN, y + int(124*sc)], 24, fill=C["card"])
        lf, _ = fit_font(d, label, "regular", int(42*sc), INNER_W - 80, int(28*sc))
        vf, _ = fit_font(d, value, "bold", int(52*sc), INNER_W - 80, int(30*sc))
        if text_w(d, label, lf) + 40 + text_w(d, value, vf) > INNER_W - 80:
            raise CardError(f"行内溢出：标签 {label!r} 与数值 {value!r} 同行放不下，请缩短")
        d.text((MARGIN + 40, y + int(40*sc)), label, font=lf, fill=C["label"])
        d.text((W - MARGIN - 40 - text_w(d, value, vf), y + int(34*sc)), value, font=vf, fill=C["value"])
        y += int(124*sc) + 22
    y += int(14*sc)
    # 公式区
    ff, _ = fit_font(d, "公式：" + formula, "regular", int(40*sc), INNER_W, int(28*sc))
    d.text((MARGIN, y), "公式：" + formula, font=ff, fill=C["body"])
    y += int(56*sc)
    if subst:
        sf, _ = fit_font(d, subst, "regular", int(40*sc), INNER_W, int(28*sc))
        d.text((MARGIN, y), subst, font=sf, fill=C["body"])
        y += int(56*sc)
    # 自行代入提示（互动行）
    d.text((MARGIN, y), "把你的数字代入公式，自己算一遍", font=F("regular",34), fill=C["accent"])
    y += int(64*sc)
    # 负例区
    neg_lines = wrap(d, "负例：" + negative, F("regular",36), INNER_W - 64, 2, "负例")
    box_h = int((36 + 52 * len(neg_lines))*sc)
    d.rounded_rectangle([MARGIN, y, W - MARGIN, y + box_h], 20, fill=C["neg_bg"])
    for i, line in enumerate(neg_lines):
        d.text((MARGIN + 32, y + int((22 + i * 52)*sc)), line, font=F("regular",36), fill=C["neg"])
    y += box_h
    # 脚注：来源+核查日期+失效+AI标识，逐行测量换行
    foot_rendered = []
    for line in foot_lines:
        foot_rendered += wrap(d, line, F("regular",32), INNER_W, 2, "脚注")
    foot_h = int(46 * len(foot_rendered)*sc)
    foot_top = H - int(48*sc) - foot_h
    if y + 24 > foot_top:
        raise CardError(f"版面溢出：正文底边 {y}px 压到脚注区 {foot_top}px，请减少行数或缩短文案")
    for i, line in enumerate(foot_rendered):
        d.text((MARGIN, foot_top + int(i * 46*sc)), line, font=F("regular",32), fill=C["foot"])

    img.save(out_path)
    caption = "\n".join([
        title, subtitle,
        *[f"{k}：{v}" for k, v in rows],
        f"公式：{formula}", subst, f"负例：{negative}",
        *foot_lines,
    ])
    return caption


def main(argv=None):
    ap = argparse.ArgumentParser(description=f"算账图卡生成器 v{VERSION}")
    ap.add_argument("data", help="JSON 数据文件路径")
    ap.add_argument("-o", "--out", help="输出 PNG 路径（默认：与 JSON 同目录同名 .png）")
    ap.add_argument("--force", action="store_true", help="允许覆盖已存在的输出文件")
    ap.add_argument("--size", choices=sorted(SIZES), default="portrait")
    ap.add_argument("--style", choices=sorted(STYLES), default="dark")
    ap.add_argument("--pptx", action="store_true", help="同时输出同名可编辑 PPTX")
    ap.add_argument("--no-caption", action="store_true", help="不写同名 .caption.txt 配文")
    args = ap.parse_args(argv)

    data_path = Path(args.data)
    if not data_path.is_file():
        print(f"错误：数据文件不存在：{data_path}", file=sys.stderr)
        return 2
    try:
        data = load_data(data_path)
    except CardError as e:
        print(f"错误：{e}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else data_path.with_suffix(".png")
    planned = [out]
    if args.pptx: planned.append(out.with_suffix(".pptx"))
    if not args.no_caption: planned.append(out.with_suffix(".caption.txt"))
    existing = [str(x) for x in planned if x.exists()]
    if existing and not args.force:
        print(f"错误：输出已存在：{existing}（确认覆盖请加 --force，未写任何文件）", file=sys.stderr)
        return 2
    try:
        caption = make_card(data, out, size=args.size, style=args.style)
        print(f"ok {out} {SIZES[args.size][0]}x{SIZES[args.size][1]} style={args.style}")
        if args.pptx:
            from make_pptx import make_pptx
            pptx_out = out.with_suffix(".pptx")
            make_pptx(data, pptx_out, style=args.style); print(f"ok {pptx_out} editable-pptx")
        if not args.no_caption:
            cap = out.with_suffix(".caption.txt")
            cap.write_text(caption + "\n", encoding="utf-8")
            print(f"ok {cap}")
    except (CardError, OSError, ValueError) as e:
        print(f"错误：{e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
