#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""可读性检查：假设读者没参与开发、也不知道脚本是什么，这句话能不能单独读懂。

为什么单列一套：`text_consistency.py` 查的是"AI 腔"（空泛、套话、假对比），
查不出"记录顶部写着「我现在」的编号"这类**依赖上下文才能懂**的写法——
读者不知道窗口长什么样、不知道「我现在」是哪来的，句子在主谓上就断了。

检查对象（都是要给没开发背景的人读的）：
- 用户可见字符串：Notice / 状态栏 / 设置项 / 弹窗 / 命令名 / 菜单项；
- 测试用例名：`check('…')` / `checkTrue('…')` / `test('…')` 的第一个参数
  （下一个人看测试名就知道这条在守什么）；
- Markdown 标题：文档目录里只有一行，指代和方位词在这里最伤。

判据见 `references/text-quality.md`「可读性」。

用法:
    python scripts/readability_check.py --root <项目>
    python scripts/readability_check.py --root <项目> --tests <测试仓>
    python scripts/readability_check.py --root <项目> --json

项目可以在根上放 `readability.json`：
    {"allow": ["留包", "完整副本"], "glossary": "docs/reference_docs/术语表.md"}
`allow` 里的词不再报；`glossary` 里登记过的术语不再报"未解释"。

退出码：0 没有 error；1 有 error；2 参数 / 目录问题。
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

SKIP_DIRS = {'.git', 'node_modules', 'dist', 'build', '__pycache__', '.pytest_cache',
             'dev', 'temp', 'exports', 'models', 'site-packages'}
# 行内代码是引用/示例，不是正文：`守` / `兜底` 这类被禁用的词常写成反引号里的例子
CODE_SPAN = re.compile(r'`[^`\n]*`')
UI_CALL = re.compile(
    r'(new Notice|Notice\(|setText\(|setName\(|setDesc\(|setButtonText\(|setPlaceholder\(|'
    r'setTitle\(|setTooltip\(|addCommand|createEl\(|createDiv\(|\.name:|desc:|label:|text:)'
)
TEST_CALL = re.compile(r'(?:check|checkTrue|test|it|describe)\(\s*[\'"]([^\'"\n]{0,200})[\'"]')
STRING = re.compile(r'([\'"`])([^\'"`\n]{0,300}[\u4e00-\u9fff][^\'"`\n]{0,300})\1')

# 逐条报的规则：(id, 标题, 正则, 级别, 建议)
RULES = [
    ('R1', '指代开头，脱离上下文读不懂',
     r'^\s*(这个|那个|它|它们|其(?!他)|该|此|上面|下面|上一条|下一条|这一条|那一条|这条|那条|'
     r'此处|这里|这边|那边|刚才|之前的|上次的|前述)',
     'error', '写出具体对象：哪台电脑、哪个窗口、哪份包'),
    ('R2', '用方位词指界面位置',
     r'(顶部|上方|下方|左边|右边|这一行|那一行|这一栏|那一栏|这个窗口|那个窗口|'
     r'列表上方|列表顶部|记录顶部|记录里|界面里)',
     'error', '直接说窗口 / 字段的名字，别让读者去找位置'),
    ('R3', '引号里的口语标签当名字用',
     r'["「\'](我现在|这边|那边|这条|那条|刚才|之前的|这个|那个|上次|这次)["」\']',
     'error', '换成具体名称，例如「本机当前的状态编号」'),
    ('R4', '名词化堆叠（…的编号 / …的状态）',
     r'(写着|显示|列着|记着)[^。；\n]{0,24}的(编号|名字|名称|状态|位置|内容|原因)(?=[。；，、]|$)',
     'error', '拆成完整句子：谁、在哪儿、写了什么'),
    ('R19', '疑问代词没有落到对象',
     r'(预览|导出|查看|选择|检查|应用|显示|看|选)[^。；\n]{0,8}(什么|哪些|哪个)(?=[。；，、）]|$)',
     'error', '写出对象：预览本次导出的文件'),
    ('R20', '使令句缺动作',
     r'^(使|让|令)[^。；\n]{0,20}(一致|相同|对齐)(（[^）]*）)?$',
     'error', '写动作与对象：推送本电脑的改动'),
    ('R21', '同一句重复同一对象',
     r'(完整备份|更新包|同步包)[^。；\n]{0,10}(导出|应用|生成|留)[^。；\n]{0,8}\1',
     'error', '删掉重复对象：导出当前库的完整备份'),
    ('R22', '对象连续重复',
     r'(完整备份|更新包|同步包)\1',
     'error', '删掉重复对象：从完整备份恢复'),
    ('R23', '及物动词缺宾语',
     r'(需要|请|可以|应|会|要|才)\s*(修改|调整|选择|设置|应用|导出|导入|检查|删除|恢复|保存|打开|关闭|创建|生成|复制|移动|移除|覆盖|安装|填写|输入|确认|查看|预览|推送|拉取)[。；]?$',
     'error', '补上动作对象：修改这个起点 / 应用这份完整备份'),
    ('R24', '默认句缺主语',
     r'^默认(是|从|到|使用|按)',
     'error', '写出主语：更新包起点默认是…'),
]

