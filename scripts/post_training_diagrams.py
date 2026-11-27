#!/usr/bin/env python3
"""Create and export the article's drawings through Obsidian Excalidraw.

Requires a running Obsidian instance with the Excalidraw native CLI enabled.
By default a missing drawing is created; an existing drawing is only exported,
so visual edits in Obsidian are preserved. Nothing here runs in the site build.
"""
import argparse
import json
import subprocess
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory
from uuid import uuid4

OUTPUT = Path(__file__).resolve().parents[1] / "public/images/writing/llm-post-training-guide"
WIDTH = 680
INK, MUTED = "#192734", "#516170"
PALETTE = {
    "blue": ("#2c5e88", "#cfe7fa"),  # 数据、概率
    "green": ("#285b3e", "#d5efda"),  # 奖励、优势、损失
    "gray": ("#425365", "#f0f3f6"),  # 背景、固定参照
    "sand": ("#755435", "#ffedce"),  # 分支、约束
}


class Diagram:
    def __init__(self, title, subtitle, height):
        self.height = height
        self.elements = []
        self.ids = {}
        self.text(24, 14, title, 26, INK)
        self.text(24, 49, subtitle, 16)
        self.line([(24, 76), (656, 76)], color="#a4aeb8", weight=1)

    def text(self, x, y, value, size=16, color=MUTED):
        self.elements.append(dict(type="text", x=x, y=y, text=value, fontSize=size,
                                  fontFamily=2, strokeColor=color))

    def shape(self, key, x, y, w, h, value, color, size=18, kind="rectangle"):
        stroke, fill = PALETTE[color]
        self.ids[key] = (x, y, w, h)
        self.elements.append(dict(
            id=key, type=kind, x=x, y=y, width=w, height=h, strokeColor=stroke,
            backgroundColor=fill, fillStyle="solid", strokeWidth=1.35, roughness=0.75,
            roundness={"type": 3, "value": 9} if kind == "rectangle" else None,
            label=dict(text=value, fontSize=size, fontFamily=2,
                       textAlign="center", verticalAlign="middle"),
        ))

    def line(self, points, *, arrow=False, dashed=False, color="#344658", weight=1.45):
        x, y = points[0]
        el = dict(type="arrow" if arrow else "line", x=x, y=y,
                  points=[[px - x, py - y] for px, py in points],
                  strokeColor=color, roughness=0.65, strokeWidth=weight,
                  strokeStyle="dashed" if dashed else "solid", roundness=None)
        if arrow:
            el["endArrowhead"] = "arrow"
        self.elements.append(el)

    def point(self, key, side, offset=0):
        x, y, w, h = self.ids[key]
        return {
            "l": (x - 5, y + h / 2 + offset),
            "r": (x + w + 5, y + h / 2 + offset),
            "t": (x + w / 2 + offset, y - 5),
            "b": (x + w / 2 + offset, y + h + 5),
        }[side]

    def edge(self, start, finish, via=(), **style):
        self.line([self.point(*start), *via, self.point(*finish)], arrow=True, **style)

    def split(self, start, ends, level):
        self.line([start, (start[0], level)])
        self.line([(ends[0][0], level), (ends[-1][0], level)])
        for x, y in ends:
            self.line([(x, level), (x, y)], arrow=True)

    def merge(self, starts, end, level):
        self.line([(starts[0][0], level), (starts[-1][0], level)])
        for x, y in starts:
            self.line([(x, y), (x, level)])
        self.line([(end[0], level), end], arrow=True)


