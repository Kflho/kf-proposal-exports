#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按界面清单截图并度量：读 screens.json，逐屏打开、截图、跑 ui_audit.js、写报告。

用法：
    copy <kf-proposal>/templates/ui-review/* dev/ui-review/2026-01-04/
    python dev/ui-review/2026-01-04/capture_ui.py --tag before
    python dev/ui-review/2026-01-04/capture_ui.py --tag after --compare before/report.json

前置：目标应用带 --remote-debugging-port=9222 启动；脚本通过 kf-personal-service
的 scripts/ui/cdp.py 连接。目录约定与闸门见 references/interface-review.md。

退出码：0 通过；1 有闸门违规；2 参数或连接错误。
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent

# 闸门：键是 ui_audit.js 返回的字段路径，值是判据说明
GATES = {
	"text.longestLines": (lambda value: value <= 2, "最长说明不超过两行"),
	"actions.primary": (lambda value: value <= 1, "每屏最多一个主按钮"),
	"actions.primaryVisible": (lambda value: value is not False, "主按钮在视口内"),
	"actions.ariaLabelMissing": (lambda value: value == 0, "图标按钮都有名称"),
	"actions.maxButtonsInRow": (lambda value: value <= 2, "每行最多两个按钮"),
	"layout.overflowCount": (lambda value: value == 0, "没有横向溢出"),
	"layout.clippedCount": (lambda value: value == 0, "没有被裁剪的文本块"),
	"content.absolutePaths": (lambda value: value == 0, "正文没有绝对路径"),
	"content.hexIds": (lambda value: value == 0, "正文没有内部编号"),
	"font.min": (lambda value: value >= 11, "最小字号不低于 11px"),
	"font.count": (lambda value: value <= 4, "字号不超过四档"),
}


class WindowGuard:
	"""截图期间隐藏目标窗口，结束后恢复原来的可见性。

	为什么：CDP 截图不需要窗口可见，但打开设置这类动作会创建新窗口，
	窗口一出现就会挡住用户正在用的程序。这里在截图前把主窗口隐藏，
	期间每轮检查一次新出现的设置窗口，结束时只恢复自己隐藏过的窗口。
	不移动窗口、不抢焦点。
	"""

	SW_HIDE = 0
	SW_SHOWNOACTIVATE = 4

	def __init__(self, titles: list[str], settings_prefix: str = "设置", enabled: bool = True):
		self.titles = [title for title in titles if title]
		self.settings_prefix = settings_prefix
		self.enabled = enabled and os.name == "nt"
		self.hidden: list[tuple[int, str]] = []
		self.preexisting: set[int] = set()
		self._user32 = None
		if self.enabled:
			import ctypes
			self._user32 = ctypes.windll.user32

	def _windows(self) -> list[tuple[int, str, bool]]:
		"""当前进程里可见或标题匹配的顶层窗口：句柄、标题、是否可见。"""
		if not self.enabled:
			return []
		import ctypes
		from ctypes import wintypes

		rows: list[tuple[int, str, bool]] = []

		@ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
		def callback(hwnd, _lparam):
			length = self._user32.GetWindowTextLengthW(hwnd)
			buffer = ctypes.create_unicode_buffer(length + 1)
			self._user32.GetWindowTextW(hwnd, buffer, length + 1)
			title = buffer.value
			if title and (title in self.titles or title.startswith(self.settings_prefix)):
				rows.append((int(hwnd), title, bool(self._user32.IsWindowVisible(hwnd))))
			return True

		self._user32.EnumWindows(callback, 0)
		return rows

	def hide_existing(self) -> None:
		"""隐藏主窗口与已经打开的设置窗口；记录原状态，结束时恢复。"""
		for hwnd, title, visible in self._windows():
			if not visible:
				continue
			self._user32.ShowWindow(hwnd, self.SW_HIDE)
			self.hidden.append((hwnd, title))
			self.preexisting.add(hwnd)

	def hide_new(self) -> None:
		"""设置窗口在截图过程中才出现：出现一个隐藏一个，避免闪一下。"""
		known = {hwnd for hwnd, _ in self.hidden}
		for hwnd, title, visible in self._windows():
			if visible and hwnd not in known:
				self._user32.ShowWindow(hwnd, self.SW_HIDE)
				self.hidden.append((hwnd, title))

	def restore(self) -> None:
		"""截图开始时已存在的窗口恢复显示；期间新建的窗口直接关闭，避免结束时弹出。

		用不激活的方式显示已存在的窗口，不抢焦点。
		"""
		for hwnd, _title in self.hidden:
			if hwnd in self.preexisting:
				self._user32.ShowWindow(hwnd, self.SW_SHOWNOACTIVATE)
			else:
				self._user32.PostMessageW(hwnd, 0x0010, 0, 0)   # WM_CLOSE
		self.hidden = []
		self.preexisting = set()



def find_service() -> Path:
	"""找 kf-personal-service：环境变量、两个 harness 目录，按顺序取第一个存在的。"""
	env = os.environ.get("KF_PERSONAL_SERVICE", "")
	candidates = [Path(env)] if env else []
	candidates += [
		Path.home() / ".dsh" / "skills" / "kf-personal-service",
		Path.home() / ".agents" / "skills" / "kf-personal-service",
	]
	for base in candidates:
		if (base / "scripts" / "ui" / "cdp.py").is_file():
			return base
	raise SystemExit("[capture] 找不到 kf-personal-service；用 --service 指定目录")


def load_cdp(service: Path):
	spec = importlib.util.spec_from_file_location("kf_cdp", service / "scripts" / "ui" / "cdp.py")
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)
	return module


def pick_target(cdp, screen: dict, port: int) -> dict:
	"""按 target 片段选页面：先比 url，再比标题；空 target 取第一个页面。"""
	part = screen.get("target", "")
	targets = [item for item in cdp.fetch_targets(port) if item.get("type") == "page"]
	if not part:
		return cdp.pick_target(targets, "")
	for item in targets:
		if part in (item.get("url") or "") or part in (item.get("title") or ""):
			return item
	raise SystemExit(f"[capture] 没有 url 或标题含 {part!r} 的页面；先跑 cdp.py list")


def value_of(data: dict, path: str):
	"""取 a.b.c 形式的字段；缺字段返回 None。"""
	current = data
	for key in path.split("."):
		if not isinstance(current, dict) or key not in current:
			return None
		current = current[key]
	return current


def run_screen(cdp, screen: dict, out_dir: Path, audit_source: str, port: int,
		viewport: tuple[int, int] | None = None) -> dict:
	target = pick_target(cdp, screen, port)
	with cdp.Session(target["webSocketDebuggerUrl"], timeout=30) as session:
		if viewport:
			session.call("Emulation.setDeviceMetricsOverride", {
				"width": viewport[0], "height": viewport[1],
				"deviceScaleFactor": 1, "mobile": False,
			})
		try:
			if screen.get("prepare"):
				session.evaluate(screen["prepare"])
				time.sleep(0.3)
			if screen.get("open"):
				session.evaluate(screen["open"])
			wait = float(screen.get("wait", 15))
			data, clip = cdp.capture(session, screen["select"], int(screen.get("pad", 16)), False, wait)
			image = out_dir / f"{screen['name']}.png"
			image.write_bytes(data)
			audit = session.evaluate(f"({audit_source})({json.dumps(screen['select'])})")
			close = screen.get("close") or (
				"document.querySelectorAll('.modal-container .modal-header-button')"
				".forEach(button => button.click())"
			)
			session.evaluate(close)
			time.sleep(0.3)
		finally:
			if viewport:
				session.call("Emulation.clearDeviceMetricsOverride")
	return {
		"name": screen["name"],
		"image": str(image),
		"clip": {"width": round(clip["width"]), "height": round(clip["height"])},
		"audit": audit,
		"allow": screen.get("allow", []),
	}


def violations_of(result: dict) -> list[str]:
	"""按 GATES 检查一屏，返回违规说明；screens.json 的 allow 可以放过指定字段。"""
	allow = set(result.get("allow", []))
	problems = []
	audit = result.get("audit") or {}
	for path, (check, label) in GATES.items():
		if path in allow:
			continue
		value = value_of(audit, path)
		if value is None:
			continue
		if not check(value):
			problems.append(f"{path}={value}（{label}）")
	return problems


def markdown(results: list[dict], compare: dict | None) -> str:
	"""生成 report.md：一行一个界面，违规列在最后。"""
	rows = ["| 界面 | 宽 | 文本字数 | 最长说明行 | 按钮 | 主按钮 | 行内按钮 | 溢出 | 裁剪 | 路径 | 编号 | 最小字号 | 违规 |",
		"| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
	for item in results:
		audit = item.get("audit") or {}
		container = audit.get("container", {})
		text = audit.get("text", {})
		actions = audit.get("actions", {})
		layout = audit.get("layout", {})
		content = audit.get("content", {})
		font = audit.get("font", {})
		problems = violations_of(item)
		rows.append(
			f"| {item['name']} | {container.get('width', 0)} | {text.get('length', 0)} | "
			f"{text.get('longestLines', 0)} | {actions.get('buttons', 0)} | {actions.get('primary', 0)} | "
			f"{actions.get('maxButtonsInRow', 0)} | {layout.get('overflowCount', 0)} | "
			f"{layout.get('clippedCount', 0)} | {content.get('absolutePaths', 0)} | "
			f"{content.get('hexIds', 0)} | {font.get('min', 0)} | {'；'.join(problems) or 'ok'} |"
		)
	lines = ["# 界面审查报告", "", "## 度量", "", *rows, ""]
	if compare:
		lines += ["## 与上一轮对比", "", "| 界面 | 项 | 上一轮 | 本轮 |", "| --- | --- | --- | --- |"]
		before = {item["name"]: item.get("audit") or {} for item in compare.get("screens", [])}
		for item in results:
			old = before.get(item["name"])
			if not old:
				continue
			for path in ("container.width", "text.length", "text.longestLines",
					"actions.buttons", "actions.primary", "layout.overflowCount",
					"content.absolutePaths", "content.hexIds", "font.min"):
				old_value = value_of(old, path)
				new_value = value_of(item.get("audit") or {}, path)
				if old_value != new_value:
					lines.append(f"| {item['name']} | {path} | {old_value} | {new_value} |")
		lines.append("")
	return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
	parser = argparse.ArgumentParser(description="按界面清单截图并度量")
	parser.add_argument("--screens", default=str(HERE / "screens.json"))
	parser.add_argument("--out", default=str(HERE))
	parser.add_argument("--tag", default="run", help="这一轮的目录名，如 before / after")
	parser.add_argument("--audit", default=str(HERE / "ui_audit.js"))
	parser.add_argument("--service", default="")
	parser.add_argument("--port", type=int, default=9222)
	parser.add_argument("--compare", default="", help="上一轮的 report.json，用于生成对比表")
	parser.add_argument("--viewport", default="",
		help="截图视口，例如 1280x900；不给就用窗口实际大小")
	parser.add_argument("--no-hide", action="store_true",
		help="不隐藏目标窗口；默认隐藏并在结束后恢复，避免挡住用户正在用的程序")
	args = parser.parse_args(argv)

	viewport = None
	if args.viewport:
		width, _, height = args.viewport.partition("x")
		viewport = (int(width), int(height))
	screens = json.loads(Path(args.screens).read_text(encoding="utf-8-sig"))
	service = Path(args.service) if args.service else find_service()
	cdp = load_cdp(service)
	audit_source = Path(args.audit).read_text(encoding="utf-8")
	out_dir = Path(args.out) / args.tag
	out_dir.mkdir(parents=True, exist_ok=True)

	# 隐藏目标窗口：CDP 截图不需要窗口可见；设置窗口出现后立即隐藏
	guard = None
	if not args.no_hide:
		main_page = cdp.pick_target(cdp.fetch_targets(args.port), "app://obsidian.md")
		guard = WindowGuard([main_page.get("title", "")])
		guard.hide_existing()

	results = []
	try:
		for screen in screens:
			if screen.get("setup"):
				target = cdp.pick_target(cdp.fetch_targets(args.port), "app://obsidian.md")
				with cdp.Session(target["webSocketDebuggerUrl"], timeout=30) as session:
					session.evaluate(screen["setup"])
				# 设置窗口在这 1 秒里出现；每 50ms 检查一次并立即隐藏，避免停在用户屏幕上
				deadline = time.time() + 1.0
				while time.time() < deadline:
					if guard:
						guard.hide_new()
					time.sleep(0.05)
			try:
				result = run_screen(cdp, screen, out_dir, audit_source, args.port, viewport)
			except Exception as error:  # noqa: BLE001 - 一屏失败不影响其它屏
				print(f"[capture] {screen['name']} 失败：{error}", file=sys.stderr)
				continue
			results.append(result)
			problems = violations_of(result)
			print(f"{screen['name']:<20} {'ok' if not problems else '；'.join(problems)}")
	finally:
		if guard:
			guard.restore()

	report = {"tag": args.tag, "generated": time.strftime("%Y-%m-%dT%H:%M:%S"), "screens": results}
	report_json = out_dir / "report.json"
	report_json.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
	compare = json.loads(Path(args.compare).read_text(encoding="utf-8-sig")) if args.compare else None
	(out_dir / "report.md").write_text(markdown(results, compare), encoding="utf-8")

	failed = [item for item in results if violations_of(item)]
	print(f"\n{len(results)} 个界面，{len(failed)} 个有闸门违规；报告：{report_json}")
	return 1 if failed else 0


if __name__ == "__main__":
	raise SystemExit(main())
