# 排障

## 快速开始报错找不到 examples 文件
确认在仓库根目录运行，且已拉取最新 main：
`python3 make_card.py examples/定存利率对比.json --force --pptx`

## 缺 Pillow
`pip install Pillow`（或 `pip install -r requirements.txt`）。除 Pillow 外无第三方依赖，不联网。

## 中文变方框 / 字体缺失报错
需系统装有中文字体（推荐 Noto Sans CJK）。脚本字体缺失时报错退出，不会静默出坏图；装好字体后重跑。

## 溢出报错不出图
标题/行文案太长。rows 满配 4 行时文案须精简；这是宁可不出、不出坏图的设计。

## 输出文件已存在
加 `--force` 覆盖；不加则报错且不写半成品。

## PPTX 说明
PPTX 恒为 16:9 横版一页，文本框/形状可编辑（非贴图）；`--size` 只影响 PNG。
PowerPoint/WPS 未实测，LibreOffice 已实测可打开渲染。

## 数字不对
卡面数字由 JSON 的 vars/calc 计算生成，改变量自动重算；verify 与复算不一致会被 check_card.py 拦截。
示例数字非真实价格/利率，真实使用须填官方/合同来源、核查日期与失效时间。