def diagrams():
    d = Diagram("六种后训练方法，三类训练信号", "上方按论文年份定位；下方按数据与更新方式分支。", 392)
    dates = [
        (98, "2022", 51, "InstructGPT"),
        (260, "2023", 243, "DPO"),
        (422, "2024", 367, "DeepSeekMath"),
        (584, "2025", 532, "DAPO / GSPO"),
    ]
    d.line([(24, 106), (656, 106)], arrow=True, color=INK)
    for x, year, label_x, label in dates:
        d.shape("year" + year, x - 36, 88, 72, 36, year, "gray", 16, "ellipse")
        d.text(label_x, 132, label, 16)
    d.shape("sft", 24, 178, 164, 62, "SFT / 示范\n仅监督有效标签", "gray")
    d.shape("dpo", 230, 178, 180, 62, "DPO / 离线偏好\n参考校正成对分差", "blue", 17)
    d.shape("ppo", 24, 274, 164, 69, "PPO / 在线奖励\n价值头 + GAE\n逐 token 裁剪", "green", 17)
    d.shape("grpo", 230, 274, 180, 69, "GRPO / 同题多采\n组内标准化代替价值头\n逐 token 裁剪", "green", 17)
    d.shape("dapo", 462, 242, 194, 50, "DAPO / 保留 token 比值\n筛组、放宽裁剪上界", "green", 16)
    d.shape("gspo", 462, 323, 194, 50, "GSPO / 改用序列比值\n每条回复只裁一次", "green", 17)
    d.edge(("sft", "r"), ("dpo", "l"))
    d.edge(("sft", "b"), ("ppo", "t"))
    d.edge(("ppo", "r"), ("grpo", "l"))
    d.line([d.point("grpo", "r"), (438, 308.5)])
    d.line([(438, 267), (438, 348)])
    d.line([(438, 267), d.point("dapo", "l")], arrow=True)
    d.line([(438, 348), d.point("gspo", "l")], arrow=True)
    d.text(24, 357, "PPO 原论文发表于 2017 年；箭头不表示必经训练顺序。", 16)
    yield "overview", d

    d = Diagram("SFT / 数据对齐与掩码损失", "用示范前缀做 teacher forcing；遮罩只决定哪些目标算损失。", 362)
    steps = [
        ("serialize", 24, "01  编码对话\n套聊天模板与角色标记\n工具返回留在输入", "gray"),
        ("mask", 244, "02  生成标签\n保留回复/CALLS/END\n其余目标设为 −100", "blue"),
        ("shift", 464, "03  右填充并错位\n输入 ids[:-1]\n目标 labels[1:]", "blue"),
    ]
    for key, x, label, color in steps:
        d.shape(key, x, 90, 192, 73, label, color, 17)
    d.edge(("serialize", "r"), ("mask", "l"))
    d.edge(("mask", "r"), ("shift", "l"))
    d.text(24, 189, "错位示例：每个位置预测右边一格（仅列部分位置）", 17, INK)
    cols = (24, 154, 320, 461, 583)
    rows = [
        ("输入位置", "USER", "ASSISTANT", "CALLS", "JSON"),
        ("下一格", "问句", "CALLS", "JSON", "END"),
        ("进入损失", "否", "是", "是", "是"),
    ]
    for i, values in enumerate(rows):
        y = 221 + 28 * i
        d.line([(24, y + 21), (656, y + 21)], color="#a4aeb8", weight=0.8)
        for j, (x, value) in enumerate(zip(cols, values, strict=True)):
            d.text(x, y, value, 16, INK if j == 0 else (PALETTE["green"][0] if i == 2 and j > 1 else MUTED))
    d.shape("loss", 24, 315, 632, 33, "训练损失 = 有效目标的负 log 概率之和 ÷ 有效目标数 ｜ 每步更新策略", "green", 17)
    yield "sft", d

    d = Diagram("DPO / 一对回复，四个序列分数", "同一 prompt 的 chosen / rejected 同时进当前策略与冻结参考；无需在线采样。", 370)
    d.shape("pair", 199, 90, 282, 40, "数据：x、chosen、rejected", "gray")
    d.shape("policy", 24, 173, 280, 63, "当前策略 πθ\n对候选有效 token 的 log 概率求和\n得到 p⁺、p⁻，保留梯度", "blue", 17)
    d.shape("ref", 376, 173, 280, 63, "冻结参考 πref\n算同一对候选的序列 log 概率\n得到 q⁺、q⁻，不传梯度", "gray", 17)
    d.split(d.point("pair", "b"), [d.point(n, "t") for n in ("policy", "ref")], 150)
    d.shape("loss", 95, 281, 490, 51, "margin z = β[(p⁺ − q⁺) − (p⁻ − q⁻)]\n最小化 −log σ(z)，只更新当前策略", "green", 18)
    d.merge([d.point(n, "b") for n in ("policy", "ref")], d.point("loss", "t"), 257)
    d.text(24, 343, "自检：当前策略等于参考时，z = 0、损失为 log 2；margin 上升不等于 chosen 绝对概率上升。", 15, INK)
    yield "dpo", d

    d = Diagram("PPO / 采样、估值、重放", "旧策略采样并缓存整批动作；当前策略在同一批上更新若干次。", 388)
    boxes = [
        ("roll", 31, 91, "01  采样策略 πold\n按分布抽取动作\n缓存旧 logp 与 V", "blue"),
        ("reward", 251, 91, "02  组装奖励\n末 token 加任务分\n各位置减 β·(旧−参考)", "gray"),
        ("gae", 471, 91, "03  逆序 GAE\nδ = r + γVnext − V\nA = δ + γλAnext", "green"),
        ("repeat", 31, 233, "06  刷新下一批\n本批更新完成后\n重采并刷新旧 logp", "gray"),
        ("actor", 251, 233, "05  更新 actor\nρ = exp(当前−旧 logp)\nmin(ρA, clip(ρ)A)", "green"),
        ("critic", 471, 233, "04  固定训练目标\ncritic 回归原始 A + V\nactor 用归一化后的 A", "green"),
    ]
    for key, x, y, value, color in boxes:
        d.shape(key, x, y, 178, 83, value, color, 17)
    d.edge(("roll", "r"), ("reward", "l"))
    d.edge(("reward", "r"), ("gae", "l"))
    d.edge(("gae", "b"), ("critic", "t"))
    d.edge(("critic", "l"), ("actor", "r"))
    d.edge(("actor", "l"), ("repeat", "r"))
    d.edge(("repeat", "t"), ("roll", "b"), dashed=True)
    d.text(253, 194, "重放相同动作，不刷新分母", 16)
    d.line([(24, 341), (656, 341)], color="#a4aeb8", weight=0.8)
    d.text(25, 353, "两种比较：当前 / 旧控制本批更新；旧 / 参考构造对 SFT 的长期约束。", 16, INK)
    yield "ppo", d

    d = Diagram("GRPO / 同一题内比较，再逐 token 更新", "结果监督版：不训 critic；每条回复的有效 token 共用一个优势。", 402)
    d.shape("group", 179, 87, 322, 39, "同一题采 G 条回复；例：G = 3", "gray")
    for key, x, value in [
        ("correct", 24, "调用正确\nR = +1.0 ｜ A ≈ +1.18"),
        ("partial", 246, "参数有误\nR = +0.1 ｜ A ≈ +0.08"),
        ("invalid", 468, "格式无效\nR = −1.0 ｜ A ≈ −1.26"),
    ]:
        d.shape(key, x, 168, 188, 50, value, "blue", 17)
    keys = ("correct", "partial", "invalid")
    d.split(d.point("group", "b"), [d.point(n, "t") for n in keys], 147)
    d.shape("adv", 106, 262, 468, 51, "Aᵢ = (Rᵢ − 同组均值) / (同组标准差 + η)\n本例：均值 ≈ 0.033，标准差 ≈ 0.818", "green", 17)
    d.merge([d.point(n, "b") for n in keys], d.point("adv", "t"), 241)
    d.line([(340, 318), (340, 337)], arrow=True)
    d.shape("loss", 24, 342, 632, 37, "广播 Aᵢ → 逐 token 裁剪 + 参考 KL → 每条先平均 → 再对回复等权平均", "green", 17)
    yield "grpo", d

    d = Diagram("DAPO / 筛组、软长度惩罚与非对称裁剪", "保留组内优势与 token 比值，改的是哪些组入批、哪些 token 更有权重。", 409)
    d.shape("sample", 36, 94, 236, 69, "同题采 G 条并缓存旧 logp\n加上软长度惩罚：R′ = R + P(T)\n预算 100、缓冲 20：90 → −0.5", "blue", 16)
    d.shape("filter", 318, 91, 174, 75, "总奖励\n同分？", "sand", 17, "diamond")
    d.shape("drop", 528, 102, 128, 53, "丢弃同分组\n没到上限就补采", "gray", 16)
    d.edge(("sample", "r"), ("filter", "l"))
    d.edge(("filter", "r"), ("drop", "l"))
    d.text(499, 101, "是", 15)
    d.edge(("drop", "t"), ("sample", "l"), [(592, 84), (14, 84), (14, 128.5)], dashed=True)
    d.shape("keep", 253, 217, 304, 46, "否：保留本组；凑齐后才算组内优势", "blue", 17)
    d.edge(("filter", "b"), ("keep", "t"))
    d.text(22, 219, "补采耗尽还没凑齐\n→ 本轮跳过更新", 16, INK)
    d.shape("clip", 24, 316, 299, 65, "Clip-Higher\n比值上界 1.28，下界 0.80\n正优势方向留更大上浮空间", "green", 17)
    d.shape("loss", 357, 316, 299, 65, "全局 token 平均（无显式参考 KL）\n回复长 4 / 16：权重 20% / 80%\n对比 GRPO：两条各占 50%", "green", 17)
    d.split(d.point("keep", "b"), [d.point(n, "t") for n in ("clip", "loss")], 291)
    yield "dapo", d

    d = Diagram("GSPO / 比值、裁剪和聚合都按回复做", "一条回复一个 Aᵢ、一个序列比值 ωᵢ、一个裁剪判定。", 402)
    d.shape("group", 194, 89, 292, 38, "同题多采；固定轨迹与旧 logp", "gray")
    d.shape("reward", 24, 168, 258, 63, "评分路径\n每条回复得到 Rᵢ\n按同题均值和标准差算 Aᵢ", "green", 17)
    d.shape("ratio", 326, 168, 330, 63, "概率路径：Δᵢₜ = 当前 − 旧 logp\n用 mask 求每条回复的平均 Δ，再取 exp\n形状从 [N, T] 变为 [N]", "blue", 17)
    d.split(d.point("group", "b"), [d.point(n, "t") for n in ("reward", "ratio")], 147)
    d.shape("clip", 104, 278, 472, 54, "每条回复算 min(ωᵢAᵢ, clip(ωᵢ)Aᵢ)，再等权平均\n同一条回复的所有有效 token 共用裁剪结果", "green", 17)
    d.merge([d.point(n, "b") for n in ("reward", "ratio")], d.point("clip", "t"), 253)
    d.line([(24, 353), (656, 353)], color="#a4aeb8", weight=0.8)
    d.text(24, 365, "算例：token 比值 1.5 和 2/3 → 几何平均为 1；序列不越界，单个 token 仍可能越界。", 16, INK)
    yield "gspo", d


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", required=True, help="Obsidian vault name or ID")
    parser.add_argument("--vault-root", required=True, type=Path, help="Absolute path to that vault")
    parser.add_argument("--folder", default="MyWeb-Post-Training-Dense", help="Vault-relative drawing folder")
    parser.add_argument("--only", choices=[name for name, _ in diagrams()])
    args = parser.parse_args()
    vault = args.vault_root.resolve(strict=True)
    folder = Path(args.folder)
    if not args.vault_root.is_absolute() or folder.is_absolute() or ".." in folder.parts or folder == Path("."):
        parser.error("Use an absolute vault root and a nonempty vault-relative drawing folder.")

    def cli(action, **fields):
        cmd = ["obsidian", f"vault={args.vault}", f"obsidian-excalidraw-plugin:{action}"]
        if action in {"create", "export"}:
            fields.update(apiVersion=1, requestId=f"myweb-{uuid4().hex}")
            cmd.append("json=" + json.dumps(fields, ensure_ascii=False, separators=(",", ":")))
        else:
            cmd += [f"{key}={value}" for key, value in fields.items()]
        result = json.loads(subprocess.check_output(cmd, text=True, timeout=45))
        if not result["ok"] or (action in {"create", "export"} and result["persistence"] != "saved"):
            raise RuntimeError(f"{action}: {result.get('error', result['persistence'])}")
        return result["data"]

    status = cli("status")
    if not all(status.get(key) for key in ("nativeCLI", "ready", "converter")):
        parser.error("Obsidian Excalidraw native CLI must be ready.")
    (vault / folder).mkdir(parents=True, exist_ok=True)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="myweb-excalidraw-export-", dir=vault / folder) as temp:
        work = Path(temp).relative_to(vault)
        artifacts = []
        for name, diagram in diagrams():
            if args.only and args.only != name:
                continue
            path = folder / f"{name}.excalidraw"
            if not (vault / path).exists():
                cli("create", path=path.as_posix(), elements=diagram.elements)
            scene = cli("read", path=path.as_posix(), source="disk")
            if scene.get("assetIds"):
                raise RuntimeError(f"{path}: article diagrams must not refer to vault assets")
            artifacts.append((vault / path, OUTPUT / path.name))
            area = dict(x=0, y=0, width=WIDTH, height=diagram.height)
            for theme, suffix in (("light", ""), ("dark", "-dark")):
                out = work / f"{name}{suffix}.svg"
                result = cli("export", path=path.as_posix(), source="disk", out=out.as_posix(),
                             theme=theme, padding=0, area=area)
                if (result["width"], result["height"]) != (WIDTH, diagram.height):
                    raise RuntimeError(f"Unexpected export size for {out.name}")
                artifacts.append((vault / out, OUTPUT / out.name))
            print(f"{name}: exported from Obsidian Excalidraw {status['version']}")
        for source, destination in artifacts:
            copyfile(source, destination)


if __name__ == "__main__":
    main()
