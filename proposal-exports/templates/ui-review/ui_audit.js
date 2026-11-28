// 界面度量：在页面里执行一次，返回容器、文本、操作、布局、内容、字体六类指标。
//
// 用法：由 capture_ui.py 注入为 `(<本文件>)(选择器)`；单独调试时可以
//   app.plugins.plugins['locally-save'] 之外的页面里执行同样的表达式。
//
// 只读取 DOM，不改界面。阈值见 references/interface-review.md 第 6 节。

(selector) => {
	const root = document.querySelector(selector);
	if (!root) return null;

	const visible = el => !!(el.offsetWidth || el.offsetHeight || el.getClientRects().length);
	const rect = root.getBoundingClientRect();
	const text = root.innerText || '';

	// ---- 文本：最长说明的行数、说明条数、重复句
	const lineHeightOf = el => {
		const style = getComputedStyle(el);
		const lineHeight = parseFloat(style.lineHeight);
		if (Number.isFinite(lineHeight)) return lineHeight;
		return parseFloat(style.fontSize) * 1.5;
	};
	const lineCount = el => Math.max(1, Math.round(el.getBoundingClientRect().height / lineHeightOf(el)));
	const paragraphs = [...root.querySelectorAll('p, li, .setting-item-description, .locally-save-hint')]
		.filter(visible)
		.filter(el => (el.innerText || '').trim().length > 0);
	const paragraphLines = paragraphs.map(lineCount);
	const sentences = text.split(/[。！？\n]/).map(item => item.trim()).filter(item => item.length >= 8);
	const duplicates = [...new Set(sentences.filter((item, index) => sentences.indexOf(item) !== index))];

	// ---- 操作：按钮数、主按钮数、单行最多按钮数、无名称的图标按钮
	const buttons = [...root.querySelectorAll('button')].filter(visible);
	const primary = buttons.filter(el => el.classList.contains('mod-cta'));
	const rowButtonCounts = [...root.querySelectorAll('.setting-item, tr, [class*="row"]')]
		.filter(visible)
		.map(el => [...el.querySelectorAll('button')].filter(visible).length);
	const interactive = [...root.querySelectorAll('button, a, [role="button"]')].filter(visible);
	const nameOf = el => (el.getAttribute('aria-label') || el.getAttribute('title')
		|| (el.innerText || '')).trim();
	const ariaLabelMissing = interactive.filter(el => !nameOf(el)).length;

	// ---- 布局：横向溢出、被裁剪的文本块、最小可用行宽
	const overflow = [...root.querySelectorAll('*')].filter(el => {
		if (!visible(el) || el.clientWidth === 0) return false;
		return el.scrollWidth > el.clientWidth + 1;
	});
	const clipped = [...root.querySelectorAll('*')].filter(el => {
		if (!visible(el)) return false;
		const style = getComputedStyle(el);
		return el.scrollHeight > el.clientHeight + 2
			&& (style.overflowY === 'hidden' || style.overflow === 'hidden');
	});

	// ---- 内容：绝对路径、16 位以上十六进制编号
	const absPaths = text.match(/[A-Za-z]:\\[^\s，。；、）)]+/g) || [];
	const homePaths = text.match(/(?:^|\s)\/(?:home|Users)\/[^\s]+/g) || [];
	const hexIds = text.match(/\b[0-9a-f]{16,}\b/gi) || [];

	// ---- 字体：最小字号与字号种类
	const textNodes = [...root.querySelectorAll('*')].filter(el =>
		visible(el) && el.childElementCount === 0 && (el.textContent || '').trim().length > 0);
	const fontSizes = [...new Set(textNodes.map(el => Math.round(parseFloat(getComputedStyle(el).fontSize))))]
		.filter(size => Number.isFinite(size) && size > 0)
		.sort((a, b) => a - b);

	return {
		selector,
		viewport: { width: innerWidth, height: innerHeight },
		container: {
			width: Math.round(rect.width),
			height: Math.round(rect.height),
			top: Math.round(rect.top),
			bottom: Math.round(rect.bottom),
			fitsViewport: rect.bottom <= innerHeight + 1 && rect.right <= innerWidth + 1,
			viewportShare: Math.round((rect.width * rect.height) / (innerWidth * innerHeight) * 100),
		},
		text: {
			length: text.length,
			paragraphs: paragraphs.length,
			longestLines: paragraphLines.length ? Math.max(...paragraphLines) : 0,
			duplicates: duplicates.slice(0, 5),
		},
		actions: {
			buttons: buttons.length,
			primary: primary.length,
			primaryVisible: primary.length === 0 || primary.some(el => {
				const box = el.getBoundingClientRect();
				return box.top < innerHeight && box.bottom > 0;
			}),
			ariaLabelMissing,
			ariaLabelMissing,
			maxButtonsInRow: rowButtonCounts.length ? Math.max(...rowButtonCounts) : 0,
		},
		layout: {
			overflowCount: overflow.length,
			overflowSample: overflow.slice(0, 5).map(el => el.className || el.tagName),
			clippedCount: clipped.length,
			clippedSample: clipped.slice(0, 5).map(el => el.className || el.tagName),
		},
		content: {
			absolutePaths: absPaths.length + homePaths.length,
			pathSample: [...absPaths, ...homePaths].slice(0, 3),
			hexIds: hexIds.length,
			hexSample: [...new Set(hexIds)].slice(0, 3),
		},
		font: {
			min: fontSizes.length ? fontSizes[0] : 0,
			count: fontSizes.length,
			sizes: fontSizes,
		},
	};
}
