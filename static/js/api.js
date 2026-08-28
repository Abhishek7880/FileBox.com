function getCookie(name) {
    const match = document.cookie.match(new RegExp("(^| )" + name + "=([^;]+)"));
    return match ? decodeURIComponent(match[2]) : null;
}

const Api = {
    async request(method, url, { json, formData } = {}) {
        const headers = {};
        const csrfToken = getCookie("csrftoken");
        if (csrfToken && !["GET", "HEAD"].includes(method)) {
            headers["X-CSRFToken"] = csrfToken;
        }

        let body;
        if (json !== undefined) {
            headers["Content-Type"] = "application/json";
            body = JSON.stringify(json);
        } else if (formData) {
            body = formData; // browser sets multipart Content-Type with boundary
        }

        const response = await fetch(url, { method, headers, body, credentials: "same-origin" });
        const contentType = response.headers.get("Content-Type") || "";
        const data = contentType.includes("application/json") ? await response.json() : null;

        if (!response.ok) {
            const message = (data && (data.detail || JSON.stringify(data))) || `Request failed (${response.status})`;
            throw new Error(message);
        }
        return data;
    },

    createJob(toolSlug, options) {
        return this.request("POST", "/api/jobs", { json: { tool_slug: toolSlug, options } });
    },

    uploadFile(publicId, file) {
        const formData = new FormData();
        formData.append("file", file);
        return this.request("POST", `/api/jobs/${publicId}/files`, { formData });
    },

    startJob(publicId, options) {
        return this.request("POST", `/api/jobs/${publicId}/start`, options ? { json: { options } } : {});
    },

    getJob(publicId) {
        return this.request("GET", `/api/jobs/${publicId}`);
    },

    getResult(publicId) {
        return this.request("GET", `/api/jobs/${publicId}/result`);
    },
};
