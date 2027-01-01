---
name: badminton-rally-review
description: 用本地羽毛球录像或目录做快剪、球路跟踪、逐分复盘、个人动作分析、多人轮转计分。多场合辑默认采用 Kae 羽球日记，逐球核对动态比分，片头最多 10 个高光同步显示比分，生成 9:19.5 微信长屏版、封面和离线回放页。Edit badminton rallies, combine matches with rally-by-rally scores and a synced top-ten reel, review shuttle trails, footwork and team rotation scoring.
---

# Badminton Rally Studio 2.0 · 羽毛球逐分剪辑与复盘

当用户只给一条羽毛球视频路径，默认执行下列全部步骤。无需用户另写命令、表格或说明。若路径及上下文都无法确认运动类型，先从本地抽看画面。无关视频不要启动本流程。若用户明确要求部分功能，遵从其范围。单场默认交付一份 9:16 视频号竖屏成片，多场合辑默认交付一份 9:19.5 微信长屏成片。两者均附离线回放页和 3:4 封面。单场仅需横版时在 build 和 publish 加 --no-mobile。

本地成片、封面和复盘页保留清晰人脸。定制剪辑和续剪也按此规则执行。需要收紧画面时保留完整的击球动作和球路。仅给公开 GitHub README 制作示范图或 GIF 副本时，模糊全部可见人脸，包括场边人员。示例中的比分、解说和统计使用虚构数据。逐帧检查后再使用示例。比赛视频、原声、球衣照片、逐分表和个人分析只保存在本地。

多段录像或多人轮转赛，先按拍摄时间排片。再逐回合核对近远场四人的上衣、下装和护具。遇到相似球衣，回看原片的换人过程，用鞋色辅助判断。单独核实换场、换边和续拍，标明缺录，不补造回合。正片按拍摄顺序剪辑。单场和轮转赛的片尾慢放标出原回合号和“回放不计分”，隐藏实时比分。

## 保存与检查

- 默认采用标准保存 `standard`。原片保持原位。普通单双打保留视频号成片、纯净快剪、封面、网页、逐拍表及已生成的个人动作复盘。精简 `compact` 不保留两份横版。完整 `full` 额外保留横版球路。按用户要求在 scan 或 publish 指定 `--storage compact` 或 `--storage full`。仅横版时保留两份横版。轮转赛使用专用文件组合。
- 使用 match.py 创建独立运行目录。程序在媒体和文件清单通过检查后清理本次可重建的缓存。保持原片、Session、跟踪记录、动作证据和已交付文件可用。不要自动删除原片、旧版归档或其他场次。不要把原片、交付目录和个人数据加入公开仓库。
- 确认 `Output/delivery.json` 列出的文件均可访问。常规复验用 verify。仅有成品时用 `python -B scripts/delivery.py OUTPUT` 核对保留文件的 SHA-256 摘要，说明此项只检查文件是否改变。

## 选择模式

**多场独立比赛合辑**　用户给目录、要求合并独立场次或制作羽球日记时，先读[多场比赛合并快剪](references/compilation.md)，使用 `compile`。Codex 在本地核对实拍顺序、切点、署名和比分并整理清单。默认使用 Kae 羽球日记微信长屏版（1080 × 2340，60 帧/秒）。先放 2 秒封面，再精选最多 10 个完整多拍，每球配一行短解说。正片保留全部回合。默认逐球核对，按本人一方在左记录球前和球后比分。重发、试发和中断不加分。高光引用正片同一回合的比分和变分时点。终场比分独立核实，放在回合号旁。随片交付 scores.csv。高光和正片共用 1080 × 608 全宽球场窗口。比分牌与回合进度条间隔 88 像素。正片按回合数最多的一场统一格网。时间轴按实际时长分段，下方为微信文案预留 420 像素。用户只给路径时也按此流程完成合辑。单场续拍和累计计分轮转赛仍走各自流程。

