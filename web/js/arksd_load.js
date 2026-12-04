// File picker with thumbnails for the ArkSD Load nodes.
//
// The official combo dropdown builds its thumbnail URL from the file name only
// (frontend 1.59.11, WidgetSelect), so any file outside the input/ root gets a
// 404 thumbnail. It also replaces the combo with a Vue component, so the canvas
// click handler cannot be hooked. This extension renders its own picker that
// serves thumbnails through /arksd/load/view, which carries the folder, and
// adds a folder picker button next to `location`.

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

function buildPicker(node, config, combo) {
	const container = el("div", {
		style: { display: "flex", flexDirection: "column", gap: "4px", padding: "4px", width: "100%" },
	});

	const select = el("select", { style: { width: "100%", padding: "2px" } });
	const preview = el("div", { style: { display: "flex", justifyContent: "center", minHeight: "8px" } });
	const status = el("div", { style: { fontSize: "11px", color: "#aaa", minHeight: "14px" } });

	container.append(select, preview, status);

	let items = [];

	function renderPreview() {
		const location = widgetValue(node, "location", "");
		const value = combo.value;
		preview.replaceChildren();
		if (!value) return;
		const url = viewUrl(location, value);
		if (config.kind === "image") {
			preview.append(el("img", { src: url, style: { maxWidth: "100%", maxHeight: "256px", objectFit: "contain" } }));
		} else if (config.kind === "audio") {
			preview.append(el("audio", { src: url, controls: "", style: { width: "100%" } }));
		} else {
			preview.append(el("video", { src: url, controls: "", muted: "", style: { maxWidth: "100%", maxHeight: "256px" } }));
		}
	}

	function renderOptions() {
		const location = widgetValue(node, "location", "");
		select.replaceChildren();
		if (!items.length) {
			select.append(el("option", { value: "" }, "— no files —"));
			renderPreview();
			return;
		}
		for (const item of items) {
			select.append(el("option", { value: item }, item));
		}
		select.value = combo.value;
		renderPreview();
	}

	select.addEventListener("change", () => {
		combo.value = select.value;
		combo.callback?.(select.value);
		renderPreview();
		app.graph?.setDirtyCanvas(true, true);
	});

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
		renderOptions();
		app.graph?.setDirtyCanvas(true, true);
	}

	// Folder picker button.
	const pickButton = el("button", {
		style: { padding: "2px 6px" },
		onclick: async () => {
			try {
				const payload = await fetchJson("/arksd/load/pick");
				if (payload.path) {
					const locationWidget = node.widgets?.find((w) => w.name === "location");
					if (locationWidget) locationWidget.value = payload.path;
					refresh();
				}
			} catch (error) {
				status.textContent = `Pick failed: ${error.message}`;
				status.style.color = "#a66";
			}
		},
	}, "pick folder");
	container.append(pickButton);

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
	return container;
}

function attach(node, config) {
	const combo = node.widgets?.find((w) => w.name === config.combo);
	if (!combo) return;
	// The picker owns the selection; hide the plain combo so only one control shows.
	combo.hidden = true;
	node.addDOMWidget("arksd_load_picker", "div", buildPicker(node, config, combo), { serialize: false });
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
});
