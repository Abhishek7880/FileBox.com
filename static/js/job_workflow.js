document.addEventListener("DOMContentLoaded", () => {
    const app = document.getElementById("tool-app");
    if (!app) return;

    const toolSlug = app.dataset.toolSlug;
    const allowMultiple = app.dataset.multiple === "true";

    const dropZone = document.getElementById("drop-zone");
    const fileInput = document.getElementById("file-input");
    const fileListEl = document.getElementById("file-list");
    const optionsContainer = document.getElementById("tool-options");
    const startBtn = document.getElementById("start-btn");
    const progressArea = document.getElementById("progress-area");
    const progressFill = document.getElementById("progress-fill");
    const progressStatus = document.getElementById("progress-status");
    const errorArea = document.getElementById("error-area");
    const resultArea = document.getElementById("result-area");
    const resultFiles = document.getElementById("result-files");

    let selectedFiles = [];
    let pollTimer = null;

    function extBadge(filename) {
        const ext = (filename.split(".").pop() || "?").toUpperCase();
        const badge = document.createElement("span");
        badge.className = "file-ext-badge";
        badge.textContent = ext.length > 4 ? ext.slice(0, 4) : ext;
        return badge;
    }

    function renderFileList() {
        fileListEl.innerHTML = "";
        selectedFiles.forEach((file, index) => {
            const li = document.createElement("li");
            const info = document.createElement("span");
            info.className = "file-info";
            const label = document.createElement("span");
            label.textContent = `${file.name} (${(file.size / 1024).toFixed(1)} KB)`;
            info.append(extBadge(file.name), label);
            const removeBtn = document.createElement("button");
            removeBtn.type = "button";
            removeBtn.textContent = "Remove";
            removeBtn.addEventListener("click", () => {
                selectedFiles.splice(index, 1);
                renderFileList();
            });
            li.append(info, removeBtn);
            fileListEl.appendChild(li);
        });
        startBtn.disabled = selectedFiles.length === 0;
    }

    function addFiles(fileList) {
        const files = Array.from(fileList);
        if (!files.length) return;
        selectedFiles = allowMultiple ? selectedFiles.concat(files) : [files[0]];
        renderFileList();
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

    function collectOptions() {
        const options = {};
        optionsContainer.querySelectorAll("[name]").forEach((el) => {
            const type = el.dataset.type || "string";
            if (type === "boolean") {
                options[el.name] = el.checked;
            } else if (type === "number") {
                if (el.value !== "") options[el.name] = Number(el.value);
            } else if (el.value !== "") {
                options[el.name] = el.value;
            }
        });
        return options;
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
                const job = await Api.getJob(publicId);
                setProgress(job.progress_percent, `Status: ${job.status}`);

                if (job.status === "completed") {
                    clearInterval(pollTimer);
                    const result = await Api.getResult(publicId);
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
            const job = await Api.createJob(toolSlug, collectOptions());
            const publicId = job.public_id;

            for (let i = 0; i < selectedFiles.length; i++) {
                setProgress(0, `Uploading file ${i + 1} of ${selectedFiles.length}…`);
                await Api.uploadFile(publicId, selectedFiles[i]);
            }

            setProgress(0, "Starting…");
            await Api.startJob(publicId);
            pollJob(publicId);
        } catch (err) {
            showError(err.message);
        }
    });
});