# 说明句：不用没有名词的指代，不用「原图不留」这种压缩句
PROSE_RULES = [
    ('R12', '没有名词的指示代词',
     r'((这|那)一段|(这|那)(一)?(条|份|笔|趟)(?![\u4e00-\u9fff])|这个东西|它自己|它们)',
     '写出指代的对象：只排版这一次粘贴的内容'),
    ('R34', 'AI 化的「收」动词（收掉 / 收进 / 收下）',
     r'(?<![回])收(掉|走|下|起来|在一处)|收进(仓库)',
     '换成导入 / 去掉 / 汇总 / 接收；回收站、收窄、收集、收到、接受是标准词'),
    ('R33', '拟人化的识别动词（认得 / 认出 / 认作 / 认祖…）',
     r'(?<![确默承公辨])(认(得|出|作|准|全|祖|人|包|一下|它|这个|最后|第一份|两种|表格|'
     r'指纹|来路|移动|编号|类型)|误认|认的是|自己认|好认)',
     '换成识别 / 依据 / 匹配 / 读取；认为、确认、默认、认可、承认、认定、认证、辨认是标准词'),
    ('R34', 'AI 化的「收」动词（收掉 / 收进 / 收下）',
     r'(?<![回])收(掉|走|下|起来|在一处)|收进(仓库)',
     '换成导入 / 去掉 / 汇总 / 接收；回收站、收窄、收集、收到、接受是标准词'),
    ('R13', '压缩句（只有对象和否定，没有谁做）',
     r'(原图|正文|文件名|链接|内容|数据|设置|选项|图片|消息|签名|计数|控件|仓库文件|'
     r'包|副本|清单|状态|基准|记录|版本)'
     r'((与|和|、)[^。；，]{0,6})?\s*(不留|不删|不动|不改(?!变)|不写|不拆|不覆盖|不保留|'
     r'不落|不带|不进|不认)',
     '补上主语与动作：原图会被删除 / 文件不会被改动'),
    ('R25', '用设问代替说明',
     r'((怎么|如何|为何|为什么|怎样|谁来|哪一[档份步条点])[^。，\n]{0,18}[：:]|'
     r'[^。\n]{0,12}(在哪|跟谁|是谁|是什么|为什么)[^。\n]{0,14}[？?])',
     '直接写做法或原因：算出的结果是…／原因是…'),
    ('R26', '虚假对比（不是…而是…）',
     r'(不是|并非)[^。，\n]{1,24}?[，,]?\s*而是',
     '删掉对比句，直接写实际做法与理由'),
]

# 用户文档里的开发记录（README 专用）：实现细节、测试路径、日期、踩坑史
README_DEV_RULES = [
    ('R15', '把开发记录写进用户文档',
     r'(\bInternal:|\btest/[\w./-]+|\b20\d{2}-\d{1,2}\b|用户(报|要求|实测|反馈)|实测|踩坑|回归|规则登记表|rule registry)',
     '移到 AGENTS.md / CLAUDE.md 或 dev 日志；README 只留用户要做的操作与结果'),
]

