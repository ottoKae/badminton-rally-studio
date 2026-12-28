# 第三方组件与来源

- [badminton-ai](https://github.com/alejandrapeteksano-ctrl/badminton-ai/tree/c6f635ac4454c241f117d71b38ae092417795ee9) 用于核对切点与回合顺序。所取版本没有附带明确的再分发许可。脚本和配置留在本机，Git 忽略整个 `scripts/badminton-ai/` 目录。
- [Court Notes](https://github.com/chinmay-dhok/court-notes-ai-coach/tree/64216c28bda4300d08a92c2372d2197f59489b11) 提供抽帧和回合图表脚本。保留 [MIT 许可](skills/badminton-rally-review/scripts/court-notes-ai-coach/LICENSE)。
- [RallyLens](https://github.com/indraseptianto/badminton-rallylens/tree/cd32b981f39e562a45d2195d20ed228e5133b9d7) 提供 TrackNetV3 网络结构。保留 [许可](skills/badminton-rally-review/scripts/track/LICENSE) 和 [第三方声明](skills/badminton-rally-review/scripts/track/THIRD_PARTY_NOTICES.md)。[预训练权重](https://github.com/indraseptianto/badminton-rallylens/blob/cd32b981f39e562a45d2195d20ed228e5133b9d7/models/shuttle_tracknet.pth) 单独保存在本机。

- [MediaPipe Pose Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/pose_landmarker) 用于本地关键点检测。[Full 模型](https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task) 另行下载，摘要见 [track.py](skills/badminton-rally-review/scripts/motion/track.py)。仓库不分发模型。
- 动作复盘的设计参考了 [badminton-knowledge](https://github.com/skystmm/badminton-knowledge) 的专项纠错思路、[pose-analysis-skill](https://github.com/jayv29/pose-analysis-skill) 的训练报告结构和 [mediapipe-movement-quality](https://github.com/yinli113/mediapipe-movement-quality) 的可见性检查。项目独立实现了脚本，未打包上述 Skill 的代码、资料或模型。

脚本与配置的 SHA-256 见 [bridge.py](skills/badminton-rally-review/scripts/bridge.py)。权重摘要见 [infer.py](skills/badminton-rally-review/scripts/track/infer.py)。恢复命令只在文件缺失时写入，已有文件内容不同则报错。

FFmpeg、Python 环境、系统字体和辅助视频技能由本机提供。Git 不包含这些组件。本项目的自编部分采用 [MIT 许可](LICENSE)。第三方组件各自的许可及来源见上文。