用户提到多人轮转、百分赛、团队接力或跨轮累计，或抽查发现持续换人且比分延续时，先读 [多人轮转剪辑与计分](references/rotation.md)。使用下方启动示例设置环境，**把示例最后一条扫描命令换成轮转赛扫描**。此模式由 Codex 根据实拍标注，始终按队伍计分。不要执行普通单双打的分局、个人归因和发布步骤。只换边、换球场或接续拍摄不等于换人。

轮转赛默认先到 100 分获胜。任一队先到下一个整十时换人，两队都保留累计分。实际分轮以阵容变化为准，报分不符时回看原片。开场近场 A 队固定在右，远场 B 队固定在左。正片按回合适度调低原声音量，保留人声。片尾小结只列轮次和累计 B∶A。

## 个人动作复盘

普通单双打已确认本场本人且有本人逐拍表时，按 [个人动作复盘](references/motion.md) 继续生成一套独立的私人动作视频、可跳转报告、训练计划和成长档案。保留视频号版。用户只要动作分析时复用本场 Session，跳过已完成的剪辑和发布。尚无标注时，从原片确认身份并按普通流程整理本人逐拍表。本人不明确时先问，不能用搭档或轮转全队的记录代替。用户只要求原有成片时不追加动作复盘。

## 末球与终场确认

若用户明确要求普通单双打不写终场胜负，先在 Session/summary.json 设置 `"score_mode": "off"`，再 build。保留发球方，winner 填 ?。仅描述可见动作和回球，不在文案或片尾补写比分和胜负。此时无需追问终场。

需要记分时，把末球归属和终场比分分开核对。先看末拍、落点和现场判罚，再对照报分与球前累计。没有下一次发球时，不能凭发球方、庆祝动作或谁接近目标分就判定胜方。

只要判分或终场仍有疑点，先暂停相关导出，保留现有定稿。向用户列出原片、时码、队名与球前比分，问清最后一球归谁、双方最终各得多少分。单独的数字、未标方向的比分或相互矛盾的说法都需要澄清。收到能消除歧义的明确答复后再改。不得将静默、预选项或模型推断当成确认。

