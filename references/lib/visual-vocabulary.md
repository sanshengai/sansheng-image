# 精准视觉控词与柔和力量配色手册

写 `brief.json` 的 `visual`、`content.camera`、`content.lighting`、`content.mood` 或审图返修时，用具体可编译的视觉词汇替代「好看 / 高级 / 有质感」等模糊词。本页词表用于辅助描述画面，不改写画风合同的锁定层。

## 1. 七维结构化生图控词表（中英双语）

中英双语词汇可直接用于编译提示词；跨维度同名概念已加前缀消歧（`空间/构图/版式`），中英文字混排统一按 `Aa`（西文字形）与 `永`（中文字形）对应校准。

| 维度 | 常用精准词（直接填入 brief / 返修意见） |
|---|---|
| **图像形式** | `写实 Realistic` · `抽象 Abstract` · `插画 Illustration` · `摄影 Photography` · `拼贴 Collage` · `剪影 Silhouette` · `图标 Icon` · `纹理 Texture` · `图形化 Graphic` · `合成 Composite` |
| **空间与构图** | `空间·留白 Whitespace` · `空间·层次 Layering` · `纵深 Depth` · `空间·透视 Perspective` · `比例 Scale` · `引导 Guidance` · `包围 Enclosure` · `开放 Openness` · `节奏 Rhythm` · `空间·虚实 Solid & Void` · `中轴 Axis` · `阵列 Array` · `构图·重复 Repetition` · `渐变 Gradient` · `聚焦 Focus` · `构图·对比 Contrast` · `构成 Composition` |
| **光影控制** | `自然光 Natural Light` · `柔光 Soft Light` · `硬光 Hard Light` · `逆光 Backlight` · `侧光 Side Light` · `顶光 Top Light` · `光斑 Light Spot` · `阴影 Shadow` · `光晕 Glow` · `光影对比 Light & Shadow Contrast` |
| **材质肌理** | `金属 Metal` · `玻璃 Glass` · `塑料 Plastic` · `木材 Wood` · `石材 Stone` · `皮革 Leather` · `织物 Fabric` · `混合材质 Mixed Materials` · `可持续材料 Sustainable` · `特殊材质 Special Materials` |
| **色彩策略** | `色相 Hue` · `明度 Value` · `饱和度 Saturation` · `冷暖 Temperature` · `对比色 Complementary` · `邻近色 Analogous` · `同类色 Monochromatic` · `色彩比例 Color Ratio（70/20/10）` · `色彩情绪 Color Emotion` · `品牌色 Brand Color` |
| **情绪基调** | `高级 Premium` · `温暖 Warm` · `冷静 Calm` · `活力 Energetic` · `轻松 Relaxed` · `科技感 Tech` · `自然 Natural` · `浪漫 Romantic` · `信任 Trust` · `愉悦 Pleasure` |
| **字体与版式** | `字重 Weight` · `字距 Tracking` · `行距 Leading` · `层级 Hierarchy` · `字体·对比 Contrast` · `风格 Style` · `可读性 Readability` · `中英搭配 Font Pairing（Aa 西文 / 永 中文）` · `居中 Center` · `左对齐 Left Align` · `右对齐 Right Align` · `两栏式 Two Columns` · `网格 Grid` · `版式·留白 Whitespace` · `对齐轴线 Alignment` · `动态版式 Dynamic Layout` |

### 按观感症状快速落词

- 画面发闷或太挤 → 明确写 `generous Whitespace`、调大主次 `Scale`、用 `Openness` 与 `Solid & Void` 去掉多余外框。
- 主体不突出或偏平 → 补充 `Side Light` 或 `Backlight` 轮廓光、`Layering` 前中后景与 `Focus` 单一焦点。
- 色彩脏浊或显得廉价 → 压低大面积 `Saturation`，采用 `70/20/10 Color Ratio` 与 `Analogous` / `Monochromatic` 色域，用 `Wood / Fabric / Stone / Glass` 等具体材质取代泛泛的「高级感」。

## 2. 「温柔力量」色系与 70 / 20 / 10 配比

需要柔和耐看、柔而不弱且文字高可读的图卡、封面与信息图时，可采用「四位一体」结构：**约 70% 浅暖纸底 + 约 20% 深锚定文字与结构 + ≤ 10% 冷暖低饱和主题与提气点缀**（零纯黑 `#000000`，深色自带暖棕或冷灰相以保文字清晰）。

`palettes/palettes.json` 已在「温柔力量」分组内置 4 套不重叠色板，可直接在 `sb2:` 码里调用（不适用于锁色画风）：

| 色系 id | 名称 | 核心 5 色（含深锚定与暖纸底） | 适用题材示例 |
|---|---|---|---|
| `roserock` | 雾玫岩灰 | `#D9B2B3` · `#6E7F8D` · `#7A6256` · `#E7D5D2` · `#F4EEE7` | 人文、心理、播客封面（如 `sb2:xhs/C31-roserock`） |
| `sagesand` | 鼠尾暖沙 | `#A8B8A1` · `#8A907F` · `#57483F` · `#E8DDCC` · `#F4EFE6` | 自然、科普、护眼长读图卡（如 `sb2:xhs/C31-sagesand`） |
| `cardamom` | 豆蔻奶油 | `#A9C6BC` · `#C98F84` · `#7C5E4E` · `#F0E4D6` · `#F7F1E8` | 东方节气、生活、亲子插图（如 `sb2:wxillus/C35-cardamom`） |
| `wheatfrost` | 麦穗雾凇 | `#D8B76A` · `#879989` · `#595650` · `#E6D9BE` · `#F4F0E8` | 商业周期、年报、纪念信息图（如 `sb2:info/C42-wheatfrost`） |

### 日常组与宋式配色

日常组保留三种主题色。深蓝纸白 `inkpaper` 用纸白兼作底色，另加深墨，共四色。杏粉陶土 `apricotclay`、天蓝海盐 `skycove`、朱红杏橙 `vermilion`、嫩芽初春 `springbud` 另有深墨与浅纸两种支撑色。把它们留给文字、轮廓和空白，避免支撑色抢走主题。

东方组新增竹影槐黄 `zhuying`、墨红映砂 `mohong`、汴水暮色 `bianshui`、胭脂暖灰 `yanzhi`、雾蓝银灰 `wulanyin`。可借 `material_cue` 想象颜料与纸面。`mood_cue` 仅供构思，须服从画风、用途和用户构图。

各套的 `slot` 表示色彩用途，`weight` 是参考面积。使用比例色带时遵循各自的宽窄关系，不给每个物件平均铺色。深色封面 C90 把最大底色位置留给明度最低的锚色。

## 3. 概念词条卡 / 知识图卡高扫描范式

制作概念拆解、术语词条或对比类知识图卡时，可结合 [figure-types.md](figure-types.md) 使用以下高可读范式：

- **色彩节制**：底色占 70% 以上，灰白结构与单色图解占 15%–20%，单一高亮点缀色严控 ≤ 10%（仅给关键词或短下划线）。
- **网格与微结构**：顶部大页码 + 双色标题 + 两行总定义；主体用 `2 列 × N 行` 极细分割线网格，每格统一「编号短杠 | 词条与定义 | 单色几何抽象微图示」，全页保持同一对齐轴线。
- **图形化减负**：抽象概念优先用点、线、面、虚线、渐变与肌理等极简几何图解说明，减少大段文字与无关装饰。