# 开发文字（注释 / 用例名）专有的规则；注释里只报 warning
DEV_RULES = [
    ('R8', '压缩成对仗短语',
     r'(在测什么|守在哪|测什么[，、,]|是什么[，、,].{0,12}为什么|怎么用[，、,].{0,12}怎么办)',
     '拆成完整句子：验证什么行为、哪一处出错会让它失败'),
    ('R9', '用前文指代开头',
     r'^\s*(这里|上面|下面)|^\s*(这条|那条|这句|那句|该|此)(?![一-鿿])',
     '写出具体对象，让这一条单独也能读'),
    ('R25', '注释里的设问',
     r'((怎么|如何|为何|为什么|怎样|谁来|哪一[档份步条点])[^。，\n]{0,18}[：:]|'
     r'[^。\n]{0,12}(在哪|跟谁|是谁|是什么)[^。\n]{0,14}？)',
     '改成陈述：算法 / 原因是…'),
    ('R26', '虚假对比（不是…而是…）',
     r'(不是|并非)[^。，\n]{1,24}?[，,]?\s*而是',
     '删掉对比句，直接写实际做法与理由'),
    ('R30', '口语化的流程与状态描述',
     r'(真在干|没有任何防线|补法很小|处理残局|越缩越深|安静多久|这三步过了|就过去了|'
     r'默认会导|按方向分|各取一半|脏不脏|打完|做掉|站到[^。，\n]{0,6}上|'
     r'照[^\s。，\n][^。，\n]{0,7}判|'
     r'落在[^。，\n]{0,6}(区间|状态|版本|基准|包|远程|图片|链路|点))',
     '写成条件与结果：这一步做了 X / 结果会是 Y'),
    ('R27', '把系统行为写成拟人动作（状态自己走 / 包被吞 / 撞在一起）',
     r'(状态|内容|版本|基准|包|副本|记录|清单|索引|缓存|队列)[^。，\n]{0,8}'
     r'(往前走|被吞|吞掉|撞在一起|撞车|顶掉|淹掉|捞回|铺库|砍掉|抢走|自己走)',
     '按对象与动作直说：版本递增 / 被后续包合并 / 发生冲突 / 覆盖'),
    ('R28', '严肃语体里的修辞（明喻 / 夸张）',
     r'(如同一|宛如|犹如|好比|仿佛|无异于|简直是|简直像|像是被|瞬间|前所未有|极大地|无比)',
     '删掉修辞，只写事实与数值：耗时 0.3 秒 / 结果不一致'),
    ('R29', '比喻动词的新组合（动词＋掉 / 过去 / 成）',
     r'(走|吞|顶|淹|捞|砍|掰|抠|摘|拦)(掉|过去|成|回|干净|穿)',
     '换成动作本身：更新 / 合并 / 移除 / 写入 / 完成'),
    ('R12', '注释里的指代（这一段 / 它自己 / 这个东西）',
     r'(这个东西)',
     '写出具体对象：粘贴范围 / 等待记录 / 选区'),
    ('R32', '冒号后面接问句',
     r'[：:][^。；！？\n]{0,20}？',
     '改成陈述：先说结论，再列依据'),
    ('R34', 'AI 化的「收」动词（收掉 / 收进 / 收下）',
     r'(?<![回])收(掉|走|下|起来|在一处)|收进(仓库)',
     '换成导入 / 去掉 / 汇总 / 接收；回收站、收窄、收集、收到、接受是标准词'),
    ('R33', '拟人化的识别动词（认得 / 认出 / 认作 / 认祖…）',
     r'(?<![确默承公辨])(认(得|出|作|准|全|祖|人|包|一下|它|这个|最后|第一份|两种|表格|'
     r'指纹|来路|移动|编号|类型)|误认|认的是|自己认|好认)',
     '换成识别 / 依据 / 匹配 / 读取；认为、确认、默认、认可、承认、认定、认证、辨认是标准词'),
    ('R7', '比喻动词与拟人动作（守 / 兜底 / 收拾 / 观望 / 认 / 贴…）',
     r'(守(着|在|的是|住|了一|得住)|兜底|挂在|长在|吃进|吃掉|塞进|塞到|落进|落到|拽|不炸|崩了|炸了|'
     r'收拾|观望|抢走|抢到|剥掉|剥的|只认|认不出|认得出|看一眼|贴出来|贴得进去|'
     r'抠|掰|摘掉|拦掉|攒|背锅|甩锅|那条路|这条路|'
     r'撞车|吞掉|淹掉|顶掉|踩过|捞回|铺库|搅坏|埋钩子|往前走|砍掉|'
     r'走旁边|走同一套|不走写盘|先落地|落地路径|拼回|拼出|只吃|吃光|吃不到|挂到|撞在一起|撞上|'
     r'铺出来|铺到|跑测试|开跑)',
     '换成动作本身：验证 / 处理 / 等待 / 识别 / 粘贴后 / 失败'),
]

