import * as pdfjsLib from "/static/vendor/pdfjs/build/pdf.mjs";

pdfjsLib.GlobalWorkerOptions.workerSrc = "/static/vendor/pdfjs/build/pdf.worker.mjs";

const THUMB_WIDTH_PX = 140;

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

// state.files[fileIndex] and its uploads happen in the same order, so
// fileIndex here always matches the server-side JobFile.order_index the
// backend groups input_paths by.
const state = {
    files: [],
    pages: [], // { id, fileIndex, pageIndex, thumbDataUrl, label }
    nextTileId: 1,
    draggingId: null,
};

document.addEventListener("DOMContentLoaded", () => {
    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("file-input");
    const grid = document.getElementById("merge-grid");
    const emptyHint = document.getElementById("merge-empty-hint");
    const startBtn = document.getElementById("start-btn");
    const progressArea = document.getElementById("progress-area");
    const progressFill = document.getElementById("progress-fill");
    const progressStatus = document.getElementById("progress-status");
    const errorArea = document.getElementById("error-area");
    const resultArea = document.getElementById("result-area");
    const resultFiles = document.getElementById("result-files");

    let pollTimer = null;

    async function addFile(file) {
        const fileIndex = state.files.length;
        state.files.push(file);

        const arrayBuffer = await file.arrayBuffer();
        const pdfDoc = await pdfjsLib.getDocument({ data: arrayBuffer }).promise;

        for (let i = 0; i < pdfDoc.numPages; i++) {
            const page = await pdfDoc.getPage(i + 1);
            const unscaledViewport = page.getViewport({ scale: 1 });
            const scale = THUMB_WIDTH_PX / unscaledViewport.width;
            const viewport = page.getViewport({ scale });

            const canvas = document.createElement("canvas");
            canvas.width = viewport.width;
            canvas.height = viewport.height;
            await page.render({ canvasContext: canvas.getContext("2d"), viewport }).promise;

            state.pages.push({
                id: state.nextTileId++,
                fileIndex,
                pageIndex: i,
                thumbDataUrl: canvas.toDataURL("image/png"),
                label: `${file.name} · p${i + 1}`,
            });
        }
    }

    async function addFiles(fileList) {
        const files = Array.from(fileList).filter(
            (f) => f.type === "application/pdf" || f.name.toLowerCase().endsWith(".pdf")
        );
        if (!files.length) return;

        errorArea.hidden = true;
        try {
            for (const file of files) {
                await addFile(file);
            }
        } catch (err) {
            errorArea.textContent = `Couldn't read a PDF: ${err.message}`;
            errorArea.hidden = false;
        }
        renderGrid();
    }

    function attachDragHandlers(card, tileId) {
        card.addEventListener("dragstart", () => {
            state.draggingId = tileId;
            card.classList.add("dragging");
        });
        card.addEventListener("dragend", () => {
            state.draggingId = null;
            card.classList.remove("dragging");
        });
        card.addEventListener("dragover", (e) => {
            e.preventDefault();
            card.classList.add("drag-over");
        });
        card.addEventListener("dragleave", () => card.classList.remove("drag-over"));
        card.addEventListener("drop", (e) => {
            e.preventDefault();
            card.classList.remove("drag-over");
            if (state.draggingId === null || state.draggingId === tileId) return;

            const fromIndex = state.pages.findIndex((p) => p.id === state.draggingId);
            const toIndex = state.pages.findIndex((p) => p.id === tileId);
            const [moved] = state.pages.splice(fromIndex, 1);
            state.pages.splice(toIndex, 0, moved);
            renderGrid();
        });
    }

    function renderGrid() {
        grid.innerHTML = "";
        emptyHint.hidden = state.pages.length > 0;

        state.pages.forEach((tile, index) => {
            const card = document.createElement("div");
            card.className = "merge-tile";
            card.draggable = true;
            card.dataset.tileId = tile.id;

            const num = document.createElement("span");
            num.className = "merge-tile-num";
            num.textContent = String(index + 1);

            const removeBtn = document.createElement("button");
            removeBtn.type = "button";
            removeBtn.className = "merge-tile-remove";
            removeBtn.setAttribute("aria-label", `Remove page ${index + 1}`);
            removeBtn.textContent = "×";
            removeBtn.addEventListener("click", () => {
                state.pages = state.pages.filter((p) => p.id !== tile.id);
                renderGrid();
            });

            const img = document.createElement("img");
            img.src = tile.thumbDataUrl;
            img.alt = tile.label;

            const label = document.createElement("span");
            label.className = "merge-tile-label";
            label.textContent = tile.label;

            card.append(num, removeBtn, img, label);
            attachDragHandlers(card, tile.id);
            grid.appendChild(card);
        });

        startBtn.disabled = state.pages.length === 0;
    }

    fileInput.addEventListener("change", (e) => addFiles(e.target.files));

    ["dragenter", "dragover"].forEach((evt) =>
        dropZone.addEventListener(evt, (e) => {
            e.preventDefault();
            dropZone.classList.add("dragover");
        })
    );
    ["dragleave", "drop"].forEach((evt) =>
        dropZone.addEventListener(evt, (e) => {
            e.preventDefault();
            dropZone.classList.remove("dragover");
        })
    );
    dropZone.addEventListener("drop", (e) => addFiles(e.dataTransfer.files));

    function extBadge(filename) {
        const ext = (filename.split(".").pop() || "?").toUpperCase();
        const badge = document.createElement("span");
        badge.className = "file-ext-badge";
        badge.textContent = ext.length > 4 ? ext.slice(0, 4) : ext;
        return badge;
    }

    function showError(message) {
        errorArea.textContent = message;
        errorArea.hidden = false;
        progressArea.hidden = true;
        startBtn.disabled = false;
    }

    function setProgress(percent, statusText) {
        progressArea.hidden = false;
        progressFill.style.width = `${percent}%`;
        progressStatus.textContent = statusText;
    }

    async function pollJob(publicId) {
        pollTimer = setInterval(async () => {
            try {
                const job = await api("GET", `/api/jobs/${publicId}`);
                setProgress(job.progress_percent, `Status: ${job.status}`);

                if (job.status === "completed") {
                    clearInterval(pollTimer);
                    const result = await api("GET", `/api/jobs/${publicId}/result`);
                    showResult(result);
                } else if (job.status === "failed") {
                    clearInterval(pollTimer);
                    showError(job.error_message || "Processing failed.");
                } else if (job.status === "cancelled") {
                    clearInterval(pollTimer);
                    showError("Job was cancelled.");
                }
            } catch (err) {
                clearInterval(pollTimer);
                showError(err.message);
            }
        }, 1500);
    }

    function showResult(result) {
        progressArea.hidden = true;
        resultFiles.innerHTML = "";
        result.files.forEach((f) => {
            const li = document.createElement("li");
            const a = document.createElement("a");
            a.href = f.download_url;
            a.append(extBadge(f.filename), document.createTextNode(`Download ${f.filename}`));
            li.appendChild(a);
            resultFiles.appendChild(li);
        });
        resultArea.hidden = false;
        startBtn.disabled = false;
    }

    startBtn.addEventListener("click", async () => {
        errorArea.hidden = true;
        resultArea.hidden = true;
        startBtn.disabled = true;
        setProgress(0, "Creating job…");

        try {
            const job = await api("POST", "/api/jobs", { json: { tool_slug: "pdf-merge", options: {} } });
            const publicId = job.public_id;

            for (let i = 0; i < state.files.length; i++) {
                setProgress(0, `Uploading file ${i + 1} of ${state.files.length}…`);
                const formData = new FormData();
                formData.append("file", state.files[i]);
                await api("POST", `/api/jobs/${publicId}/files`, { formData });
            }

            setProgress(0, "Merging…");
            const pageOrder = state.pages.map((p) => ({ file_index: p.fileIndex, page_index: p.pageIndex }));
            await api("POST", `/api/jobs/${publicId}/start`, { json: { options: { page_order: pageOrder } } });
            pollJob(publicId);
        } catch (err) {
            showError(err.message);
        }
    });
});
