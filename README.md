# 算账图卡 Skill v0.3.0

把补贴/个税/医保/油价/定存这类「影响钱包」的信息，做成一张能复算、能查来源、知道失效时间的图卡（PNG+可编辑PPTX+纯文本配文）。

## 为什么做这个
常见图卡模板只管好看，数字无来源、示例与真实混排、过期不标注。本skill把来源核查、公式上卡、负例必备、失效时间、AI标识写进流程并自动检查。

## 快速开始
pip install Pillow
python3 make_card.py examples/定存利率对比.json --force --pptx

## 内容
SKILL.md / make_card.py / make_pptx.py / check_card.py

## 状态
已发布：https://github.com/xwtemplates/suanzhang-card-skill （MIT许可证，见LICENSE）。已支持3尺寸×3风格+可编辑PPTX。
