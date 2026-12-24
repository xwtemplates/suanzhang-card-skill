# 算账图卡 Skill v0.3.0

把补贴/个税/医保/油价/定存这类「影响钱包」的信息，做成一张能复算、能查来源、知道失效时间的图卡（PNG 竖版/方版/横版 + 可编辑 PPTX + 纯文本配文）。

## 为什么做这个
常见图卡模板只管好看，数字无来源、示例与真实混排、过期不标注。本 skill 把来源核查、公式上卡、负例必备、失效时间、AI 标识写进流程并自动检查。缺来源/日期/失效时拒绝出图。

## 快速开始
```bash
pip install Pillow   # 唯一依赖（不联网）；另需系统装有中文字体（推荐 Noto Sans CJK）
python3 make_card.py examples/定存利率对比.json --force --pptx
# 多尺寸/风格：--size portrait|square|landscape --style dark|light|warm
python3 check_card.py examples/定存利率对比.json \
    --png examples/定存利率对比.png --caption examples/定存利率对比.caption.txt
```
换题材不用改代码：复制 `examples/` 下 JSON，改标题/数字/公式/来源/核查日期/失效/负例即可，卡面数字由变量计算生成。参数表见 `SKILL.md`，排障见 `TROUBLESHOOTING.md`。

## 内容
- `SKILL.md`：skill 本体（铁律+参数表+可执行步骤+验收清单）
- `make_card.py`：参数化图卡生成器（变量驱动、3 尺寸×3 风格、溢出检查、字体缺失报错）
- `make_pptx.py`：可编辑 PPTX（文本框/形状可改，非贴图）
- `check_card.py`：自动体检（来源/日期/失效/负例/AI 标识/承诺词/复算）
- `examples/`：定存利率对比示例 JSON（数字均为示例）
- `requirements.txt`：Pillow
- `TROUBLESHOOTING.md`：常见报错处理

## 状态（诚实标注）
已发布：https://github.com/xwtemplates/suanzhang-card-skill （MIT 许可证，见 LICENSE）。
已支持 3 尺寸 × 3 风格 + 可编辑 PPTX；需电脑+Python，手机一键未交付，不作宣称。
PPTX 恒为 16:9 横版一页，`--size` 只影响 PNG。
