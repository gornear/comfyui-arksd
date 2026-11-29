// Paint canvas for the ArkSD Paint node.
//
// Strokes are drawn on a single layer canvas, with a snapshot of the layer
// taken before each stroke so undo can restore it. Coordinates are normalised
// to 0-1 so the display size, the layer resolution and the source image
// resolution never have to agree.
//
// Large images used to be unreadable here: sizing the stage by the source
// aspect ratio let it grow past the node, so only the top-left corner showed.
// The stage now takes its height from the node and caps the canvas inside it.

import { app } from "../../../scripts/app.js";
import { el, setWidgetValue, widgetValue } from "./arksd_common.js";

const { api } = window.comfyAPI?.api ?? {};

const NODE_NAME = "ArkSD_Paint";

// Painting above this edge gets blurry when scaled back up, so crop-sized
// layers keep stroked edges soft but cheap. Masks are for covering things,
// not for precise lines, so 2048 is a good trade.
const MAX_LAYER_EDGE = 2048;

const UNDO_LIMIT = 30;

const TOOL_BRUSH = "brush";
const TOOL_ERASER = "eraser";

const STYLE = {
	root: { display: "flex", flexDirection: "column", gap: "4px", width: "100%", height: "100%", minHeight: "0" },
	toolbar: { display: "flex", gap: "4px", alignItems: "center", flexWrap: "wrap", fontSize: "11px", flex: "0 0 auto" },
	stage: {
		position: "relative",
		display: "flex",
		alignItems: "center",
		justifyContent: "center",
		flex: "1 1 auto",
		minHeight: "0",
		overflow: "hidden",
		background: "#111",
		borderRadius: "4px",
	},
	canvas: {
		position: "absolute",
		inset: "0",
		margin: "auto",
		maxWidth: "100%",
		maxHeight: "100%",
		cursor: "crosshair",
		touchAction: "none",
		zIndex: 1,
	},
	source: {
		position: "absolute",
		inset: "0",
		margin: "auto",
		maxWidth: "100%",
		maxHeight: "100%",
		pointerEvents: "none",
		userSelect: "none",
		zIndex: 0,
	},
	status: { fontSize: "10px", color: "#888", flex: "0 0 auto" },
};

function makeButton(label, onClick) {
	const button = el("button", { type: "button" }, label);
	button.addEventListener("click", onClick);
	return button;
}

/** Layer resolution for a source image: capped on its longest edge. */
function layerSize(image) {
	const width = image.naturalWidth;
	const height = image.naturalHeight;
	const longest = Math.max(width, height);
	if (longest <= MAX_LAYER_EDGE) return { width, height };
	const scale = MAX_LAYER_EDGE / longest;
	return { width: Math.round(width * scale), height: Math.round(height * scale) };
}

