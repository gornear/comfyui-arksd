// File picker with thumbnails for the ArkSD Load nodes.
//
// The official combo dropdown builds its thumbnail URL from the file name only
// (frontend 1.59.11, WidgetSelect), so any file outside the input/ root gets a
// 404 thumbnail. It also replaces the combo with a Vue component, so the canvas
// click handler cannot be hooked. This extension renders its own picker: a
// button that opens a list with a thumbnail per row, served through
// /arksd/load/view, plus a folder picker button above `location`.

import { app } from "../../../scripts/app.js";
import { el, fetchJson, widgetValue } from "./arksd_common.js";

// node id -> { kind: the route's content type, combo: the file widget name }
const NODES = {
	ArkSD_LoadImage: { kind: "image", combo: "image" },
	ArkSD_LoadAudio: { kind: "audio", combo: "audio" },
	ArkSD_LoadVideo: { kind: "video", combo: "file" },
};

function viewUrl(location, path) {
	const query = new URLSearchParams({ location, path });
	return `/arksd/load/view?${query}`;
}

// Full-screen viewer for a preview, opened on double click.
function openLightbox(url) {
	const overlay = el("div", {
		style: {
			position: "fixed",
			inset: "0",
			zIndex: "10001",
			display: "flex",
			alignItems: "center",
			justifyContent: "center",
			background: "rgba(0,0,0,0.85)",
			cursor: "zoom-out",
		},
	});
	overlay.append(el("img", { src: url, style: { maxWidth: "95vw", maxHeight: "95vh", objectFit: "contain" } }));
	const close = () => {
		overlay.remove();
		document.removeEventListener("keydown", onKey);
	};
	const onKey = (e) => {
		if (e.key === "Escape") close();
	};
	overlay.addEventListener("click", close);
	document.addEventListener("keydown", onKey);
	document.body.append(overlay);
}

// Extensions the audio node lists that are really video containers.
const VIDEO_EXTENSIONS = new Set(["mp4", "mkv", "mov", "webm", "avi", "m4v"]);

function isVideoFile(name) {
	const dot = name.lastIndexOf(".");
	return dot !== -1 && VIDEO_EXTENSIONS.has(name.slice(dot + 1).toLowerCase());
}

