import * as pdfjsLib from "/static/vendor/pdfjs/build/pdf.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc = "/static/vendor/pdfjs/build/pdf.worker.mjs";

const RENDER_WIDTH_PX = 850;
const BOX_TYPES = new Set([
    "text", "text_edit", "image", "signature", "rect", "circle", "highlight", "underline", "strikethrough", "link",
]);

const state = {
    publicId: null,
    pages: [], // { pageIndex, scale, widthPt, heightPt, wrapEl, overlayEl, elements: [] }
    spansByPage: {},
    activeTool: "select",
    styleColor: "#111111",
    nextElId: 1,
    selected: null, // { pageIndex, elId }
    pendingImages: [], // File/Blob objects, uploaded on save, referenced by index
};

function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
    return match ? decodeURIComponent(match[2]) : null;
}

async function api(method, url, { json, formData } = {}) {
    const headers = {};
    const csrfToken = getCookie("csrftoken");
    if (csrfToken && !["GET", "HEAD"].includes(method)) headers["X-CSRFToken"] = csrfToken;
    let body;
    if (json !== undefined) {
        headers["Content-Type"] = "application/json";
        body = JSON.stringify(json);
    } else if (formData) {
        body = formData;
    }
    const response = await fetch(url, { method, headers, body, credentials: "same-origin" });
    const contentType = response.headers.get("Content-Type") || "";
    const data = contentType.includes("application/json") ? await response.json() : null;
    if (!response.ok) {
        throw new Error((data && (data.detail || JSON.stringify(data))) || `Request failed (${response.status})`);
    }
    return data;
}

function fontFamilyFor(span) {
    const name = (span.font || "").toLowerCase();
    let family = "Arial, Helvetica, sans-serif";
    if (name.includes("times") || name.includes("georgia") || name.includes("serif")) {
        family = "Georgia, 'Times New Roman', serif";
    } else if (name.includes("courier") || name.includes("mono")) {
        family = "'Courier New', monospace";
    }
    return family;
}

/* ---------------- Upload & page rendering ---------------- */

async function handlePdfFile(file) {
    const errorArea = document.getElementById("editor-error");
    errorArea.hidden = true;
    try {
        const job = await api("POST", "/api/jobs", { json: { tool_slug: "pdf-editor", options: {} } });
        state.publicId = job.public_id;

        const uploadForm = new FormData();
        uploadForm.append("file", file);
        await api("POST", `/api/jobs/${state.publicId}/files`, { formData: uploadForm });

        const arrayBuffer = await file.arrayBuffer();
        const pdfDoc = await pdfjsLib.getDocument({
            data: arrayBuffer,
            cMapUrl: "/static/vendor/pdfjs/web/cmaps/",
            cMapPacked: true,
            standardFontDataUrl: "/static/vendor/pdfjs/web/standard_fonts/",
        }).promise;

        const spanData = await api("GET", `/api/jobs/${state.publicId}/pdf-text-spans`);
        spanData.pages.forEach((p) => { state.spansByPage[p.page_index] = p.spans; });

        document.getElementById("editor-upload").hidden = true;
        document.getElementById("editor-workspace").hidden = false;

        const container = document.getElementById("pages-container");
        container.innerHTML = "";
        for (let i = 1; i <= pdfDoc.numPages; i++) {
            await renderPage(pdfDoc, i, container);
        }
    } catch (err) {
        errorArea.textContent = err.message;
        errorArea.hidden = false;
    }
}

async function renderPage(pdfDoc, pageNumber, container) {
    const page = await pdfDoc.getPage(pageNumber);
    const unscaledViewport = page.getViewport({ scale: 1 });
    const scale = RENDER_WIDTH_PX / unscaledViewport.width;
    const viewport = page.getViewport({ scale });

    const wrapEl = document.createElement("div");
    wrapEl.className = "page-wrap";
    wrapEl.style.width = `${viewport.width}px`;
    wrapEl.style.height = `${viewport.height}px`;

    const canvas = document.createElement("canvas");
    canvas.width = viewport.width;
    canvas.height = viewport.height;
    wrapEl.appendChild(canvas);

    const overlayEl = document.createElement("div");
    overlayEl.className = "page-overlay";
    wrapEl.appendChild(overlayEl);

    container.appendChild(wrapEl);

    await page.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;

    const pageIndex = pageNumber - 1;
    const pageState = {
        pageIndex,
        scale,
        widthPt: unscaledViewport.width,
        heightPt: unscaledViewport.height,
        wrapEl,
        overlayEl,
        elements: [],
    };
    state.pages.push(pageState);
    wireOverlayEvents(pageState);
}