export function buildPaint(node) {
	const stage = el("div", { style: STYLE.stage });
	// The source image sits behind the paint layer as a plain <img>. It is
	// decoration only: strokes are read from the layer canvas, so the image
	// never has to be composited into it.
	const sourceEl = el("img", { style: STYLE.source, draggable: "false" });
	const paintCanvas = el("canvas", { style: STYLE.canvas });
	stage.append(sourceEl, paintCanvas);

	const status = el("div", { style: STYLE.status }, "Connect an image to paint.");

	const brushButton = makeButton("Brush", () => setTool(TOOL_BRUSH));
	const eraserButton = makeButton("Eraser", () => setTool(TOOL_ERASER));
	const sizeInput = el("input", { type: "range", min: "1", max: "200", value: "24", style: { width: "72px" } });
	const colorInput = el("input", { type: "color", value: "#ffffff", style: { width: "28px" } });
	const undoButton = makeButton("Undo", () => undo());
	const redoButton = makeButton("Redo", () => redo());
	const clearButton = makeButton("Clear", () => clear());

	const toolbar = el("div", { style: STYLE.toolbar }, [
		brushButton,
		eraserButton,
		sizeInput,
		colorInput,
		undoButton,
		redoButton,
		clearButton,
	]);

	const root = el("div", { style: STYLE.root }, [toolbar, stage, status]);

	const context = paintCanvas.getContext("2d");
	let sourceKey = "";
	let tool = TOOL_BRUSH;
	let drawing = false;
	let activePointer = null;
	let undoStack = [];
	let redoStack = [];
	let dirty = false;
	let boundSerialization = false;
	let watchedWidget = null;
	let sourceImageVersion = 0;

	function setTool(next) {
		tool = next;
		paintCanvas.style.cursor = next === TOOL_ERASER ? "cell" : "crosshair";
	}

	function updateButtons() {
		undoButton.disabled = undoStack.length <= 0;
		redoButton.disabled = redoStack.length <= 0;
	}

	function readCanvas() {
		return paintCanvas.width && paintCanvas.height ? paintCanvas.toDataURL("image/png") : "";
	}

	function restoreImage(source) {
		const snapshotImage = new Image();
		snapshotImage.onload = () => {
			context.clearRect(0, 0, paintCanvas.width, paintCanvas.height);
			context.drawImage(snapshotImage, 0, 0);
		};
		snapshotImage.src = source;
	}

	function pushUndo() {
		undoStack.push(readCanvas());
		if (undoStack.length > UNDO_LIMIT) undoStack.shift();
		redoStack.length = 0;
		dirty = true;
		updateButtons();
	}

	function undo() {
		if (!undoStack.length) return;
		redoStack.push(readCanvas());
		restoreImage(undoStack.pop());
		dirty = true;
		updateButtons();
	}

	function redo() {
		if (!redoStack.length) return;
		undoStack.push(readCanvas());
		restoreImage(redoStack.pop());
		dirty = true;
		updateButtons();
	}

	function clear() {
		if (!paintCanvas.width) return;
		pushUndo();
		context.clearRect(0, 0, paintCanvas.width, paintCanvas.height);
	}

	/** Normalised pointer position, independent of display and layer size. */
	function pointOf(event) {
		const rect = paintCanvas.getBoundingClientRect();
		if (!rect.width || !rect.height) return null;
		return {
			x: (event.clientX - rect.left) / rect.width,
			y: (event.clientY - rect.top) / rect.height,
		};
	}

	/** Brush width in layer pixels, derived from the on-screen slider value. */
	function brushWidth() {
		const rect = paintCanvas.getBoundingClientRect();
		const shown = Number(sizeInput.value) || 1;
		if (!rect.width) return shown;
		// The slider describes on-screen size, so it has to grow when the
		// layer is bigger than the box it is displayed in.
		return (shown / rect.width) * paintCanvas.width;
	}

	function strokeTo(point, from) {
		context.save();
		context.globalCompositeOperation = tool === TOOL_ERASER ? "destination-out" : "source-over";
		context.strokeStyle = colorInput.value;
		context.fillStyle = colorInput.value;
		context.lineWidth = brushWidth();
		context.lineCap = "round";
		context.lineJoin = "round";
		const x = point.x * paintCanvas.width;
		const y = point.y * paintCanvas.height;
		if (from) {
			context.beginPath();
			context.moveTo(from.x * paintCanvas.width, from.y * paintCanvas.height);
			context.lineTo(x, y);
			context.stroke();
		} else {
			context.beginPath();
			context.arc(x, y, context.lineWidth / 2, 0, Math.PI * 2);
			context.fill();
		}
		context.restore();
	}

	let lastPoint = null;

	function onPointerDown(event) {
		if (event.button !== 0 || !paintCanvas.width) return;
		event.preventDefault();
		event.stopPropagation();
		drawing = true;
		activePointer = event.pointerId;
		pushUndo();
		const point = pointOf(event);
		if (!point) return;
		lastPoint = point;
		strokeTo(point, null);
		paintCanvas.setPointerCapture(event.pointerId);
	}

	function onPointerMove(event) {
		if (!drawing || event.pointerId !== activePointer) return;
		event.preventDefault();
		const point = pointOf(event);
		if (!point) return;
		strokeTo(point, lastPoint);
		lastPoint = point;
	}

	function onPointerUp(event) {
		if (!drawing || event.pointerId !== activePointer) return;
		event.preventDefault();
		drawing = false;
		activePointer = null;
		lastPoint = null;
		if (paintCanvas.hasPointerCapture(event.pointerId)) {
			paintCanvas.releasePointerCapture(event.pointerId);
		}
	}

	paintCanvas.addEventListener("pointerdown", onPointerDown);
	paintCanvas.addEventListener("pointermove", onPointerMove);
	paintCanvas.addEventListener("pointerup", onPointerUp);
	paintCanvas.addEventListener("pointercancel", onPointerUp);
	paintCanvas.addEventListener("contextmenu", (event) => event.preventDefault());

	/** Resize the layer when the source image changes. */
	function bindSource(imageUrl) {
		if (!imageUrl || imageUrl === sourceKey) return;
		sourceKey = imageUrl;
		const image = new Image();
		image.crossOrigin = "anonymous";
		image.onload = () => {
			if (sourceKey !== imageUrl) return;
			const size = layerSize(image);
			paintCanvas.width = size.width;
			paintCanvas.height = size.height;
			paintCanvas.style.aspectRatio = `${size.width} / ${size.height}`;
			sourceEl.src = imageUrl;
			sourceEl.style.aspectRatio = `${size.width} / ${size.height}`;
			undoStack.length = 0;
			redoStack.length = 0;
			dirty = false;
			// The saved layer belongs to the previous image, and setting the
			// canvas size above already cleared what was drawn on it.
			setWidgetValue(node, "mask", "");
			updateButtons();
			status.textContent = `${size.width} x ${size.height} layer for a ${image.naturalWidth} x ${image.naturalHeight} image.`;
			restoreLayerFromWidget();
		};
		image.onerror = () => {
			sourceEl.removeAttribute("src");
			status.textContent = "Could not load the connected image.";
		};
		image.src = imageUrl;
	}

	/** Re-draw a previously saved layer on top of the fresh canvas. */
	function restoreLayerFromWidget() {
		const reference = parseLayerRef(widgetValue(node, "mask", ""));
		if (!reference) return;
		const query = new URLSearchParams(reference);
		const restored = new Image();
		restored.crossOrigin = "anonymous";
		restored.onload = () => {
			context.clearRect(0, 0, paintCanvas.width, paintCanvas.height);
			context.drawImage(restored, 0, 0, paintCanvas.width, paintCanvas.height);
		};
		restored.src = api.apiURL(`/view?${query}`);
	}

	async function uploadLayer() {
		const reference = widgetValue(node, "mask", "");
		if (!dirty || !paintCanvas.width) return reference;
		const blob = await new Promise((resolve) => paintCanvas.toBlob(resolve, "image/png"));
		if (!blob) return reference;
		const form = new FormData();
		form.append("image", blob, `painter-${node.id}-${Date.now()}.png`);
		form.append("type", "input");
		const response = await api.fetchApi("/upload/image", { method: "POST", body: form });
		const payload = await response.json();
		if (!payload?.name) throw new Error("paint upload returned no name");
		const next = `${payload.name} [${payload.type ?? "input"}]`;
		setWidgetValue(node, "mask", next);
		dirty = false;
		return next;
	}

	function bindSerialization() {
		if (boundSerialization) return;
		const widget = node.widgets?.find((candidate) => candidate.name === "mask");
		if (!widget) return;
		boundSerialization = true;
		widget.serializeValue = () => uploadLayer();
	}

	function refreshSource() {
		bindSerialization();
		bindSource(resolveInputImageUrl());
		watchSourceWidget();
	}

	/**
	 * Follow the upstream image picker so changing it in LoadImage redraws the
	 * canvas without having to reconnect the link.
	 */
	function watchSourceWidget() {
		unwatchSourceWidget();
		const source = upstreamNode();
		const widget = source?.widgets?.find((candidate) => candidate.name === "image");
		if (!widget) return;
		const previous = widget.callback;
		widget.callback = function () {
			const result = previous?.apply(this, arguments);
			sourceImageVersion += 1;
			refreshSource();
			return result;
		};
		watchedWidget = { widget, previous };
	}

	function unwatchSourceWidget() {
		if (!watchedWidget) return;
		watchedWidget.widget.callback = watchedWidget.previous;
		watchedWidget = null;
	}

	function upstreamNode() {
		const index = node.inputs?.findIndex((input) => input.type === "IMAGE");
		if (index === undefined || index < 0) return null;
		const link = node.inputs[index].link;
		if (link == null) return null;
		const origin = node.graph?.links?.get(link);
		return origin ? node.graph.getNodeById(origin.origin_id) ?? null : null;
	}

	/**
	 * Preview URL for the image on our first IMAGE input. A connected
	 * LoadImage exposes its file through the `image` widget, so reading that
	 * works before anything has been executed; `node.imgs` only appears after
	 * a run, which would leave the canvas blank while the user paints.
	 */
	function resolveInputImageUrl() {
		const source = upstreamNode();
		if (!source) return null;

		const widget = source.widgets?.find((candidate) => candidate.name === "image");
		if (widget?.value) {
			const value = String(widget.value);
			const slash = value.lastIndexOf("/");
			const filename = slash === -1 ? value : value.slice(slash + 1);
			const subfolder = slash === -1 ? "" : value.slice(0, slash);
			const query = new URLSearchParams({ filename, subfolder, type: "input" });
			// A file can be replaced while keeping its name (re-upload), so the
			// URL has to change or bindSource would treat it as the same image.
			query.set("t", String(sourceImageVersion));
			return api.apiURL(`/view?${query}`);
		}
		return source.imgs?.[0]?.src ?? null;
	}

	const originalOnExecuted = node.onExecuted;
	node.onExecuted = function () {
		const result = originalOnExecuted?.apply(this, arguments);
		refreshSource();
		return result;
	};

	const originalOnConfigure = node.onConfigure;
	node.onConfigure = function () {
		const result = originalOnConfigure?.apply(this, arguments);
		setTimeout(refreshSource, 0);
		return result;
	};

	const originalOnConnectionsChange = node.onConnectionsChange;
	node.onConnectionsChange = function () {
		const result = originalOnConnectionsChange?.apply(this, arguments);
		setTimeout(refreshSource, 0);
		return result;
	};

	const originalOnRemoved = node.onRemoved;
	node.onRemoved = function () {
		unwatchSourceWidget();
		const result = originalOnRemoved?.apply(this, arguments);
		return result;
	};

	setTool(TOOL_BRUSH);
	updateButtons();
	setTimeout(refreshSource, 0);

	return { root, refreshSource, uploadLayer };
}

function parseLayerRef(value) {
	const text = String(value ?? "").trim();
	if (!text) return null;
	const match = text.match(/^(.+?)\s*\[([^\]]+)\]$/);
	const name = match ? match[1] : text;
	const type = match ? match[2] : "input";
	const slash = name.lastIndexOf("/");
	const filename = slash === -1 ? name : name.slice(slash + 1);
	const subfolder = slash === -1 ? "" : name.slice(0, slash);
	if (!filename) return null;
	return { filename, subfolder, type };
}

app.registerExtension({
	name: "arksd.paint",
	async beforeRegisterNodeDef(nodeType, nodeData) {
		if (nodeData.name !== NODE_NAME) return;

		const originalCreated = nodeType.prototype.onNodeCreated;
		nodeType.prototype.onNodeCreated = function () {
			const result = originalCreated?.apply(this, arguments);
			const paint = buildPaint(this);
			this.addDOMWidget("arksd_paint", "div", paint.root, {
				serialize: false,
				hideOnZoom: false,
				getMinHeight: () => 260,
			});
			this.arksdPaint = paint;
			return result;
		};
	},
});