# 只有作者本机才有的上下文：绝对路径、家目录、盘符
CONTEXT_RULES = [
    ('R16', '写本机绝对路径或只有作者才有的上下文',
     r'(?<![A-Za-z0-9])(?:[A-Za-z]:[\\/]|/home/|/Users/|/mnt/|~/|\\\\[^\\\s]+\\[^\\\s]+)',
     '改用仓库内的相对路径；读者没有你机器上的目录'),
]

# 交付文档里写仓库路径：读者手里只有这一份文件，按路径找不到东西
DOC_PATH_RULES = [
    ('R17', '文档里写了仓库内的路径',
     r'(?<![\w/\\])(?:bin|data|dev|src|lib|docs|outputs|inputs|resources)/[A-Za-z0-9_\-./\u4e00-\u9fff]*',
     '写文件名与来源（「《可引用的材料》第二节」），路径只留在 README、AGENTS 与脚本注释里'),
]

# 术语表：不逐条报，按词统计（项目可以登记进 allow / glossary）
ABBREV = ['重导', '留包', '推拉', '收包', '回礼', '落点', '收口', '接链', '白跑',
          '货架', '指纹', '兜底', '接不上', '对不上', '捞回来', '拷', '弄坏', '弄丢',
          '孤儿', '观望', '收拾', '留一笔', '这一趟']
JARGON = ['状态编号', '基准', '世代', '完整副本', '更新包', '差量包', '同步包']

TEXT_EXT = {'.ts', '.tsx', '.md'}

# 这几份文档的职责就是讲目录结构，里面出现路径是正常内容
DOC_PATH_EXEMPT = {'readme.md', 'agents.md', 'claude.md'}

# 跨文件重复段落：去掉空白与标点后比较，短句不参与（表头、引用格式之类会撞车）
DUP_MIN_CHARS = 40


def _paragraph_key(text: str) -> str | None:
    stripped = text.strip()
    if stripped.startswith(('#', '|', '>', '```')):
        return None
    plain = re.sub(r'[\s`*>|]+', '', stripped)
    plain = re.sub(r'^[-+]\s*', '', plain)
    if len(plain) < DUP_MIN_CHARS:
        return None
    return plain


def load_config(root: Path) -> dict:
    file = root / 'readability.json'
    if not file.is_file():
        return {'allow': [], 'glossary': '', 'skip': []}
    try:
        data = json.loads(file.read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError):
        return {'allow': [], 'glossary': '', 'skip': []}
    return {
        'allow': list(data.get('allow') or []),
        'glossary': str(data.get('glossary') or ''),
        'skip': list(data.get('skip') or []),
    }


def glossary_text(root: Path, config: dict) -> str:
    rel = config.get('glossary') or 'docs/reference_docs/术语表.md'
    for path in (root / rel, root / 'docs' / 'reference_docs' / '术语表.md',
                 root / 'bin' / 'reference_docs' / '术语表.md'):
        if path.is_file():
            return path.read_text(encoding='utf-8', errors='replace')
    return ''


def walk(root: Path):
    """剪枝遍历：node_modules / dist / 第三方包目录不进（rglob 会先走进去再过滤，大仓库会卡死）。

    `.venv*` 用前缀判断：克隆来的模型与虚拟环境目录名带版本后缀（`.venv-qwen`），
    照名字逐个列举总会漏，扫进去只会把第三方 README 的警告刷满屏。
    """
    for current, dirs, files in os.walk(root):
        dirs[:] = [name for name in dirs
                   if name not in SKIP_DIRS
                   and not name.startswith('.venv')
                   and name != 'venv']
        for name in sorted(files):
            path = Path(current) / name
            if path.suffix in TEXT_EXT and path.stat().st_size <= 400_000:
                yield path