function buildPicker(node, config, combo) {
	const container = el("div", {
		style: { display: "flex", flexDirection: "column", gap: "4px", padding: "4px", width: "100%" },
	});

	const button = el("button", {
		style: {
			width: "100%",
			padding: "4px 6px",
			textAlign: "left",
			overflow: "hidden",
			textOverflow: "ellipsis",
			whiteSpace: "nowrap",
		},
	});
	const preview = el("div", { style: { display: "flex", justifyContent: "center", minHeight: "8px" } });
	const status = el("div", { style: { fontSize: "11px", color: "#aaa", minHeight: "14px" } });

	container.append(button, preview, status);

	// The popup list, appended to the body so it can overflow the node.
	const menu = el("div", {
		style: {
			position: "fixed",
			zIndex: "10000",
			display: "none",
			flexDirection: "column",
			maxHeight: "624px",
			overflowY: "auto",
			background: "#1e1e1e",
			border: "1px solid #444",
			borderRadius: "4px",
			minWidth: "320px",
		},
	});
	document.body.append(menu);

	let items = [];

	function closeMenu() {
		menu.style.display = "none";
	}

	function renderButton() {
		button.textContent = combo.value || "— pick a file —";
	}

	function renderPreview() {
		const location = widgetValue(node, "location", "");
		const value = combo.value;
		preview.replaceChildren();
		if (!value) return;
		const url = viewUrl(location, value);
		const caption = el("div", { style: { fontSize: "11px", color: "#aaa", textAlign: "center", minHeight: "14px" } });
		const wrap = el("div", { style: { display: "flex", flexDirection: "column", alignItems: "center", gap: "2px", width: "100%" } });
		let size = null;

		function setCaption(width, height, size) {
			const parts = [];
			if (width && height) parts.push(`${width}x${height}`);
			if (size != null) parts.push(`(${(size / 1024 / 1024).toFixed(1)}Mb)`);
			caption.textContent = parts.join("");
		}

		if (config.kind === "image") {
			const img = el("img", { src: url, style: { width: "100%", height: "auto", objectFit: "contain", cursor: "zoom-in" } });
			img.addEventListener("load", () => {
				setCaption(img.naturalWidth, img.naturalHeight, size);
				node.setSize?.([node.size[0], node.computeSize()[1]]);
			});
			img.addEventListener("dblclick", () => openLightbox(url));
			wrap.append(img);
		} else if (config.kind === "audio") {
			wrap.append(el("audio", { src: url, controls: "", style: { width: "100%" } }));
		} else {
			const video = el("video", { src: url, controls: "", muted: "", style: { width: "100%", height: "auto" } });
			video.addEventListener("loadedmetadata", () => {
				setCaption(video.videoWidth, video.videoHeight, size);
				node.setSize?.([node.size[0], node.computeSize()[1]]);
			});
			wrap.append(video);
		}
		wrap.append(caption);
		preview.append(wrap);

		// Size comes from a separate request; fill it in when it arrives.
		fetchJson("/arksd/load/stat", { location, path: value })
			.then((payload) => {
				size = payload.size;
				const media = wrap.querySelector("img, video");
				if (media) setCaption(media.naturalWidth || media.videoWidth, media.naturalHeight || media.videoHeight, size);
			})
			.catch(() => {});
	}

	function selectItem(item) {
		combo.value = item;
		combo.callback?.(item);
		renderButton();
		renderPreview();
		closeMenu();
		app.graph?.setDirtyCanvas(true, true);
	}

	function renderMenu() {
		const location = widgetValue(node, "location", "");
		menu.replaceChildren();
		if (!items.length) {
			menu.append(el("div", { style: { padding: "6px", fontSize: "12px", color: "#a66" } }, "No files. Check location."));
			return;
		}
		for (const item of items) {
			const row = el("div", {
				style: {
					display: "flex",
					alignItems: "center",
					gap: "8px",
					padding: "4px 6px",
					cursor: "pointer",
					background: item === combo.value ? "#2a3f5f" : "transparent",
				},
				onmouseenter: (e) => (e.currentTarget.style.background = "#2a3f5f"),
				onmouseleave: (e) => (e.currentTarget.style.background = item === combo.value ? "#2a3f5f" : "transparent"),
				onclick: () => selectItem(item),
			});
			if (config.kind === "audio" && !isVideoFile(item)) {
				row.append(el("span", { style: { width: "96px", textAlign: "center", flex: "0 0 auto", fontSize: "24px" } }, "♪"));
			} else if (config.kind === "video" || isVideoFile(item)) {
				row.append(el("video", {
					src: viewUrl(location, item),
					preload: "metadata",
					muted: "",
					style: { width: "96px", height: "96px", objectFit: "contain", background: "#000", flex: "0 0 auto" },
				}));
			} else {
				row.append(el("img", {
					src: viewUrl(location, item),
					loading: "lazy",
					style: { width: "96px", height: "96px", objectFit: "contain", background: "#000", flex: "0 0 auto" },
				}));
			}
			row.append(el("span", { style: { fontSize: "12px", wordBreak: "break-all" } }, item));
			menu.append(row);
		}
	}

	function openMenu() {
		renderMenu();
		const rect = button.getBoundingClientRect();
		menu.style.left = `${rect.left}px`;
		menu.style.top = `${rect.bottom + 2}px`;
		menu.style.display = "flex";
		// Keep the menu on screen: flip above the button when it would overflow.
		const menuRect = menu.getBoundingClientRect();
		if (menuRect.bottom > window.innerHeight) {
			menu.style.top = `${Math.max(0, rect.top - menuRect.height - 2)}px`;
		}
	}

	button.addEventListener("click", () => {
		if (menu.style.display === "none") openMenu();
		else closeMenu();
	});

	const onPointerDown = (e) => {
		if (menu.style.display !== "none" && !menu.contains(e.target) && e.target !== button) closeMenu();
	};
	// Capture phase: the canvas stops propagation on its own pointerdown, so a
	// bubble-phase listener on document never sees clicks outside the node.
	document.addEventListener("pointerdown", onPointerDown, true);

	let requestId = 0;

	async function refresh() {
		const id = ++requestId;
		const location = widgetValue(node, "location", "");
		const recursive = widgetValue(node, "recursive", true);
		const maxDepth = widgetValue(node, "max_depth", 1);
		let next = null;
		try {
			const payload = await fetchJson("/arksd/load/list", {
				kind: config.kind,
				location,
				recursive: recursive ? 1 : 0,
				max_depth: maxDepth,
			});
			next = payload.items || [];
			status.textContent = next.length ? `${next.length} files` : "No files. Check location.";
			status.style.color = next.length ? "#aaa" : "#a66";
		} catch (error) {
			status.textContent = `List failed: ${error.message}`;
			status.style.color = "#a66";
		}
		if (id !== requestId || next === null) return;
		items = next;
		if (!items.includes(combo.value)) {
			combo.value = items[0] ?? "";
		}
		renderButton();
		renderPreview();
		app.graph?.setDirtyCanvas(true, true);
	}

	// Re-fetch when a listing widget changes.
	for (const name of ["location", "recursive", "max_depth"]) {
		const widget = node.widgets?.find((w) => w.name === name);
		if (!widget) continue;
		const original = widget.callback;
		widget.callback = function (...args) {
			const result = original?.apply(this, args);
			refresh();
			return result;
		};
	}

	refresh();
	requestAnimationFrame(() => refresh());

	return {
		container,
		refresh,
		setStatus(message, isError = false) {
			status.textContent = message;
			status.style.color = isError ? "#a66" : "#aaa";
		},
		// Height of the media area for the current selection, or 0 when none.
		mediaHeight(width) {
			const media = preview.querySelector("img, video");
			if (!media) return 0;
			const w = media.naturalWidth || media.videoWidth;
			const h = media.naturalHeight || media.videoHeight;
			if (!w || !h) return 0;
			return Math.round((width * h) / w);
		},
		destroy() {
			document.removeEventListener("pointerdown", onPointerDown, true);
			menu.remove();
		},
	};
}

