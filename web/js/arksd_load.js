// File dropdown with thumbnails for the ArkSD Load nodes.
//
// The official combo dropdown builds its thumbnail URL from the file name only
// (frontend 1.59.11, WidgetSelect), so any file outside the input/ root gets a
// 404 thumbnail. This extension replaces the dropdown with one that serves
// thumbnails through /arksd/load/view, which carries the folder, and adds a
// folder picker button next to `location`.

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

function buildDropdown(node, config, combo, getItems) {
	const menu = el("div", {
		className: "arksd-load-menu",
		style: {
			position: "fixed",
			zIndex: "10000",
			display: "none",
			flexDirection: "column",
			maxHeight: "60vh",
			overflowY: "auto",
			background: "#1e1e1e",
			border: "1px solid #444",
			borderRadius: "4px",
			minWidth: "260px",
		},
	});
	document.body.append(menu);

	function close() {
		menu.style.display = "none";
	}

	function render() {
		const location = widgetValue(node, "location", "");
		const items = getItems();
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
				},
				onmouseenter: (e) => (e.currentTarget.style.background = "#2a3f5f"),
				onmouseleave: (e) => (e.currentTarget.style.background = "transparent"),
				onclick: () => {
					combo.value = item;
					combo.callback?.(item);
					close();
					app.graph?.setDirtyCanvas(true, true);
				},
			});
			if (config.kind === "audio") {
				row.append(el("span", { style: { width: "48px", textAlign: "center" } }, "♪"));
			} else {
				row.append(el("img", {
					src: viewUrl(location, item),
					loading: "lazy",
					style: { width: "48px", height: "48px", objectFit: "contain", background: "#000", flex: "0 0 auto" },
				}));
			}
			row.append(el("span", { style: { fontSize: "12px", wordBreak: "break-all" } }, item));
			menu.append(row);
		}
	}

	function open() {
		render();
		const rect = app.canvas.canvas.getBoundingClientRect();
		menu.style.left = `${rect.left + 20}px`;
		menu.style.top = `${rect.top + 20}px`;
		menu.style.display = "flex";
	}

	// Close when clicking outside.
	document.addEventListener("pointerdown", (e) => {
		if (menu.style.display !== "none" && !menu.contains(e.target)) close();
	});

	return { open, close };
}

function buildPreview(node, config, combo) {
	const box = el("div", {
		style: { display: "flex", justifyContent: "center", padding: "4px", width: "100%" },
	});

	function render() {
		const location = widgetValue(node, "location", "");
		const value = combo.value;
		box.replaceChildren();
		if (!value) return;
		const url = viewUrl(location, value);
		if (config.kind === "image") {
			box.append(el("img", { src: url, style: { maxWidth: "100%", maxHeight: "256px", objectFit: "contain" } }));
		} else if (config.kind === "audio") {
			box.append(el("audio", { src: url, controls: "", style: { width: "100%" } }));
		} else {
			box.append(el("video", { src: url, controls: "", muted: "", style: { maxWidth: "100%", maxHeight: "256px" } }));
		}
	}

	return { box, render };
}

function attach(node, config) {
	const combo = node.widgets?.find((w) => w.name === config.combo);
	if (!combo) return;

	const items = [];
	combo.options.values = items;

	let requestId = 0;

	async function refresh() {
		const id = ++requestId;
		const location = widgetValue(node, "location", "");
		const recursive = widgetValue(node, "recursive", true);
		const maxDepth = widgetValue(node, "max_depth", 3);
		let next = null;
		try {
			const payload = await fetchJson("/arksd/load/list", {
				kind: config.kind,
				location,
				recursive: recursive ? 1 : 0,
				max_depth: maxDepth,
			});
			next = payload.items || [];
		} catch (error) {
			console.warn(`[ArkSD] load list failed: ${error.message}`);
		}
		if (id !== requestId || next === null) return;
		items.length = 0;
		items.push(...next);
		if (!items.includes(combo.value)) {
			combo.value = items[0] ?? "";
		}
		combo.callback?.(combo.value);
		preview.render();
		app.graph?.setDirtyCanvas(true, true);
	}

	const dropdown = buildDropdown(node, config, combo, () => items);
	const preview = buildPreview(node, config, combo);

	// Replace the combo's dropdown with ours.
	combo.onClick = (options) => {
		options?.e?.preventDefault?.();
		dropdown.open();
	};

	// Folder picker button next to `location`.
	const pickButton = node.addWidget("button", "pick folder", null, async () => {
		try {
			const payload = await fetchJson("/arksd/load/pick");
			if (payload.path) {
				const locationWidget = node.widgets?.find((w) => w.name === "location");
				if (locationWidget) locationWidget.value = payload.path;
				refresh();
			}
		} catch (error) {
			console.warn(`[ArkSD] folder pick failed: ${error.message}`);
		}
	});
	pickButton.serialize = false;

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

	node.addDOMWidget("arksd_load_preview", "div", preview.box, { serialize: false });

	refresh();
	requestAnimationFrame(() => refresh());
}

app.registerExtension({
	name: "arksd.load",
	async beforeRegisterNodeDef(nodeType, nodeData) {
		const config = NODES[nodeData.name];
		if (!config) return;
		// The official audio widget only injects its `audioUI` player for the
		// built-in LoadAudio / SaveAudio / PreviewAudio classes. Our audio node
		// needs the same input, or the upload widget crashes on a missing
		// `audioUI` widget. It must sit before the `upload` button the official
		// extension adds, because inputs are built in key order and the upload
		// widget looks up `audioUI` when it is constructed.
		if (nodeData.name === "ArkSD_LoadAudio") {
			const required = nodeData.input.required;
			required.audioUI = ["AUDIO_UI", {}];
			const ordered = {};
			for (const [key, value] of Object.entries(required)) {
				if (key === "upload") ordered.audioUI = required.audioUI;
				ordered[key] = value;
			}
			for (const key of Object.keys(required)) delete required[key];
			Object.assign(required, ordered);
		}
		const original = nodeType.prototype.onNodeCreated;
		nodeType.prototype.onNodeCreated = function () {
			const result = original?.apply(this, arguments);
			attach(this, config);
			return result;
		};
	},
});
