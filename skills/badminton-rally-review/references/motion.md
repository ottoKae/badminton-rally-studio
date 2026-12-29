# 个人动作复盘

在原片上复核本人击球。保留已定稿视频，另建私人复盘目录。所有标注由 Codex 完成。先核实本场本人和搭档。只有上一场身份、队伍记录、人物被遮挡或衣着不足以区分时，先询问。对方未回复时继续处理不涉及身份的部分。轮转赛不能把全队击球表当个人表。如明确需要分析某位轮转球员，先单独确认其上场段和衣着，每个原片单建本人逐拍表，原有队伍计分不变。

## 环境与输入

在项目根目录执行。$video 为横向、从 0 秒开始的原片，$session 为本场 Session，$entry 为当前技能 scripts/match.py 的完整路径。设置 $work 为独立的本地工作目录，$out 为新的空交付目录。保留这些变量。工作目录与交付目录均不得放在技能目录下。先读 summary.json、rallies.csv 和 shots.csv。只用已确认的本人击球。身份未知或 neutral 为 true 时先核实，不能将团队数据改名。原片必须与这些表的时码一致。保留原始输入，若需更正，在个人工作区建单独副本。

使用独立环境，避免更改快剪所用的 NumPy 版本。已安装时直接复用。首次安装才执行下载。安装环境和模型都在项目 local 下。

~~~powershell
$motion = Join-Path (Split-Path $entry) 'motion'
$mp = Join-Path $PWD 'local\motion-py\Scripts\python.exe'
$model = Join-Path $PWD 'local\pose_landmarker_full.task'
$null = New-Item -ItemType Directory -Force -Path $work
$env:MPLCONFIGDIR = Join-Path $work 'mpl'
$env:PYTHONUTF8 = '1'
if (!(Test-Path $mp)) {
    python -m venv local\motion-py
    & $mp -m pip install --only-binary=:all: -r "$motion\requirements.txt"
}
& $mp -m pip check
if (!(Test-Path $model)) {
    Invoke-WebRequest 'https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task' -OutFile $model
}
if ((Get-FileHash $model).Hash -ne '5134A3AAD27A58B93DA0088D431F366DA362B44E3CCFBE3462B3827A839011B1') { throw 'Check the pose model' }
$player = Join-Path $work 'player.json'
$review = Join-Path $work 'review.json'
~~~

## 本人定位

在本场 summary.json 中写入开场本人所在的半场 `player_side`，取 `near` 或 `far`。另写 `side_changes`，按升序列出每次实际换边后首个回合的编号，未换边填空数组。不要把新的局次直接当成换边。本人半场未核实时省略这两个字段，报告会标记为未标注。

1. 运行 `& $mp -B "$motion\frames.py" $video $session $work --model $model`。可追加 `--region X Y W H`，以偶数原片像素指定观察区。输出 index.json 和 index-*.jpg。使用模型时还会生成 candidates.json。每拍的五个时间点分别标出人体候选。center 是原片躯干中心，torso 是肩髋中点的投影距离。相邻两张图中，只有位置、体型和上衣颜色相近且双向匹配唯一时才沿用 P 编号。编号每拍重置，不能据此确认本人。人少、远景或遮挡可能漏检。候选不足时直接核对原画。省略 --model 可只生成基础索引。每行按第 1 列所示的逐拍序号 n 排列，R 是回合号。同一回合可有多拍。五列对应标记前 0.8、0.4 秒，标记时刻，以及后 0.4、0.8 秒。边界处以每格标出的时间为准。
2. 回看原速和逐帧画面，用球衣、下装、鞋色与连续移动确定本人。不按人脸自动匹配。将结果写成 UTF-8 的 player.json。source 取 index.json 的完整 source 摘要，player 写确认过的短身份描述。tracks 以字符串 n 为键，每个值含 height（本人直立时的像素高度）和 anchors，按时间升序列出多组 [相对触拍秒,躯干中心X,躯干中心Y]，用原片绝对像素。跨步时在方向改变处加点。可用 contact 指定经复看的绝对触球秒，距旧标记超过 0.25 秒先核对逐拍表。遮挡时用 hide 写多组 [相对开始秒,相对结束秒]。整拍不可靠则只写 {"skip":"具体原因"}。
3. 运行 `& $mp -B "$motion\track.py" $video $work $player $model`。程序按锚点插值裁切，在触拍前后各约一秒内每秒采样 30 帧，以 MediaPipe 检测骨架。关键点可见度和存在度至少 0.65，位置需有相邻帧支持。打开 audit-*.jpg，按序号逐行复核。若错跟搭档、左右交换、肢段穿越他人或关键帧被遮挡，调整锚点、隐藏区间或排除后重跑。轨迹丢失不能靠猜测补齐。新跟踪记录会把中断后重新出现、躯干突跳或衣色突变的时刻写入每拍的 identity_checks。核对相应的 CHECK 标记、原图和前后帧，确认人物连续后才在 review.json 的 identity_checked 填入该拍的整数 n。未确认的标记拍将被排除，同时从 edit 和 responses 移除，更新 pairs。旧档案如缺少此字段，仍需按原有操作人工核对，不能声称已执行新检查。

