# -*- coding: utf-8 -*-
"""回归矩阵：用户逐条指出的说法必须能被规则或词表抓到。

来源：2026-12 obsidian-note-tidy 与 obsidian-locally-save 的文字复查。
每加一条，都是当时漏掉、后来改进规则或词表的证据；删条目等于允许它复发。
"""
from __future__ import annotations

import pathlib
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import readability_check as rc  # noqa: E402
import text_consistency as tc  # noqa: E402

CONFIG = {"allow": [], "glossary": ""}

EXAMPLES = [
    "刚粘进来的那一段由它收拾。",
    "三件事各认各的开关。",
    "只看一眼\"粘在哪儿\"。",
    "纯图片仍然走文件列表那条路。",
    "这次粘贴被别人抢走了。",
    "记下\"刚往这篇笔记里粘了东西\"。",
    "两条规矩只在 Windows 上成立。",
    "为什么要分开：它们属于两个功能。",
    "总寿命到点就丢掉。",
    "粘贴后观望几秒。",
    "这一段被当成聊天记录排版了。",
    "名字不撞、同时转成目标格式。",
    "先把那一层缩进剥掉。",
    "重复执行不会越缩越深。",
    "文件留在库里就是孤儿附件。",
    "编辑器安静多久就把这笔丢掉。",
    "候选落在图片区间内。",
    "复制图片就是这个毛病。",
    "用户报的\"最后一句话没有缩进\"。",
    "只认笔记里的嵌入图片。",
    "这些程序贴得进去。",
    "不能让包的 base 无条件压过本机记录。",
    "这就是另一台电脑此刻的完整样子。",
    "npm test 在那里跑。",
    "笔记、完整备份都进不来。",
    "删除就过去了。",
    "照\"送到的点\"判会把文件删掉。",
    "怎么倒推：把路径换回它带的版本。",
    "更新包只能往前走。",
    "包自带旧 base 不顶掉它。",
    "接收按方向分。",
    "npm run build 打完还会同步。",
    "每文件各取一半。",
    "它默认会导包。",
    "这三步过了就能用。",
    "整库永远不进 git。",
    "谁来合：三方合并会出冲突标记。",
    "两条都小，接 git 之前做掉。",
    "处理残局：先 --abort。",
    "为什么用每 30 秒看远程仓库脏不脏的节拍。",
    "远程仓库脏了。",
    "补法很小。",
    "对端应用完就站到新基准上了。",
    "这一条一条链就闭合了。",
    "两台机器同时操作也不会撞车。",
    "两边的包撞在一起了。",
    "有三项它是真在干。",
    "副本真被别人写、没有任何防线。",
    "真正的异常会被淹掉。",
    "落在这个点上。",
]


def caught(text: str) -> bool:
    """注释与文档两种载体都扫描：注释用 --comments，文档用 --docs。"""
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        (root / "src").mkdir()
        (root / "src" / "a.ts").write_text(f"// {text}\n", encoding="utf-8")
        if rc.scan(root, None, CONFIG, comments=True)[0]:
            return True
        (root / "notes.md").write_text(f"# 说明\n\n{text}\n", encoding="utf-8")
        if rc.scan(root, None, CONFIG, comments=True, docs=True)[0]:
            return True
        return bool(tc.scan(root, register="technical"))


def test_user_examples_are_caught() -> None:
    missed = [text for text in EXAMPLES if not caught(text)]
    assert not missed, missed