/* ---------------- Coordinate helpers ---------------- */

function clientToOverlayPx(pageState, clientX, clientY) {
    const rect = pageState.overlayEl.getBoundingClientRect();
    return { x: clientX - rect.left, y: clientY - rect.top };
}

function pxToPt(pageState, px) { return px / pageState.scale; }
function ptToPx(pageState, pt) { return pt * pageState.scale; }

function findSpanAt(pageIndex, xPt, yPt) {
    const spans = state.spansByPage[pageIndex] || [];
    for (const s of spans) {
        const [x0, y0, x1, y1] = s.bbox;
        if (xPt >= x0 && xPt <= x1 && yPt >= y0 && yPt <= y1 && s.text.trim() !== "") return s;
    }
    return null;
}

/* ---------------- Element creation ---------------- */

function addElement(pageState, el) {
    el.id = state.nextElId++;
    pageState.elements.push(el);
    renderElementDom(pageState, el);
    selectElement(pageState.pageIndex, el.id);
    return el;
}

function renderElementDom(pageState, el) {
    if (el.type === "draw") return renderDrawDom(pageState, el);
    if (el.type === "line") return renderLineDom(pageState, el);

    const domEl = document.createElement("div");
    domEl.className = `ov-el ov-el--${el.type}`;
    domEl.dataset.elId = el.id;
    positionBox(pageState, el, domEl);

    if (el.type === "text" || el.type === "text_edit") {
        domEl.contentEditable = "true";
        domEl.spellcheck = false;
        domEl.textContent = el.text || "";
        domEl.style.fontSize = `${ptToPx(pageState, el.font_size)}px`;
        domEl.style.color = el.color;
        domEl.style.fontWeight = el.bold ? "700" : "400";
        domEl.style.fontStyle = el.italic ? "italic" : "normal";
        domEl.style.fontFamily = el.type === "text_edit" ? fontFamilyFor({ font: el.original_font }) : "Arial, Helvetica, sans-serif";
        domEl.addEventListener("input", () => { el.text = domEl.textContent; });
        domEl.addEventListener("mousedown", (e) => e.stopPropagation());
    } else if (el.type === "image" || el.type === "signature") {
        const img = document.createElement("img");
        img.src = el._previewUrl;
        img.draggable = false;
        domEl.appendChild(img);
    } else if (el.type === "rect") {
        domEl.style.border = `${el.stroke_width}px solid ${el.stroke}`;
        if (el.fill) domEl.style.background = el.fill;
    } else if (el.type === "circle") {
        domEl.style.border = `${el.stroke_width}px solid ${el.stroke}`;
        domEl.style.borderRadius = "50%";
        if (el.fill) domEl.style.background = el.fill;
    } else if (el.type === "highlight") {
        domEl.style.background = el.color || "#fff176";
        domEl.style.opacity = "0.45";
    } else if (el.type === "underline") {
        domEl.style.borderBottom = `2px solid ${el.stroke || "#111"}`;
    } else if (el.type === "strikethrough") {
        domEl.style.borderTop = `2px solid ${el.stroke || "#111"}`;
        domEl.style.marginTop = "50%";
    } else if (el.type === "link") {
        domEl.style.border = "1px dashed #4f46e5";
        domEl.title = el.url || "";
    }

    const moveHandle = document.createElement("span");
    moveHandle.className = "ov-handle ov-handle--move";
    domEl.appendChild(moveHandle);

    const resizeHandle = document.createElement("span");
    resizeHandle.className = "ov-handle ov-handle--resize";
    domEl.appendChild(resizeHandle);

    pageState.overlayEl.appendChild(domEl);
    el._domEl = domEl;

    moveHandle.addEventListener("mousedown", (e) => startDrag(e, pageState, el, "move"));
    resizeHandle.addEventListener("mousedown", (e) => startDrag(e, pageState, el, "resize"));
    domEl.addEventListener("click", (e) => { e.stopPropagation(); selectElement(pageState.pageIndex, el.id); });
}

