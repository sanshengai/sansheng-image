# 网页与 App 图片交付规范

生成与导出默认采用**无损母版归档 + 轻量 WebP/AVIF 交付**双轨分离：母版 PNG 留在本地或归档目录供二次排字与印刷，面向网页、App 与 CDN 的交付文件统一转轻量格式并控制单图体积预算。

## 交付档位与体积预算

| 档位 (`--profile`) | 适用场景 | 推荐格式 | 单图体积上限 | 质量建议 |
|---|---|---|---|---|
| `web-image` | 正文插图、卡片配图、全屏底图 | WebP / AVIF（兼容回退 JPEG） | <= 600 KB | WebP q80--85（保留 RGBA 透明通道） |
| `web-cover` | 封面图、海报网页预览、视频封面 | WebP / AVIF | <= 350 KB | WebP q80--82 |
| `web-thumb` | 列表缩略图、小尺寸头像 | WebP / AVIF | <= 120 KB | WebP q75--80 |

## 导出与上线前自检

```bash
# 将本地 PNG 母版转为符合体积预算的 WebP（自动保留透明通道，超预算时平滑下调质量）
python3 scripts/stylebook/web_delivery.py master.png -o delivery.webp --profile web-cover

# 上线前只读校验图片是否超预算或误用原始 PNG
python3 scripts/stylebook/web_delivery.py --check-only delivery.webp --profile web-cover
```

## 存储与发版边界

- 不把数 MB 的未压缩 PNG 母版直接提交进站点静态包或对象存储。
- 仅同步页面实际引用的图片资源，避免把整批历史原图或未引用候选图堆积在对象存储中。
- 透明底插画（如贴纸、去底人物/物件卡片）直接导出 RGBA WebP，无需为兼容改回不透明底或保留巨型 PNG。
