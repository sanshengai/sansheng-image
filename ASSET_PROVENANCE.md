# Style reference provenance

Since 2026-09-30 (library v2) the bundled `styles/C*/anchor.png` files are **reference images taken from MIT-licensed upstream repositories** (`yang0/handraw-style`, `threerocks/hand-drawn-styles`), resized to at most 768 px. They are used only to convey technique, line, material and colour to the image model; the compiler forbids copying their subjects. Thirty-eight of the 57 styles carry such a reference; the rest are described by text only. The earlier self-generated anchors were retired (they remain in Git history).

Since 2026-10-02 the 34 styles that had no upstream sample use a **project-made style reference sheet** as their anchor (palette, materials, motifs, composition; drawn with no people or animals so that no subject leaks into new pictures), resized to 1024 px. These are recorded with origin `sanshengai/sansheng-image` under the project's MIT license. Every style also ships a display version of its style sheet as `samples/bd.webp`.

`styles/anchor-provenance.json` records, for each distributed reference, its SHA-256, upstream repository, item number and license. `python3 scripts/stylebook/anchor_provenance.py` checks the ledger against the files and the contracts, and rejects a reference that has no MIT upstream entry.

Style names in contracts (`inspiration.names`) credit the artists, studios and works that inspired a look. They describe where an image style comes from; they do not imply affiliation with or endorsement by those creators. The per-style same-topic samples in `styles/C*/samples/` (a person scene, an object scene and a small infographic, all generated on 2026-09-30 with the Codex built-in image tool, whose underlying model ID is not exposed) show one successful result each, not a guarantee for other subjects.

Image provenance does not replace content and visual review before reuse.

The three `examples/motion/` research candidates retain AI-generated experiment images, verbatim animation HTML returned by `claude-opus-5-5`, director notes and rendered key states. `examples/motion/manifest.json` binds the actual files and common output specification. Full original image-generation receipts are not included in this bundle; the examples do not certify user adoption, platform playback or a general quality improvement. The separately licensed font retains its OFL notice. No upstream lemo-wake source code is bundled.

## Colour sources and palette cards

The five Daily palettes use lead colours estimated by sampling the pigment bands in 教作图的大雨’s WeChat article 《色彩会说话：6组日常能用的情绪配色》. That article does not specify HEX values. The project chose the supporting ink and paper colours. The five new Oriental palettes use the printed HEX values in the same author's 《宋式配色为什么这么舒服？看懂这九组，你就知道怎么用了》. They are modern interpretations of Song aesthetics. The short stories, material descriptions, slot assignments and area weights were written for this project.

All 32 finished impasto cards are original project-made display assets, created through the Codex subscription image tool (receipt identifier `codex-builtin`). Four original studies served as composition references within the series. Each approved card was encoded as a 960 × 640 WebP. The palette names and seals are separate live lettering. Display paper and pigment can vary from the specified HEX values, which remain authoritative in `palettes/palettes.json`. The source articles’ illustrations and text are not redistributed. `gallery/palette-showcase.json` records approved files, hashes and variants separately from the 36 previously reviewed style examples. External card files are excluded from the install package. The generator receives a separate, programmatically drawn strip of plain colours.

## Palette postcard lettering

The titles and seal use a project-specific WOFF2 subset of [Ma Shan Zheng from Google Fonts](https://github.com/google/fonts/tree/main/ofl/mashanzheng), copyright 2018 The Ma Shan Zheng Project Authors. The subset is renamed **Palette Brush** and distributed under the [SIL Open Font License 1.1](https://github.com/google/fonts/blob/main/ofl/mashanzheng/OFL.txt). The full [license](gallery/fonts/OFL.txt) is also in the font's name table. No system fonts are distributed.

`gallery/motion.css` embeds the 52,244-byte subset for offline use. The 32 title names and seven group labels require 110 distinct Chinese characters. The seal adds 宋. Titles, rules and seals sit on the paper margin as live elements. The external WebP images stay unlettered.

For maintenance, install `fonttools[woff]` and run `python3 scripts/build_palette_font.py` to verify the character map, outlines and license. To recreate the subset with fonttools 4.69.1 and Brotli 1.2.1, pass `--source MaShanZheng-Regular.ttf` using the [upstream file](https://github.com/google/fonts/blob/main/ofl/mashanzheng/MaShanZheng-Regular.ttf). The script verifies the source SHA-256 (`6d2546bb189c732a8ca29af9e22457b152387d158aa459e4ac2ce1e51788b7fb`). The subset SHA-256 is `92b2087cd3a0f081fb4b749e7e5a61e8dacff1a1b410f5e28bdfd860ef6c3cfe`.

## Full-size README images

`assets/C01-story-sample.webp` and `assets/C32-infographic-sample.webp` are quality-88 WebP encodes of C01-q1 and C32-q3 at their original 1254 × 1254 resolution. The source PNG hashes are `acc2a9767da459bd743a59bb49833f043755b7eecf810e540a6792bf7b11aee9` and `f41571c36d6a6a222c63464ea2ea6c3cff0b86e42f8635a7c7db4c43c1b1277b`, respectively. The encoding is lossy. Content and lettering were not retouched.

## Selected README display media

`assets/readme/provenance.json` records the source and output SHA-256, dimensions, byte sizes and display processing for the two full-size images and six selected display files. These are a small display exception to the complete website sample library being excluded from the repository and install package. Compositions use the actual output images intact; they only arrange, resize and encode them, without retouching or altering their lettering. Source file records for website-only samples describe their origin, not a promise that the entire sample library is bundled.

| Display file | Actual project outputs shown | Scope |
|---|---|---|
| `gallery-entry.webp` | C30, C74 and C19 cover samples; C91 `cv-wave22.png` | A designed link card to the live gallery, not a screenshot or a new generated image. C91 is admitted; availability of the other styles does not imply admission. |
| `article-story.webp` | Resized C01-q1 | Single successful narrative image. |
| `article-explainer.webp` | Resized C32-q3 | Single successful explanation image. |
| `xiaohongshu-series.webp` | C27 afternoon-tea pages 1, 2 and 6 | Selected cover, overview and closing checklist; not a new consumer-validation result. |
| `ppt-pages.webp` | C42 slide pages 2, 3 and 5 | Selected image-based agenda, explanation and data-comparison pages; no editable-element claim. |
| `article-motion.webp` | Resized website `article-message/poster.png`; full GIF linked on the website | The project's AI-generated clay-style message-journey film. Production/browser reviewed; no individual platform phone-preview result for this exact file. |

The displayed motion film retains the font notice above. Project-authored media do not relicense external lemo-wake tools or assets: the optional upstream workflow keeps its separate CC BY-NC 4.0 and applicable asset licenses, as described in `THIRD_PARTY_NOTICES.md`.

The MIT license in `LICENSE` covers the repository's original code, text, and bundled project images to the extent the contributor has rights to license them. Third-party code and text retain the notices in `THIRD_PARTY_NOTICES.md`.

New style studies for C93 and C98 are project-generated with the Codex built-in image tool. Their original bytes and source records are verified before ledger registration. The C93 board contains example subjects; the compiler isolates its technique from its layout, subjects and lettering. The C98 study supplies material qualities only; its written recipe controls ornamental order. Neither reference certifies full scene coverage.
