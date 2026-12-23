// Keep accidental drops outside upload controls from opening a file.
(function () {
    function isFileDrag(event) {
        var dataTransfer = event.dataTransfer;

        if (!dataTransfer || !dataTransfer.types) {
            return false;
        }

        return Array.prototype.indexOf.call(dataTransfer.types, "Files") !== -1;
    }

    function preventFileDrop(event) {
        if (!isFileDrag(event)) {
            return;
        }

        if (event.target instanceof Element && event.target.closest(".rosettax-stream-upload")) {
            event.preventDefault();
            if (event.type === "dragover") event.dataTransfer.dropEffect = "copy";
            return;
        }
        event.preventDefault();
        event.stopPropagation();

        if (event.dataTransfer) {
            event.dataTransfer.dropEffect = "none";
        }
    }

    window.addEventListener("dragenter", preventFileDrop, true);
    window.addEventListener("dragover", preventFileDrop, true);
    window.addEventListener("drop", preventFileDrop, true);
})();