def ui_strings(path: Path) -> list[tuple[int, str]]:
    out = []
    for number, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
        if not UI_CALL.search(line):
            continue
        for match in STRING.finditer(line):
            out.append((number, match.group(2)))
    return out


def test_names(path: Path) -> list[tuple[int, str]]:
    text = path.read_text(encoding='utf-8', errors='replace')
    out = []
    for match in TEST_CALL.finditer(text):
        line = text[:match.start()].count('\n') + 1
        out.append((line, match.group(1)))
    return out


def headings(path: Path) -> list[tuple[int, str]]:
    out = []
    fenced = False
    for number, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
        if line.strip().startswith('```'):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = re.match(r'^(#{1,6})\s+(.+)$', line)
        if match:
            out.append((number, match.group(2).strip()))
    return out


def _clean_text(text: str) -> str:
    text = re.sub(r'[`*_>#\-|]', '', text)
    return re.sub(r'[\s\W_]+', '', text, flags=re.UNICODE)


def _bigrams(text: str) -> set[str]:
    return {text[index:index + 2] for index in range(len(text) - 1)}


def markdown_sections(path: Path) -> list[tuple[int, str, str]]:
    """(标题行号, 标题, 标题下第一段)；代码块里的 `#` 不算标题。"""
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    out = []
    fenced = False
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('```'):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = re.match(r'^(#{2,6})\s+(.+)$', line)
        if not match:
            continue
        cursor = index + 1
        while cursor < len(lines) and not lines[cursor].strip():
            cursor += 1
        paragraph = []
        while cursor < len(lines):
            body = lines[cursor].strip()
            if not body or body.startswith('#') or body.startswith('```'):
                break
            paragraph.append(body)
            cursor += 1
        if paragraph:
            out.append((index + 1, match.group(2).strip(), ' '.join(paragraph)))
    return out


def _in_code_span(text: str, index: int) -> bool:
    """这个位置是否落在行内代码里（示例日期、命令不算开发记录）。"""
    return text[:index].count('`') % 2 == 1


def markdown_prose(path: Path) -> list[tuple[int, str]]:
    """正文段落（跳过标题、代码块、表格、HTML 注释与空行）。"""
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    out: list[tuple[int, str]] = []
    fenced = False
    in_comment = False
    for number, line in enumerate(lines, 1):
        stripped = line.strip()
        if stripped.startswith('```'):
            fenced = not fenced
            continue
        if fenced:
            continue
        if stripped.startswith('<!--'):
            in_comment = True
        if in_comment:
            if '-->' in stripped:
                in_comment = False
            continue
        if not stripped or stripped.startswith('#') or stripped.startswith('|'):
            continue
        text = re.sub(r'^(?:[-*+>]|\d+\.)\s+', '', stripped)
        if len(text) < 4:
            continue
        out.append((number, text))
    return out


def duplicate_sections(path: Path) -> list[tuple[int, str, str]]:
    """标题与它下面第一段在说同一件事。

    判据只看第一句：第一句里原样包含标题（去掉标点后），或者几乎就是标题的改写。
    正文后面再解释机制、给条件，不算重复。
    """
    out = []
    for line, title, paragraph in markdown_sections(path):
        cjk = len(re.findall(r'[\u4e00-\u9fff]', title))
        if cjk < 3 or cjk / max(1, len(title)) < 0.3:
            continue
        head = _clean_text(title)
        if len(head) < 4:
            continue
        first = re.split(r'[。！？!?；;\n]', paragraph.strip())[0]
        sentence = _clean_text(first)
        if not sentence:
            continue
        if head in sentence:
            out.append((line, title, paragraph))
            continue
        head_grams = _bigrams(head)
        sentence_grams = _bigrams(sentence)
        if not head_grams:
            continue
        shared = len(head_grams & sentence_grams) / len(head_grams)
        if shared >= 0.9 and len(sentence) <= len(head) * 2.5:
            out.append((line, title, paragraph))
    return out


SETTING = re.compile(r"name:\s*'([^'\n]{2,40})'[\s\S]{0,240}?desc:\s*'([^'\n]{2,200})'")


ECHO_FILLER = set('的时一并由本在了是会可把被与和也就都要用到从及或称开时候之间是否')