function buildFolderButton(node, refresh, setStatus) {
	return el("button", {
		style: { width: "100%", padding: "4px 6px" },
		onclick: async () => {
			try {
				const payload = await fetchJson("/arksd/load/pick", { location: widgetValue(node, "location", "") });
				if (payload.path) {
					const locationWidget = node.widgets?.find((w) => w.name === "location");
					if (locationWidget) locationWidget.value = payload.path;
					refresh();
				}
			} catch (error) {
				setStatus(`Pick failed: ${error.message}`, true);
			}
		},
	}, "pick folder");
}

function attach(node, config) {
	const combo = node.widgets?.find((w) => w.name === config.combo);
	if (!combo) return;
	// The picker owns the selection; hide the plain combo so only one control shows.
	combo.hidden = true;

	const picker = buildPicker(node, config, combo);
	const folderButton = buildFolderButton(node, () => picker.refresh(), (m, e) => picker.setStatus(m, e));

	// Put the folder button above `location`, and the picker below it.
	const locationWidget = node.widgets?.find((w) => w.name === "location");
	const folderWidget = node.addDOMWidget("arksd_load_folder", "div", folderButton, { serialize: false });
	const pickerWidget = node.addDOMWidget("arksd_load_picker", "div", picker.container, { serialize: false });
	// Let the node resize freely; the media area follows the node width.
	pickerWidget.computeLayoutSize = () => ({
		minWidth: 1,
		minHeight: picker.mediaHeight(node.size?.[0] || 300) + 60,
	});

	if (locationWidget) {
		const widgets = node.widgets;
		const folderIndex = widgets.indexOf(folderWidget);
		const locationIndex = widgets.indexOf(locationWidget);
		if (folderIndex !== -1 && locationIndex !== -1 && folderIndex > locationIndex) {
			widgets.splice(folderIndex, 1);
			widgets.splice(locationIndex, 0, folderWidget);
		}
	}

	// The official `r` shortcut refreshes node definitions and combo values, but
	// this picker owns its own file list, so expose refresh for that hook.
	node.arksdLoadRefresh = () => picker.refresh();

	const originalOnRemoved = node.onRemoved;
	node.onRemoved = function () {
		const result = originalOnRemoved?.apply(this, arguments);
		picker.destroy();
		return result;
	};
}

app.registerExtension({
	name: "arksd.load",
	async beforeRegisterNodeDef(nodeType, nodeData) {
		const config = NODES[nodeData.name];
		if (!config) return;
		const original = nodeType.prototype.onNodeCreated;
		nodeType.prototype.onNodeCreated = function () {
			const result = original?.apply(this, arguments);
			attach(this, config);
			return result;
		};
	},
	// The `r` shortcut calls app.refreshComboInNodes(), which only updates
	// combo widget values. Re-fetch the picker lists so the shortcut works here.
	refreshComboInNodes() {
		for (const node of app.graph?.nodes ?? []) {
			if (NODES[node.type]) node.arksdLoadRefresh?.();
		}
	},
});