function positionBox(pageState, el, domEl) {
    domEl.style.left = `${ptToPx(pageState, el.x)}px`;
    domEl.style.top = `${ptToPx(pageState, el.y)}px`;
    domEl.style.width = `${ptToPx(pageState, el.w)}px`;
    domEl.style.height = `${ptToPx(pageState, el.h)}px`;
}

function renderLineDom(pageState, el) {
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.classList.add("ov-el", "ov-el--line-svg");
    svg.dataset.elId = el.id;
    const line = document.createElementNS(svgNS, "line");
    const update = () => {
        svg.style.left = "0px"; svg.style.top = "0px";
        svg.setAttribute("width", pageState.wrapEl.clientWidth);
        svg.setAttribute("height", pageState.wrapEl.clientHeight);
        line.setAttribute("x1", ptToPx(pageState, el.x1));
        line.setAttribute("y1", ptToPx(pageState, el.y1));
        line.setAttribute("x2", ptToPx(pageState, el.x2));
        line.setAttribute("y2", ptToPx(pageState, el.y2));
        line.setAttribute("stroke", el.stroke || "#111");
        line.setAttribute("stroke-width", el.stroke_width || 2);
    };
    update();
    svg.appendChild(line);
    svg.addEventListener("click", (e) => { e.stopPropagation(); selectElement(pageState.pageIndex, el.id); });
    pageState.overlayEl.appendChild(svg);
    el._domEl = svg;
}

function renderDrawDom(pageState, el) {
    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.classList.add("ov-el", "ov-el--draw-svg");
    svg.dataset.elId = el.id;
    svg.setAttribute("width", pageState.wrapEl.clientWidth);
    svg.setAttribute("height", pageState.wrapEl.clientHeight);
    const poly = document.createElementNS(svgNS, "polyline");
    poly.setAttribute("points", el.points.map((p) => `${ptToPx(pageState, p.x)},${ptToPx(pageState, p.y)}`).join(" "));
    poly.setAttribute("fill", "none");
    poly.setAttribute("stroke", el.stroke || "#111");
    poly.setAttribute("stroke-width", el.stroke_width || 2);
    poly.setAttribute("stroke-linecap", "round");
    poly.setAttribute("stroke-linejoin", "round");
    svg.appendChild(poly);
    svg.addEventListener("click", (e) => { e.stopPropagation(); selectElement(pageState.pageIndex, el.id); });
    pageState.overlayEl.appendChild(svg);
    el._domEl = svg;
}

/* ---------------- Selection & deletion ---------------- */

function selectElement(pageIndex, elId) {
    clearSelectionVisual();
    state.selected = { pageIndex, elId };
    const el = findElement(pageIndex, elId);
    if (el && el._domEl) el._domEl.classList.add("ov-el--selected");
}

function clearSelectionVisual() {
    document.querySelectorAll(".ov-el--selected").forEach((n) => n.classList.remove("ov-el--selected"));
}

function findElement(pageIndex, elId) {
    const pageState = state.pages.find((p) => p.pageIndex === pageIndex);
    return pageState && pageState.elements.find((e) => e.id === elId);
}

function deleteSelected() {
    if (!state.selected) return;
    const pageState = state.pages.find((p) => p.pageIndex === state.selected.pageIndex);
    const idx = pageState.elements.findIndex((e) => e.id === state.selected.elId);
    if (idx === -1) return;
    const [el] = pageState.elements.splice(idx, 1);
    el._domEl?.remove();
    state.selected = null;
}

/* ---------------- Drag / resize for box elements ---------------- */

function startDrag(e, pageState, el, mode) {
    e.preventDefault();
    e.stopPropagation();
    selectElement(pageState.pageIndex, el.id);
    const startClient = { x: e.clientX, y: e.clientY };
    const startBox = { x: el.x, y: el.y, w: el.w, h: el.h };

    function onMove(ev) {
        const dxPt = pxToPt(pageState, ev.clientX - startClient.x);
        const dyPt = pxToPt(pageState, ev.clientY - startClient.y);
        if (mode === "move") {
            el.x = startBox.x + dxPt;
            el.y = startBox.y + dyPt;
        } else {
            el.w = Math.max(0.05, startBox.w + dxPt);
            el.h = Math.max(0.05, startBox.h + dyPt);
        }
        positionBox(pageState, el, el._domEl);
        if (el.type === "text" || el.type === "text_edit") {
            // keep font size visually consistent with pixel scale, unaffected by box resize
        }
    }
    function onUp() {
        window.removeEventListener("mousemove", onMove);
        window.removeEventListener("mouseup", onUp);
    }
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
}