## 教练复核

将结论写入 UTF-8 的 review.json。以下键均在顶层。所有证据来自本场，不要使用示例数据。

- source 与 player.json 相同。confirmed_player 与 player 完全相同。profile 是用户确认的本地球员标识，label 是本场短名称。audit 填本次 tracks.json 文件的 SHA-256 小写十六进制，修改定位后要重新复核。
- checked 为复核通过的整数 n 数组。omit 可按序号解释排除原因。程序还会要求躯干覆盖至少 60%、标记帧可见且中心 5 帧至少 3 帧有效。该条件只筛选画面，不能衡量动作水平。没有合格动作时保留核对记录并说明补拍方法，勿编造个人结论。
- edit 列出要慢放的 [n,标题,提示]，标题不超过 14 字，提示不超过 38 字。优先选清晰、有练习意义的片段。pairs 是同类动作对比，每项为 edit 的两个**零起点下标**，来球与位置要可比，无可比项则写 []。ambience 填原片中一段场馆声的起始秒，后续须有至少半个成片时长的音轨。沿用竖屏慢放的低音量环境声，禁止放慢人声。仅无可用音轨时省略并说明。
- lead 写首要练习。focus 指这次比较的动作类型。responses 填该类已逐拍核实的 [n,对手触拍绝对秒,"上手"或"低手"]。只填能确认回击的人和拍次。无证据时用 []。result_note 说明逐拍对照及必要的不确定性，核对 review.csv、计分依据与原片。区别接球位置和真实落点、对手上手和本方失分、两次触拍间隔和回位时间。
- 可选 ready_at 每项为 [n,重新能向两侧启动的原片秒]。逐帧核对收拍、落脚和重心恢复，记录击球后的第一个稳定准备时刻。必须早于下一次本人击球和本回合结束。看不清或无法明确界定时不填。不能以对手触拍时刻替代。
- evidence 为 [观察主题,原片证据与限制] 列表。看对手击球与第一步、前脚落地和出手、膝髋下沉与恢复、架拍转体、收拍回位。躯干倾斜只报告画面内的投影。模糊的手腕、脚尖和实际转髋角度标为无法判断。不从二维骨架推断力、关节负荷或伤病。需要细节时建议补拍持拍侧或双脚近景。
- practice 列出至多三组 [练习名,本场依据,具体练法,下次复测方法]。尽量让同一人的成功与被动样本互相对照，说明样本量和不同来球的影响。

## 导出与核验

~~~powershell
& $mp -B "$motion\publish.py" $video $session $work $player $review $out
~~~

生成 index.html、motion.mp4、shots-motion.csv、训练计划.md、history.csv。将这五个文件放在一起。仅在同一球员和指标口径已确认时，向命令追加 `--prior 旧档案路径`，且将该文件的 SHA-256 小写值写入 review.json 的 same_player_history。首次只记基线。不要自动搜索或合并同名档案。

报告按本人场区、击球类型分别展示选拍、通过和排除数。通过率只代表能否观察。若远场样本少，只说明具体球，不据此判断整场习惯。成长记录展示各组的对手回击方式、两拍间隔和经手动复核的恢复间隔。仅在同一档案、同类动作和同一已知场区下并排展示上一次记录。旧版 CSV 无场区，作为独立历史行保留。

shots-motion.csv 的准备、架拍、触拍、收拍、回位对应五个固定观察窗口。它们只标明查看时机，不能证明动作阶段已经完成。肩髋线、关节夹角和鞋朝向均为画面投影。腕高为腕部相对同侧肩的像素高度，双踝距离用原片像素记录。各值要求时点附近最近帧有证据、至少三帧可信且变化不过大。看不清的部位留空。不用像素距离或二维角度跨机位评价动作优劣。

查看工作目录的 verification.json。打开网页检查章节跳转、五帧连拍、回击全景、视频颜色与同步对照，试听场馆声。核实动作结论有原片依据，汇报筛选和遮挡数量。仅在本机保留原片、姿态数据、图表、复盘和诊断记录。公开 README 只能另做已模糊所有人脸且数据虚构的示例。
