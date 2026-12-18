# v15 备份（2026-12-07）

这一版是「一局流程（今天 → 训练 → 结算）」的定稿快照，包含：单文件应用、六份角色规格、纪要与施工口径、双端截图。

| 文件 | 字节 | sha256(前16) |
|---|---:|---|
| `00-MEETING.md` | 21,097 | `99945bd3cfa397ec` |
| `01-art-scene.md` | 16,213 | `a9040fb821911b3c` |
| `02-interaction-spec.md` | 20,837 | `8405dc3dc3d7b14e` |
| `03-ux-a11y.md` | 23,451 | `5c15268803ab026e` |
| `04-impl-perf.md` | 17,005 | `8b2aebc1798e3843` |
| `05-game-loop.md` | 18,341 | `6736e4ace490f1c1` |
| `06-cognitive-load.md` | 17,203 | `59afd479f99dca2b` |
| `10-SPEC.md` | 16,019 | `8d6282a7fd3c41b1` |
| `app-v1.html` | 19,601 | `be40091930d65706` |
| `app.html` | 36,124 | `73e8fdfb2c5465cc` |
| `shot-v15-desktop.png` | 1,359,839 | `149841809a85c032` |
| `shot-v15-mobile.png` | 349,505 | `3722afacac0f88ec` |

## 如何跑

直接双击 `app.html`（`file://` 可用，图片是相对路径）。自测：`app.html?selftest=1` → 应输出 `SELFTEST 10/10`。

## 校验

- 桌面 1440×900：`scrollWidth == innerWidth`，`body.scrollHeight == 900`
- 移动 390×844：同上，`844`
- 训练屏：`animationName === 'none'`、`backgroundImage === 'none'`、无 `\d+s` 倒计时文本
- 正文对比度：按区域 p95 背景 ≥ 6.0:1