多场合辑中，若用户确认无法回忆中途争议，按[合辑计分规则](references/compilation.md#逐球核对与动态比分)隐藏不确定的数字。下一次明确报分后恢复。用户已经指定此处理方式时直接沿用。不得用终场倒推中间过程。末球或终场归属有疑问仍先确认。

轮转赛还须按 [末球与终场比分](references/rotation.md#末球与终场比分) 写入本场独立核对记录。普通单双打按实际分局与赛制核实，沿用各自的队名和文件格式。

## 启动

在当前任务的可写工作区执行，保留原片。不要切换到技能目录或向其中写入缓存。PowerShell 中用单引号保护路径。下面的 VIDEO 替换成用户的原始路径。使用实际加载的技能目录定位 scripts/match.py。以下示例兼容两种用户安装位置。每个新的 PowerShell 会话都要先设置入口和解释器。优先使用用户指定的 RALLY_PYTHON，其次使用 README 创建的虚拟环境。

```powershell
$entry = Join-Path $HOME '.agents\skills\badminton-rally-review\scripts\match.py'
if (!(Test-Path -LiteralPath $entry)) {
    $entry = Join-Path $HOME '.codex\skills\badminton-rally-review\scripts\match.py'
}
$runtime = Join-Path $HOME '.venvs\badminton-rally-review\Scripts\python.exe'
if (!$env:RALLY_PYTHON -and (Test-Path -LiteralPath $runtime)) {
    $env:RALLY_PYTHON = $runtime
}
$video = 'VIDEO'
python -I -B -X utf8 $entry $video
```

读取输出的 Run、Job、Session 和 Output。每次新启动都会建立独立目录。下文 RUN 用实际 Run 值替换。各次调用在同一工作区进行，重新设置 $entry、$video。输出位于 outputs 下。支持从 0 秒开始、正向 1920×1080、有音频的 HLG 或 BT.709 固定机位视频。其他规格先核对转向、时间和声音，必要时在 work 下用 FFmpeg 制作符合条件的副本，说明转换和时码对应。

## 普通单双打流程

默认用用户的语言回复。视频和播放器的固定标签为中文。先在目标 Python 中确认 PyTorch 可用 CUDA，并确认 FFmpeg 支持 CUDA 解码与 h264_nvenc。任一条件不满足或不确定时，给 build 和 publish 都加 --software。

1. 打开 Job/scan 下的全片图表，每秒两帧。用原帧率抽查发球、最后一拍和各段空档。保留发球失误与短回合，排除捡球、等待及邻场干扰。只做扫描不会生成成片，继续处理。
2. 确定队伍。用户已在本场指认本人时，B 为本人一队，A 为对手，换边时沿用原代号。若本场身份未知，默认 A 为开局近队，B 为开局远队，按衣着分别描述场上球员。不要用上一场衣着猜测本人，也不因缺少身份而停止剪辑或复盘。仅在明确要求个人归因却无法确认时询问本人身份，其余工作继续。
3. 根据画面填写 Session/rallies.csv。id 从 1 连续递增，start 为发球触拍秒，end 为第一次落地或其他死球秒，均按原片时码。每分自动前后留约半秒，勿预加留白。server 和 winner 取 A、B，证据不足填 ?，重发填 LET 到 winner。同局连续比赛的 winner 留空会依据下一次发球方推断。用 boundary_uncertain、gap_before、new_game 的值 1 标记存疑切点、断档或新局。复查相邻回合，防止裁掉发球或重复同一动作。
4. 运行 `python -I -B -X utf8 $entry $video build --run RUN --wide`。默认用全场取景。球场集中在画面中部且球始终在主取景范围内时可省略 --wide。无可用 NVIDIA 显卡时加 --software。cut-badminton 核对区间，Court Notes 复核末拍，RallyLens 的 TrackNetV3 追踪羽毛球，FFmpeg 按统一帧表导出横版纯净快剪与横版球路视频。查看 Job/checks/verification.json 与成片，确认切点、音轨和标记。查看 Job/video/court.jpg 与 court.json。核对本场侧界和邻场干扰。自动判断依赖白线、绿色或青绿色场地和可信发球位置。证据不足时保留全宽。若画面明确需要手动限定，先在新运行的 Session/court.json 写入原片像素左右界，例如 `{"left": 120, "right": 1840}`，再 build。
   - 发现多球同框时，复核发球触拍和边界。可在 Session/court.json 单独写 `{"exclude":[[3.10,3.50,0,0,250,900]]}`。每行按原片起止秒、左上和右下像素排列，包含起点，不含终点。只排除核实过的干扰候选。省略 left、right 时沿用自动边界。改了切点或排除区后重新 build，不能只改报告。
   - 查看 Job/video/quality.json。逐项回看 alerts 的短回合、低覆盖、边界、球位横向跳变或人工标记，以及 possible_gaps 中的疑似漏球。对跳变要核对击球前后的动作。扣杀后的高速反向飞行也可能触发提示。用实拍核实，不自动补回合或补轨迹。覆盖率按 60 帧/秒计算，从发球起到死球前为止，不含剪辑留白。分别列出候选观测与短时插值。若横版验证失败，先排查原因，禁止把失败结果当成定稿。
5. 核查 Job/plan/evidence、Job/video/positions.csv 和原片。按触拍、来球、下一拍辨认球员。由 Codex 在 Session 中写入下列 UTF-8 表格与总结。避免把搭档的失误计给用户。
   - shots.csv 列为 id,t,kind,receiver_t,zone,note,origin,reply。origin 为本人触拍区，zone 为对手接球区，reply 仅填核实的上手或低手。新增标注 origin、reply 均可留空。t 和 receiver_t 为原片击球与对手接球秒。仅记可辨认的本人击球。身份未知时统计 B 队，在 note 中注明击球人衣着。zone 按画面方向写左、中、右及前、中、后场，例如左前场、中场中路、右后场。
   - review.csv 列为 id,note,loss,reason,ground,formation。formation 可写前后进攻、并排防守或轮转补位。没有直接证据时留空。每分一行。note 写主要过程，loss 为失分短标签，reason 写依据，ground 为实际落区，遮挡或出画填未定。
   - summary.json 在单打时用“单打复盘”作标题。用 player_side 填本人开局 near 或 far，用 side_changes 数组列出每次换边后首个回合号。未确认本人时不填这两项。保留已有 score_mode。文件含 title、player、neutral、lead、cards、ground_note、loss_note、method。cards 为对象数组，每项含 title、text 和回合编号数组 ids。未知本人时设置 neutral 为 true，在 player 说明 A、B 两队位置。说明样本量、推定胜方及待核实项。分开统计接球区域和实际落地，区分标记覆盖率和识别准确率。
6. 默认将手机解说、精彩回合、慢放及片尾编排写在 summary.json 的 mobile 对象里。按 [手机竖版编排](references/portrait.md) 从本场选出四个精彩回合写到 stars，少于四分时全选。另选一至两个做半速回放。可先用缺省排序，核对技术特点、回合间隔和轨迹可见性后再决定是否指定。用 10 列、最多 4 行的回合格显示当前编号和精彩回合。底部时间轴贴底并横跨全宽，球路、分析、慢放、总结按成片实际时长分配宽度。复盘页支持点编号、星标和章节跳转，也可拖动时间轴。直接播放 MP4 时，这些标记只作提示。正片保留原声和原有音量，只在剪切点短暂淡入淡出。半速回放只铺轻微场馆环境声，不拉慢原声或另加击球声。最后几秒定格球场，小结上滑至全屏并停留，保留时间轴。由 Codex 生成这些内容，不要求用户填写。首轮 build 只生成横版和初稿时，继续执行发布。核对横版 trail.mp4 的精彩帧。选择轨迹明显、人物清楚、居中裁切后主体完整的一帧。将横版 60 帧/秒时间轴上的零起始帧号写入 mobile.cover_frame。
7. 有个人动作任务时，先按动作复盘说明完成动作复核。使用 Job/motion 保存 index.json、tracks.json、player.json、review.json 和 verification.json。把个人交付文件写入 Output/个人动作复盘。保留每项剔除原因。不要将多人合并成一份成长档案。

   运行 `python -I -B -X utf8 $entry $video publish --run RUN`。无可用 NVIDIA 显卡时加 --software。该步骤读取本次横版、逐分表和逐拍证据，制作并校验一份 1080×1920、60 帧/秒的视频号竖屏成片，并生成报告。切勿直接从旧比赛复制结论。仅需改字或更换慢放时可用原 Run 再次 publish，不必重跑跟踪。
8. 核对 Job/mobile 下的 verification.json、plan.json、shortened.json、layout.json 和输出画面。若有截短，缩写相应文字后重新发布。抽看正片、失分回放、慢放和小结，核对人名、队伍、解说与触拍。试听慢放。检查当前回合高亮、精彩回合星标和时间。确认时间轴贴底，网页拖动位置与画面刻度一致。如有视频号发布预览，检查平台文案是否遮挡回合编号和时间。可运行 `python -I -B -X utf8 $entry $video verify --run RUN` 复验。检查封面 cover.jpg 尺寸为 1080×1440，核对标题、回合数、球路和人物裁切。
9. 先给出 Output 的完整路径、trail-channels.mp4、channels-review.html、cover.jpg 和 review.html。注明时长与精彩回合时间。按 delivery.json 提供实际保留的横版、逐拍表和个人动作入口。核对网页回放与区域跳转。说明样本、轨迹缺口和身份疑点。有记分任务时再说明判分依据和待核项。

## 来源

内含本地工作所用的必要文件。cut-badminton 来自 [badminton-ai](https://github.com/alejandrapeteksano-ctrl/badminton-ai/tree/c6f635ac4454c241f117d71b38ae092417795ee9)，其仓库没有标明再分发许可，保留在本地使用。球路网络和权重取自 [RallyLens](https://github.com/indraseptianto/badminton-rallylens/tree/cd32b981f39e562a45d2195d20ed228e5133b9d7)，保留了 LICENSE 和第三方声明。审片脚本来自 [Court Notes](https://github.com/chinmay-dhok/court-notes-ai-coach/tree/64216c28bda4300d08a92c2372d2197f59489b11)。三个项目通过统一的原片秒数衔接。