/* ---------------- Overlay click / drag-to-create gestures ---------------- */

function wireOverlayEvents(pageState) {
    let dragStart = null;
    let previewEl = null;
    let freehandPoints = null;

    pageState.overlayEl.addEventListener("mousedown", (e) => {
        if (e.target !== pageState.overlayEl) return; // let element handles manage their own drags
        const { x, y } = clientToOverlayPx(pageState, e.clientX, e.clientY);

        if (state.activeTool === "draw") {
            freehandPoints = [{ x: pxToPt(pageState, x), y: pxToPt(pageState, y) }];
            return;
        }
        if (["rect", "circle", "line", "highlight", "underline", "strikethrough", "link"].includes(state.activeTool)) {
            dragStart = { x, y };
            return;
        }
    });

    pageState.overlayEl.addEventListener("mousemove", (e) => {
        const { x, y } = clientToOverlayPx(pageState, e.clientX, e.clientY);
        if (freehandPoints) {
            freehandPoints.push({ x: pxToPt(pageState, x), y: pxToPt(pageState, y) });
        } else if (dragStart) {
            if (previewEl) previewEl.remove();
            previewEl = document.createElement("div");
            previewEl.className = "ov-preview";
            const left = Math.min(dragStart.x, x), top = Math.min(dragStart.y, y);
            previewEl.style.left = `${left}px`;
            previewEl.style.top = `${top}px`;
            previewEl.style.width = `${Math.abs(x - dragStart.x)}px`;
            previewEl.style.height = `${Math.abs(y - dragStart.y)}px`;
            pageState.overlayEl.appendChild(previewEl);
        }
    });

    pageState.overlayEl.addEventListener("mouseup", (e) => {
        const { x, y } = clientToOverlayPx(pageState, e.clientX, e.clientY);

        if (freehandPoints) {
            if (freehandPoints.length > 1) {
                addElement(pageState, {
                    type: "draw", page_index: pageState.pageIndex,
                    points: freehandPoints, stroke: state.styleColor, stroke_width: 2.5,
                });
            }
            freehandPoints = null;
            return;
        }

        if (dragStart) {
            if (previewEl) { previewEl.remove(); previewEl = null; }
            const left = Math.min(dragStart.x, x), top = Math.min(dragStart.y, y);
            const w = Math.abs(x - dragStart.x), h = Math.abs(y - dragStart.y);
            const box = {
                x: pxToPt(pageState, left), y: pxToPt(pageState, top),
                w: pxToPt(pageState, Math.max(w, 4)), h: pxToPt(pageState, Math.max(h, 4)),
            };
            const tool = state.activeTool;
            dragStart = null;

            if (tool === "line") {
                addElement(pageState, {
                    type: "line", page_index: pageState.pageIndex,
                    x1: box.x, y1: box.y, x2: box.x + box.w, y2: box.y + box.h,
                    stroke: state.styleColor, stroke_width: 2.5,
                });
            } else if (tool === "rect" || tool === "circle") {
                addElement(pageState, { type: tool, page_index: pageState.pageIndex, ...box, stroke: state.styleColor, stroke_width: 1.5, fill: null });
            } else if (tool === "highlight") {
                addElement(pageState, { type: "highlight", page_index: pageState.pageIndex, ...box, color: "#fff176" });
            } else if (tool === "underline" || tool === "strikethrough") {
                addElement(pageState, { type: tool, page_index: pageState.pageIndex, ...box, stroke: state.styleColor });
            } else if (tool === "link") {
                promptForUrl().then((url) => {
                    if (url) addElement(pageState, { type: "link", page_index: pageState.pageIndex, ...box, url });
                });
            }
            setActiveTool("select");
            return;
        }

        // Plain click with no drag: place-on-click tools, or click-to-edit existing text.
        if (state.activeTool === "text") {
            addElement(pageState, {
                type: "text", page_index: pageState.pageIndex,
                x: pxToPt(pageState, x), y: pxToPt(pageState, y), w: pxToPt(pageState, 160), h: pxToPt(pageState, 28),
                text: "New text", font_size: 14, color: state.styleColor, bold: false, italic: false,
            });
            setActiveTool("select");
        } else if (state.activeTool === "image" || state.activeTool === "signature") {
            const clickPt = { x: pxToPt(pageState, x), y: pxToPt(pageState, y) };
            if (state.activeTool === "image") {
                pickImageFile().then((file) => file && placeImageElement(pageState, clickPt, file, "image"));
            } else {
                openSignaturePad().then((blob) => blob && placeImageElement(pageState, clickPt, blob, "signature"));
            }
            setActiveTool("select");
        } else if (state.activeTool === "select") {
            const span = findSpanAt(pageState.pageIndex, pxToPt(pageState, x), pxToPt(pageState, y));
            if (span) {
                const [x0, y0, x1, y1] = span.bbox;
                addElement(pageState, {
                    type: "text_edit", page_index: pageState.pageIndex,
                    x: x0, y: y0, w: x1 - x0, h: y1 - y0,
                    text: span.text, font_size: span.size, color: span.color,
                    bold: span.bold, italic: span.italic, original_font: span.font,
                    origin_x: span.origin[0], origin_y: span.origin[1],
                });
            } else {
                state.selected = null;
                clearSelectionVisual();
            }
        }
    });
}

