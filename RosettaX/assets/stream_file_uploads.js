(function () {
    "use strict";

    var UPLOAD_SELECTOR = ".rosettax-stream-upload";
    var BATCH_LIMIT_SELECTOR = "[data-rosettax-batch-max-bytes]";
    var ERROR_PREFIX = "rosettax-upload-error://";

    function setUploadProps(uploadId, properties) {
        if (
            window.dash_clientside &&
            typeof window.dash_clientside.set_props === "function"
        ) {
            window.dash_clientside.set_props(uploadId, properties);
            return true;
        }

        return false;
    }

    function findOrCreateProgress(uploadRoot, compactPanel) {
        var progress = (compactPanel || uploadRoot).querySelector(".rosettax-stream-upload-progress");
        if (progress) {
            return progress;
        }

        progress = document.createElement("div");
        progress.className = "rosettax-stream-upload-progress";
        progress.style.fontSize = "0.82rem";
        progress.style.marginTop = "6px";
        progress.style.opacity = "0.78";
        uploadRoot.appendChild(progress);
        return progress;
    }

    function uploadFile(file, progress, fileIndex, fileCount, compact) {
        return new Promise(function (resolve, reject) {
            var request = new XMLHttpRequest();
            request.open("POST", "/api/uploads/stream", true);
            request.setRequestHeader(
                "X-RosettaX-Filename",
                encodeURIComponent(file.name)
            );
            request.setRequestHeader("Content-Type", "application/octet-stream");

            request.upload.addEventListener("progress", function (event) {
                if (!event.lengthComputable) {
                    progress.textContent = compact ? "Uploading…" : "Uploading " + file.name + "…";
                    return;
                }

                var percentage = Math.round((event.loaded / event.total) * 100);
                var prefix = fileCount > 1
                    ? "File " + fileIndex + " of " + fileCount + ": "
                    : "";
                progress.textContent = compact
                    ? "Uploading… " + percentage + "%"
                    : prefix + file.name + " — " + percentage + "%";
            });

            request.addEventListener("load", function () {
                var payload = {};
                try {
                    payload = JSON.parse(request.responseText || "{}");
                } catch (_error) {
                    payload = {};
                }

                if (request.status < 200 || request.status >= 300 || !payload.token) {
                    reject(new Error(payload.error || "The server rejected the upload."));
                    return;
                }

                resolve(payload);
            });
            request.addEventListener("error", function () {
                reject(new Error("The upload connection failed."));
            });
            request.addEventListener("abort", function () {
                reject(new Error("The upload was cancelled."));
            });
            request.send(file);
        });
    }

    async function streamSelectedFiles(input, uploadRoot, files) {
        if (!files.length || uploadRoot.dataset.rosettaxUploading === "true") {
            return;
        }

        uploadRoot.dataset.rosettaxUploading = "true";
        var compactPanel = uploadRoot.closest(".rosettax-upload-panel--compact");
        var progress = findOrCreateProgress(uploadRoot, compactPanel);
        if (compactPanel) {
            progress.textContent = "Uploading… 0%";
        }
        var uploaded = [];

        try {
            if (!input.multiple && files.length > 1) {
                throw new Error("Select one file.");
            }
            var extensions = (input.accept || "").toLowerCase().split(",").map(function (value) {
                return value.trim();
            }).filter(function (value) { return value.startsWith("."); });
            if (extensions.length && files.some(function (file) {
                return !extensions.some(function (extension) { return file.name.toLowerCase().endsWith(extension); });
            })) {
                throw new Error("Choose " + extensions.join(" or ") + " files.");
            }
            var fileLimit = uploadRoot.querySelector("[data-file-max-bytes]");
            if (fileLimit && files.some(function (file) { return file.size > Number(fileLimit.dataset.fileMaxBytes); })) {
                throw new Error("Each JSON file must be at most " + fileLimit.dataset.fileMaxLabel + ".");
            }
            var batchLimit = uploadRoot.querySelector(BATCH_LIMIT_SELECTOR);
            if (batchLimit) {
                var totalBytes = files.reduce(function (total, file) { return total + file.size; }, 0);
                if (totalBytes > Number(batchLimit.dataset.rosettaxBatchMaxBytes)) {
                    throw new Error(
                        "The combined upload size exceeds the maximum of " +
                        batchLimit.dataset.rosettaxBatchMaxLabel + " per selection."
                    );
                }
            }

            for (var index = 0; index < files.length; index += 1) {
                uploaded.push(
                    await uploadFile(files[index], progress, index + 1, files.length, Boolean(compactPanel))
                );
            }

            var multiple = Boolean(input.multiple);
            var contents = uploaded.map(function (item) { return item.token; });
            var filenames = uploaded.map(function (item) { return item.filename; });

            if (!setUploadProps(uploadRoot.id, {
                contents: multiple ? contents : contents[0],
                filename: multiple ? filenames : filenames[0]
            })) {
                throw new Error("Dash upload bridge is unavailable.");
            }

            if (compactPanel) {
                // The server supplies the filename after validating the upload.
                progress.textContent = "";
            } else {
                progress.textContent = uploaded.length === 1
                    ? "Upload complete."
                    : uploaded.length + " uploads complete.";
            }
        } catch (error) {
            var message = error && error.message ? error.message : "Upload failed.";
            var errorToken = ERROR_PREFIX + message;
            setUploadProps(uploadRoot.id, {
                contents: input.multiple
                    ? files.map(function () { return errorToken; })
                    : errorToken,
                filename: input.multiple
                    ? files.map(function (file) { return file.name; })
                    : files[0].name
            });
            progress.textContent = compactPanel ? "Upload failed" : message;
        } finally {
            uploadRoot.dataset.rosettaxUploading = "false";
            input.value = "";
        }
    }

    window.addEventListener("change", function (event) {
        var input = event.target;
        if (!input || input.tagName !== "INPUT" || input.type !== "file") {
            return;
        }

        // Dash renders the styled drop zone inside the component that owns the ID.
        var dropZone = input.closest(UPLOAD_SELECTOR);
        var uploadRoot = dropZone && dropZone.closest("[id]");
        if (!uploadRoot || !uploadRoot.id) {
            return;
        }

        event.preventDefault();
        event.stopImmediatePropagation();
        streamSelectedFiles(input, uploadRoot, Array.from(input.files || []));
    }, true);

    window.addEventListener("drop", function (event) {
        var dropZone = event.target instanceof Element && event.target.closest(UPLOAD_SELECTOR);
        var uploadRoot = dropZone && dropZone.closest("[id]");
        var input = dropZone && dropZone.querySelector('input[type="file"]');
        var files = event.dataTransfer && Array.from(event.dataTransfer.files);
        if (!input || !uploadRoot || !files || !files.length) {
            return;
        }

        event.preventDefault();
        event.stopImmediatePropagation();
        streamSelectedFiles(input, uploadRoot, files);
    }, true);
})();
