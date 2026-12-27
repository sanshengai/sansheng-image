# 小红书教育图卡

已有 sansheng-write 笔记计划可直接复用，或独立写一份 UTF-8 JSON。使用原有 Pillow 环境和中文字体，显式运行 `python3 scripts/sb.py xhs-cards plan.json --note 1 -o media`。只在本地排字，无需服务或账号，不修改原图。普通插画仍可走 [xhs](scenes/xhs.md) 的 xhs-cover 和 xhs-carousel。

```json
{"notes":[{"number":1,"cover":"从哪里看起",
"sources":{"a":{"type":"original","ref":"自拟观察活动","fact":"两次观察使用同一位置"}},
"pages":[{"purpose":"说明顺序","heading":"从哪里看起","source":"a","layout":"diagram",
"items":["固定位置","做第一次记录","再观察一次"],"copy":"对照两次记录，哪一处变了？"}]}]}
```

按素材选页面，第一张 heading 与 cover 一致，purpose 只用于审稿。每页写文案 copy，选择对应的 source。可混用以下版式或用 plain 写一页短文，页数按需要增减。

| layout | 需要准备的字段和核对点 |
|---|---|
| exam 真题资料 | 来源 type 为 exam，region、year（四位字符串）、name 均须在 fact 中。每题单独标清，目录、预测与自拟练习另页说明。 |
| screen 真屏操作 | 来源 type 为 screen，file 是计划所在目录内的截图，size 为原始宽高数组，caption 用于图下注明端和版本，另留 device、date、version 便于追溯。一页只贴一张，页面可设 crop，必须写 focus 标出一步。两者都是左、上、右、下的整数像素数组，crop 相对原图，focus 相对裁后区域。裁切会标明局部。 |
| before_after 改前改后 | 写 before、after、after_label。原文保存在 fact。补写标明作者身份，绝不画进原界面。 |
| diagram 知识图解 | items 是按因果、顺序或计算步骤排列的文字数组。把条件放在图里，公式照录，核对单位。 |
| review 收藏复习 | items 列出可勾选动作，copy 可放迁移问题或自查方法。 |

输出按顺序为 01.png 等 1080×1440 图，preview 中逐张看 360×480，review.json 留存稿件、摘要和截图显示尺寸。只交编号图，保留其余文件核对。逐字对照题名、公式、操作和引文，查看小屏是否拥挤。截图尺寸校验依赖真实采集记录，不能证明来源真伪。另发微博时复核方裁和位置，别把竖图预览当成微博验收。
