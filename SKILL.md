---
name: sansheng-image
description: 配图、封面、知识卡、信息图、教材插图、漫画绘本、整页 PPT、视频分镜关键帧、角色三视图，或活动、产品/App 宣传、营销与城市海报，或给出画风码（sb2/C31 等）及配置生图时使用。处理单图、系列图与单幅局部动效。多镜叙事由视频流程统筹。
metadata:
  version: "2.15.0"
---

# 叁笙生图

先理解图片要帮读者看懂什么，再选画风。主体场景、流程、分类、对比可以在同一画风中共存；内容结构不能被审美偏好替代。支持 86 种公开画风合同（每种标注原作灵感来源，选了用途只列出适合的画风），正式准入与某次成图通过分别记账，范围见 [README](README.md#能力边界)。

用户可从[色系馆](README.md#看实际效果)选七组 32 套配色。未选时沿用原色。仅对允许换色的画风应用命名色系或品牌 HEX，保留自然肤色、发色和食物色。看板厚涂卡只供人看，编译时自动附加无字比例色带。选择码和限制见[选色说明](references/selection.md)。

维护或评估历史发布候选时，读 [本轮收口记录](references/release-readiness.md)，区分已验证的入口与尚未通过的整组、分镜光线及动态能力；日常单图无需加载这份维护记录。

## 先路由，再按场景读

已有风格就沿用，局改保护未指定区域。方案数、色彩与构图由本次用途决定，单次选择只对当前项目生效。局部动效读[单图动态](references/motion-wake.md)，多镜片段仅交接关键帧和时间要求给视频主时间线。生成能力与费用权限由宿主提供。

先读 [route.md](references/route.md)：判断场景（封面、文章插图、小红书、PPT、信息图、漫画、视频分镜首帧 `board`），只读该场景手册和它点名的库，不一次读完所有参考文件。日常单图、教材、音乐封面等读 [quick.md](references/quick.md)；各类图的页序速查在 [recipes.md](references/recipes.md)。给视频模型出首帧或关键帧时，必须走 `board`（`storyboard-frame`）场景与 4 决定摄影编译（[scenes/storyboard.md](references/scenes/storyboard.md)），不绕过编译层直接裸调底层生图接口。

小红书教育图卡可按[本地排字手册](references/education-cards.md)运行 `sb.py xhs-cards`。只做精确排字和等比贴图时跳过生图服务。

先按 [内容取舍与评审](references/editorial-review.md) 明确读者、展示环境和沟通目标；场景默认画风只是候选。

可编辑演示文稿按 [插画与组装](references/scenes/ppt.md) 留白、写入中文与表格。做局部字面质感、标题要求字形准确或指定字体时，在写简报前先安排[无字底图和本地叠字](references/text.md)。

1. 完整读内容，挑真正值得画的观点与关系，再写 `brief.json`：整组用途、画风、色彩、选择理由；每张仅位置、读者应明白的一句话、画面、图上的字。有原文时保留实际源文件和准确位置引用。图上的数字、引号里的话、英文专名必须在原文里找得到；自己算出来的数字在该条文字上写 `derived` 说明算法，否则 `make`、`batch` 直接报错。已有视觉足够时可以不新增图。
2. **按授权推进。** 方向清楚、已授权时可直接制作，写 `"confirmed": "skipped"`。用户要求先看方案、关键取舍不明或费用超出授权时，汇总需决定的事项再询问。实际确认计划后才记 `"confirmed": "user"`。两种情况均保留 `plan-card.md`。沿用本次选择和已确认的偏好，未指定的配色、画风与构图可按用途探索。
3. 执行 `make` 前核对生成的执行卡：原题、准确文字、参考职责及保留项是否与修改目标冲突。当前 Agent 查看总览和需要放大的原图，一次核对文字、主体关系、裁切及整组画法。确认缺陷、待确认疑点、优化建议分开；第一次未通过先诊断审核、输入、生成或装配哪一环出错，再选择补证据、修配置、局部编辑或重画，见 [qa.md 的返修](references/qa.md#返修)。失败证据保留，不直接按 partial 重生。

所有命令从 Skill 根目录运行：

```sh
python3 scripts/sb.py make brief.json -o 新目录
```

当前会话具备内置生图工具时，默认优先用 `make … --prepare` 编译并走本端内置生图，再用 `--import-results` 导回，见 [quick.md](references/quick.md)。无内置生图、续跑既有系列需锁定模型族画风，或需高密中文、特殊比例、透明底、无损精确尺寸与批量任务时，按 [后端能力](references/backends.md) 选择已授权的 `make`、`batch` 或 `raw-batch`。触发额度上限或月度消费硬封顶时自动写入跨会话冷却账本（`sb.py cooldown status|mark|clear`），避免重复盲撞。首次配置读 [setup.md](references/setup.md)。禁止自动切换到按量付费服务。`pending_host` 表示仍待生成。

## 发布档与专项

动态作品需要进一步剪辑、字幕、配音或配乐时，交接给已安装的视频制作 Skill；使用 `sansheng-video` 时，开工先运行它的 `python3 scripts/svideo.py capabilities`（或 `python3 setup.py --capabilities --json`）获取实时本机能力快照，涉及本地素材库再按需读 `media_library.usage`。图像与动态生成仍沿用本 Skill 的已选方法和已有工程；按原动态手册交付的静音作品不强加声音，也不为补音更换渲染器。

- 用户要求严格验收、写作 Skill 正式发布调用：增加原文覆盖、数字条件与编造自检；教程、数据或条件判断文章再做独立计划复核。带字的成品及封面做独立看图，核对事实、逐字和缩略图吸引力。图上超过一个标题时用留白底图加精确排字。
- 发布档尚未整合成 make 的一键步骤。现阶段按 [planning.md](references/planning.md)、[text.md](references/text.md)、[qa.md](references/qa.md) 的实际命令保留证据；不能只凭轻量总览宣布正式发布验收完成。
- 海报（含文旅、家乡、城市海报）：读 [scenes/poster.md](references/scenes/poster.md)；按地名做文旅海报再读 [scenes/place-poster.md](references/scenes/place-poster.md)，先出带来源的地域资料卡，与计划卡一起确认一次。尺寸、版式、信息量档位都在海报手册里；印刷尺寸只导出屏幕预览并说明需放大。
- 固定人物或连续故事：读 [consistency.md](references/consistency.md)，复用已确认身份参考；服装和姿势来自本张剧情。
- 换色、修改构图、选择码与画风数据维护：读 [selection.md](references/selection.md)，改本次选择和内容；结构与事实仍来自原文。
- 用户要求“以后都这样”、查看或忘记偏好：读 [preferences.md](references/preferences.md)。一次性改选不自动变成长期设置。成长飞轮由脚本自动记录，连续 3 个任务同向才问一次、确认才改默认，见 [flywheel.md](references/flywheel.md)；用户采用某组图后执行 `sb.py accept`。
- 明确要求单图动态版才读 [原图到动态](references/motion-wake.md)，使用 `sb.py animate wake`。已有工程沿用 [HyperFrames](references/motion-scenes.md) 或 [旧局部动效](references/motion.md)。
- 维护合同、准入、矩阵或画廊才读 [matrix.md](references/matrix.md)。平台尺寸读 [formats.md](references/formats.md)；面向网页/App 交付瘦身（母版 PNG → 预算内 WebP 与上线自检）读 [web-delivery.md](references/web-delivery.md)。PPT 静态图可以生成；整套 PPT 文件另走现有组装工具及其运行环境验收。
- 为视频等下游找已有作品或导出素材目录时，读 [素材目录](references/sample-catalog.md)，运行可选 `sb.py catalog`；复用登记、实际文件和动态来源，不把未知用途、授权或作品关系补成事实。

## 五条硬规则

1. **用完整编译结果。** 画风、颜色、参考职责和文字留白由合同及清单共同生成，宿主不再改写锁定提示词，否则无法复核实际输入。生图前核对实际 `prompt` 中的原题、布局和准确文字，不以清单字段存在代替已编译；字段类型与未消费字段见 [编译说明](references/compile.md#生图前核对实际编译结果)。
2. **一组保持用户选定画风。** 构图按逐段内容变化；锁色合同不能换色，码中用途、修订冲突须先纠正，不能暗中换默认。
3. **事实与文字有来源。** 不补编数字、条件、结论；单词和精确标签可用程序排字，留白冲突必须修底图或布局，不能压住主体。
4. **保留输入和原图。** 参考图、原文、提示词或合同变化后旧验收失效；不覆盖失败候选，未知模型和费用保持未知，密钥不入文档或日志。
5. **看图结论按范围说。** 像素预检不证明内容或美观，单图采用不证明画风正式准入；失败、不完整和未验证步骤照实记录。