def _chars(text: str) -> set[str]:
    text = re.sub(r'[A-Za-z0-9]+', '', text)
    return {char for char in text if char not in ECHO_FILLER}


def setting_echoes(path: Path) -> list[tuple[int, str, str]]:
    """设置项：说明只是把名字换了个说法（包含，或字面重合度高且没多出信息）。"""
    text = path.read_text(encoding='utf-8', errors='replace')
    out = []
    for match in SETTING.finditer(text):
        name, desc = match.group(1), match.group(2)
        clean_name = _clean_text(name)
        clean_desc = _clean_text(desc)
        if len(clean_name) < 3:
            continue
        echo = clean_name in clean_desc or clean_desc in clean_name
        if not echo:
            name_grams = _bigrams(clean_name)
            desc_grams = _bigrams(clean_desc)
            if name_grams and len(clean_desc) <= len(clean_name) * 1.8:
                shared = len(name_grams & desc_grams) / len(name_grams)
                echo = shared >= 0.55
        if not echo:
            name_chars = _chars(name)
            desc_chars = _chars(desc)
            if name_chars and desc_chars and len(clean_desc) <= len(clean_name) * 2.2:
                shared = len(name_chars & desc_chars) / len(name_chars | desc_chars)
                echo = shared >= 0.55
        if echo:
            line = text[:match.start()].count('\n') + 1
            out.append((line, name, desc))
    return out