function placeImageElement(pageState, clickPt, blob, type) {
    const imageIndex = state.pendingImages.length;
    state.pendingImages.push(blob);
    const previewUrl = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
        const wPt = pxToPt(pageState, 160);
        const hPt = wPt * (img.height / img.width);
        addElement(pageState, {
            type, page_index: pageState.pageIndex,
            x: clickPt.x, y: clickPt.y, w: wPt, h: hPt,
            image_index: imageIndex, _previewUrl: previewUrl,
        });
    };
    img.src = previewUrl;
}

function pickImageFile() {
    return new Promise((resolve) => {
        const input = document.createElement("input");
        input.type = "file";
        input.accept = "image/png,image/jpeg,image/webp";
        input.onchange = () => resolve(input.files[0] || null);
        input.click();
    });
}

function promptForUrl() {
    return new Promise((resolve) => {
        const modal = document.getElementById("link-modal");
        const input = document.getElementById("link-url-input");
        input.value = "https://";
        modal.hidden = false;
        function cleanup(result) {
            modal.hidden = true;
            document.getElementById("link-confirm-btn").removeEventListener("click", onConfirm);
            document.getElementById("link-cancel-btn").removeEventListener("click", onCancel);
            resolve(result);
        }
        function onConfirm() { cleanup(input.value.trim() || null); }
        function onCancel() { cleanup(null); }
        document.getElementById("link-confirm-btn").addEventListener("click", onConfirm);
        document.getElementById("link-cancel-btn").addEventListener("click", onCancel);
    });
}

/* ---------------- Signature pad ---------------- */

function openSignaturePad() {
    return new Promise((resolve) => {
        const modal = document.getElementById("signature-modal");
        const canvas = document.getElementById("signature-pad");
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.lineWidth = 2.5;
        ctx.lineCap = "round";
        ctx.strokeStyle = "#111";
        modal.hidden = false;

        let drawing = false;
        function pos(e) {
            const r = canvas.getBoundingClientRect();
            return { x: e.clientX - r.left, y: e.clientY - r.top };
        }
        function down(e) { drawing = true; const p = pos(e); ctx.beginPath(); ctx.moveTo(p.x, p.y); }
        function move(e) { if (!drawing) return; const p = pos(e); ctx.lineTo(p.x, p.y); ctx.stroke(); }
        function up() { drawing = false; }
        canvas.addEventListener("mousedown", down);
        canvas.addEventListener("mousemove", move);
        window.addEventListener("mouseup", up);

        function cleanup(result) {
            modal.hidden = true;
            canvas.removeEventListener("mousedown", down);
            canvas.removeEventListener("mousemove", move);
            window.removeEventListener("mouseup", up);
            document.getElementById("signature-use-btn").removeEventListener("click", onUse);
            document.getElementById("signature-cancel-btn").removeEventListener("click", onCancel);
            document.getElementById("signature-clear-btn").removeEventListener("click", onClear);
            resolve(result);
        }
        function onClear() { ctx.clearRect(0, 0, canvas.width, canvas.height); }
        function onCancel() { cleanup(null); }
        function onUse() { canvas.toBlob((blob) => cleanup(blob), "image/png"); }
        document.getElementById("signature-use-btn").addEventListener("click", onUse);
        document.getElementById("signature-cancel-btn").addEventListener("click", onCancel);
        document.getElementById("signature-clear-btn").addEventListener("click", onClear);
    });
}

