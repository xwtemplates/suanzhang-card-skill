# 算账图卡 Skill 样品 v0.3.0（未发布）

把补贴/个税/医保/油价/定存这类「影响钱包」的信息，做成一张能复算、能查来源、
知道失效时间的图卡（PNG（竖版/方版/横版）+ 可编辑 PPTX + 纯文本配文）。

## 为什么做这个
常见图卡模板只管好看，数字无来源、示例与真实混排、过期不标注、承诺词乱用。
本样品把来源核查、公式上卡、负例必备、失效时间、AI 标识写进流程并做成自动检查。

## 快速开始
```bash
pip install Pillow   # 唯一依赖（不联网）；另需系统装有中文字体（推荐 Noto Sans CJK）
python3 make_card.py examples/定存利率对比.json --force --pptx
# 多尺寸/风格：--size portrait|square|landscape --style dark|light|warm
python3 check_card.py examples/定存利率对比.json \
    --png examples/定存利率对比.png --caption examples/定存利率对比.caption.txt
```
换题材不用改代码：复制 `examples/` 下任一 JSON，改标题/数字/公式/来源/核查日期/
失效/负例即可，卡面数字由变量计算生成。参数表见 `SKILL.md`。

## 内容
- `SKILL.md`：skill 本体（铁律+参数表+可执行步骤+验收清单）
- `make_card.py`：参数化图卡生成器（变量驱动、3尺寸×3风格、溢出检查、字体缺失报错）
- `make_pptx.py`：可编辑 PPTX（`--pptx`，文本框/形状可改，非贴图，标准库实现，经 make_card 仍需 Pillow）
- `check_card.py`：自动体检（来源/日期/失效/负例/AI标识/承诺词/复算）
- `examples/`：定存/油价/个税 3 个题材示例（JSON+PNG+配文，数字均为示例）
- `requirements.txt`：Pillow

## 状态（诚实标注）
样品阶段，零花费、**未发布**。已支持 3 尺寸 × 3 风格 + 可编辑 PPTX；手机一键未交付，不作宣称。
**无 LICENSE 文件**：许可证待作者拍板，在此之前默认保留所有权利，
不暗示可自由使用或商用。发布前还需：脱敏检查、附第三方许可声明
（Pillow HPND / Noto Sans CJK OFL，链接见 SKILL.md）。

注：PPTX 恒为 16:9 横版一页，`--size` 只影响 PNG；rows 满配 4 行时文案须精简，否则溢出报错不出图（宁可不出，不出坏图）。