def comment_lines(path: Path) -> list[tuple[int, str]]:
    """`//` 与块注释续行（`* …`）里的中文；去掉注释记号，只用来查开发文字。"""
    out = []
    for number, line in enumerate(path.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
        stripped = line.strip()
        if not (stripped.startswith('//') or stripped.startswith('*') or stripped.startswith('/*')):
            continue
        text = re.sub(r'^(//+|/\*+|\*+)\s*', '', stripped)
        if re.search(r'[\u4e00-\u9fff]', text):
            out.append((number, text))
    return out


def glossary_aliases(root: Path, config: dict) -> dict[str, str]:
    """从项目术语表读出「禁用别名 → 唯一叫法」。"""
    rel = str(config.get('glossary') or '')
    if not rel:
        return {}
    path = root / rel
    if not path.is_file():
        return {}
    aliases: dict[str, str] = {}
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        stripped = line.strip()
        if not stripped.startswith('|'):
            continue
        cells = [cell.strip() for cell in stripped.strip('|').split('|')]
        if len(cells) < 3:
            continue
        canonical = cells[1].strip('*` ')
        banned = cells[2]
        if not canonical or canonical.startswith('---') or canonical.startswith(':') or '保留' in banned:
            continue
        for alias in re.split(r'[、,，]', banned):
            alias = alias.strip('*` ')
            if (len(alias) >= 2 and re.search(r'[\u4e00-\u9fff]', alias)
                    and not alias.startswith('—')):
                aliases[alias] = canonical
    return aliases


def scan(root: Path, tests: Path | None, config: dict,
         comments: bool = False, docs: bool = False) -> tuple[list[dict], dict[str, dict]]:
    findings: list[dict] = []
    terms: dict[str, dict] = {}
    allow = config['allow']
    gloss = glossary_text(root, config)
    aliases = glossary_aliases(root, config)
    glossary_rel = str(config.get('glossary') or '')

    def check(text: str, file: str, line: int, where: str) -> None:
        # 反引号里是引用或示例（规则文档常把被禁用的写法放进 `…` 举例），按代码处理
        probe = CODE_SPAN.sub(' ', text)
        # 注释是开发文字：R1–R4（界面读法）不适用，只查 R7–R9
        if where != '注释':
            for rule_id, title, pattern, severity, advice in RULES:
                match = re.search(pattern, probe)
                if not match or any(word in probe for word in allow):
                    continue
                findings.append({
                    'file': file, 'line': line, 'where': where, 'rule': rule_id,
                    'title': title,
                    'severity': 'warning' if where in {'注释', '文档'} else severity,
                    'text': text[:100],
                    'matched': match.group(0), 'advice': advice,
                })
                break
            for rule_id, title, pattern, advice in PROSE_RULES:
                match = re.search(pattern, probe)
                if not match or any(word in probe for word in allow):
                    continue
                findings.append({
                    'file': file, 'line': line, 'where': where, 'rule': rule_id,
                    'title': title,
                    'severity': 'warning' if where == '文档' else 'error',
                    'text': text[:100], 'matched': match.group(0), 'advice': advice,
                })
                break
            for rule_id, title, pattern, advice in CONTEXT_RULES:
                match = re.search(pattern, probe)
                if not match:
                    continue
                findings.append({
                    'file': file, 'line': line, 'where': where, 'rule': rule_id,
                    'title': title,
                    'severity': 'warning' if where == '文档' else 'error',
                    'text': text[:100], 'matched': match.group(0), 'advice': advice,
                })
                break
            # 仓库文档（README / AGENTS / CLAUDE）说明目录结构，路径是内容本身
            if where == '文档' and Path(file).name.lower() not in DOC_PATH_EXEMPT:
                for rule_id, title, pattern, advice in DOC_PATH_RULES:
                    match = re.search(pattern, probe)
                    if not match:
                        continue
                    findings.append({
                        'file': file, 'line': line, 'where': where, 'rule': rule_id,
                        'title': title, 'severity': 'warning',
                        'text': text[:100], 'matched': match.group(0), 'advice': advice,
                    })
                    break
        # 开发文字：注释只查 R7 / R8（R9 的「这里」在注释里是正常指路）
        for rule_id, title, pattern, advice in DEV_RULES:
            if where == '注释' and rule_id == 'R9':
                continue
            match = re.search(pattern, probe)
            if not match or any(word in probe for word in allow):
                continue
            findings.append({
                'file': file, 'line': line, 'where': where, 'rule': rule_id,
                'title': title,
                'severity': 'warning' if where in {'注释', '文档'} else 'error',
                'text': text[:100], 'matched': match.group(0), 'advice': advice,
            })
            break
        for word in ABBREV + JARGON:
            if word not in probe or word in allow or (gloss and word in gloss):
                continue
            item = terms.setdefault(word, {'word': word, 'count': 0, 'examples': []})
            item['count'] += 1
            if len(item['examples']) < 3:
                item['examples'].append({'file': file, 'line': line, 'text': text[:80]})

    # 跨文件重复段落：同一段文字出现在两份文件里，说明功能没拆开
    seen_paragraphs: dict[str, tuple[str, int]] = {}

    for path in walk(root):
        rel = path.relative_to(root).as_posix()
        if any(rel.startswith(prefix) for prefix in config.get('skip') or []):
            continue
        if path.suffix == '.md':
            for line, text in headings(path):
                check(text, rel, line, '标题')
            for line, title, paragraph in duplicate_sections(path):
                findings.append({
                    'file': rel, 'line': line, 'where': '标题与首段', 'rule': 'R10',
                    'title': '标题与下面第一段在说同一件事',
                    'severity': 'warning',
                    'text': f'{title} / {paragraph[:70]}',
                    'matched': title,
                    'advice': '删掉复述的段落，或把段落改成证据、条件、例外',
                })
            if docs:
                for line, text in markdown_prose(path):
                    check(text, rel, line, '文档')
                    key = _paragraph_key(text)
                    if key is not None:
                        first = seen_paragraphs.get(key)
                        if first is None:
                            seen_paragraphs[key] = (rel, line)
                        elif first[0] != rel:
                            findings.append({
                                'file': rel, 'line': line, 'where': '文档', 'rule': 'R18',
                                'title': '同一段文字出现在两份文件里',
                                'severity': 'warning',
                                'text': text[:100], 'matched': first[0],
                                'advice': '只留一处，另一处引用；两份文件的功能没有拆开',
                            })
                    if path.name.lower() == 'readme.md':
                        for rule_id, title, pattern, advice in README_DEV_RULES:
                            match = re.search(pattern, text)
                            if not match or _in_code_span(text, match.start()):
                                continue
                            findings.append({
                                'file': rel, 'line': line, 'where': 'README', 'rule': rule_id,
                                'title': title, 'severity': 'warning', 'text': text[:100],
                                'matched': match.group(0), 'advice': advice,
                            })
                            break
        else:
            for line, text in ui_strings(path):
                check(text, rel, line, '界面')
            if comments:
                for line, text in comment_lines(path):
                    check(text, rel, line, '注释')
            for line, name, desc in setting_echoes(path):
                if any(word in desc for word in config['allow']):
                    continue
                findings.append({
                    'file': rel, 'line': line, 'where': '设置项', 'rule': 'R11',
                    'title': '设置项的说明只是把名字又说了一遍',
                    'severity': 'error',
                    'text': f'{name} / {desc[:70]}',
                    'matched': name,
                    'advice': '名字已讲清楚就删掉说明；要写就写默认值、影响范围、副作用',
                })
            for match in SETTING.finditer(path.read_text(encoding='utf-8', errors='replace')):
                desc = match.group(2)
                if not desc:
                    continue
                line = path.read_text(encoding='utf-8', errors='replace')[:match.start()].count('\n') + 1
                check(desc, rel, line, '设置说明')
        if aliases and rel != glossary_rel:
            text = path.read_text(encoding='utf-8', errors='replace')
            seen_alias: set[tuple[str, int]] = set()
            for alias, canonical in aliases.items():
                if alias in allow:
                    continue
                for match in re.finditer(re.escape(alias), text):
                    line = text[:match.start()].count('\n') + 1
                    key = (alias, line)
                    if key in seen_alias:
                        continue
                    seen_alias.add(key)
                    findings.append({
                        'file': rel, 'line': line, 'where': '文字', 'rule': 'R14',
                        'title': '用了术语表里的禁用别名', 'severity': 'error',
                        'text': alias, 'matched': alias,
                        'advice': f'改成「{canonical}」',
                    })

    if tests and tests.is_dir():
        for current, dirs, files in os.walk(tests):
            dirs[:] = [name for name in dirs if name not in SKIP_DIRS]
            for name in sorted(files):
                if not name.endswith('.ts'):
                    continue
                path = Path(current) / name
                for line, text in test_names(path):
                    check(text, path.as_posix(), line, '测试名')
    return findings, terms


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', required=True, help='项目根')
    parser.add_argument('--tests', default='', help='测试仓目录（可选，扫测试用例名）')
    parser.add_argument('--comments', action='store_true', help='同时扫 .ts 注释（R7–R9，只报 warning）')
    parser.add_argument('--docs', action='store_true', help='同时扫 Markdown 正文（README / 文档，只报 warning）')
    parser.add_argument('--dump', action='store_true', help='按 文件:行 导出全部界面文字与设置说明（人工抽查用）')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args(argv)

    root = Path(args.root)
    if not root.is_dir():
        print(f'目录不存在：{root}', file=sys.stderr)
        return 2
    tests = Path(args.tests) if args.tests else None
    if tests and not tests.is_dir():
        print(f'测试目录不存在：{tests}', file=sys.stderr)
        return 2

    config = load_config(root)
    if args.dump:
        for path in walk(root):
            if path.suffix != '.ts':
                continue
            rel = path.relative_to(root).as_posix()
            for line, text in ui_strings(path):
                print(f'{rel}:{line}\t{text}')
            for match in SETTING.finditer(path.read_text(encoding='utf-8', errors='replace')):
                if match.group(2):
                    line = path.read_text(encoding='utf-8', errors='replace')[:match.start()].count('\n') + 1
                    print(f'{rel}:{line}\t[{match.group(1)}] {match.group(2)}')
        return 0
    findings, terms = scan(root, tests, config, args.comments, args.docs)
    errors = [item for item in findings if item['severity'] == 'error']
    ranked = sorted(terms.values(), key=lambda item: -item['count'])

    if args.json:
        print(json.dumps({'findings': findings, 'terms': ranked,
                          'errors': len(errors)}, ensure_ascii=False, indent=2))
    else:
        for item in findings:
            mark = 'E' if item['severity'] == 'error' else 'W'
            print(f"{item['file']}:{item['line']} [{mark}] {item['rule']} "
                  f"{item['title']}（{item['where']}）：{item['text']}")
            print(f"    → {item['advice']}")
        if ranked:
            print('\n术语 / 自造词（按出现次数；登记到 readability.json 或术语表后不再报）：')
            for item in ranked[:15]:
                print(f"  {item['word']}：{item['count']} 处，例：{item['examples'][0]['text']}")
        print(f'\n{len(errors)} error / {len(findings) - len(errors)} warning'
              '（判据：references/text-quality.md「可读性」）')
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