/* ---------------- Toolbar ---------------- */

function setActiveTool(tool) {
    state.activeTool = tool;
    document.querySelectorAll(".tool-btn[data-tool]").forEach((btn) => {
        btn.classList.toggle("active", btn.dataset.tool === tool);
    });
}

/* ---------------- Save ---------------- */

async function saveEditedPdf() {
    const progressArea = document.getElementById("editor-progress");
    const progressStatus = document.getElementById("editor-progress-status");
    const errorArea = document.getElementById("editor-error");
    const resultArea = document.getElementById("editor-result");
    errorArea.hidden = true;
    resultArea.hidden = true;
    progressArea.hidden = false;
    progressStatus.textContent = "Uploading assets…";

    try {
        for (const blob of state.pendingImages) {
            const form = new FormData();
            form.append("file", blob, blob.name || "asset.png");
            await api("POST", `/api/jobs/${state.publicId}/files`, { formData: form });
        }

        const pages = state.pages.map((p) => ({
            page_index: p.pageIndex,
            elements: p.elements.map((el) => {
                const { _domEl, _previewUrl, ...clean } = el;
                return clean;
            }),
        }));

        progressStatus.textContent = "Processing…";
        await api("POST", `/api/jobs/${state.publicId}/start`, { json: { options: { pages } } });
        await pollUntilDone();
    } catch (err) {
        progressArea.hidden = true;
        errorArea.textContent = err.message;
        errorArea.hidden = false;
    }
}

async function pollUntilDone() {
    const progressFill = document.getElementById("editor-progress-fill");
    const progressStatus = document.getElementById("editor-progress-status");
    const resultArea = document.getElementById("editor-result");
    const resultFiles = document.getElementById("editor-result-files");

    for (let i = 0; i < 60; i++) {
        await new Promise((r) => setTimeout(r, 1200));
        const job = await api("GET", `/api/jobs/${state.publicId}`);
        progressFill.style.width = `${job.progress_percent}%`;
        progressStatus.textContent = `Status: ${job.status}`;
        if (job.status === "completed") {
            const result = await api("GET", `/api/jobs/${state.publicId}/result`);
            document.getElementById("editor-progress").hidden = true;
            resultFiles.innerHTML = "";
            result.files.forEach((f) => {
                const li = document.createElement("li");
                const a = document.createElement("a");
                a.href = f.download_url;
                a.textContent = `Download ${f.filename}`;
                li.appendChild(a);
                resultFiles.appendChild(li);
            });
            resultArea.hidden = false;
            return;
        }
        if (job.status === "failed" || job.status === "cancelled") {
            throw new Error(job.error_message || `Job ${job.status}`);
        }
    }
    throw new Error("Timed out waiting for the job to finish.");
}

/* ---------------- Init ---------------- */

document.addEventListener("DOMContentLoaded", () => {
    const app = document.getElementById("editor-app");
    if (!app) return;

    const fileInput = document.getElementById("pdf-input");
    const dropZone = document.getElementById("drop-zone");
    fileInput.addEventListener("change", () => { if (fileInput.files[0]) handlePdfFile(fileInput.files[0]); });
    ["dragenter", "dragover"].forEach((evt) => dropZone.addEventListener(evt, (e) => { e.preventDefault(); dropZone.classList.add("dragover"); }));
    ["dragleave", "drop"].forEach((evt) => dropZone.addEventListener(evt, (e) => { e.preventDefault(); dropZone.classList.remove("dragover"); }));
    dropZone.addEventListener("drop", (e) => { const f = e.dataTransfer.files[0]; if (f) handlePdfFile(f); });

    document.querySelectorAll(".tool-btn[data-tool]").forEach((btn) => {
        btn.addEventListener("click", () => setActiveTool(btn.dataset.tool));
    });
    document.getElementById("style-color").addEventListener("input", (e) => { state.styleColor = e.target.value; });
    document.getElementById("delete-selected-btn").addEventListener("click", deleteSelected);
    document.getElementById("save-btn").addEventListener("click", saveEditedPdf);

    document.addEventListener("keydown", (e) => {
        if ((e.key === "Delete" || e.key === "Backspace") && state.selected) {
            const active = document.activeElement;
            if (active && active.isContentEditable) return; // don't delete while typing
            deleteSelected();
        }
    });
});
