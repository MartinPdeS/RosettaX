/* Index visible feedback without moving React-owned controls or hiding errors. */
(() => {
    const selector = '[data-severity="warning"], [data-severity="error"], .alert-warning, .alert-danger';
    let pending = false;
    let previous = [];

    function collectNotices(page) {
        const notices = [];
        for (const node of page.querySelectorAll(selector)) {
            if (node.closest("#app-diagnostics, .app-diagnostics-inline") || node.parentElement.closest(selector)) continue;
            if (!node.getClientRects().length || getComputedStyle(node).visibility === "hidden") continue;
            const text = node.innerText.trim();
            if (!text) continue;
            const header = node.closest(".card")?.querySelector(":scope > .card-header");
            const title = header?.querySelector(".rosettax-workflow-card-title, h1, h2, h3, h4") || header;
            const source = node.dataset.diagnosticsSource || title?.innerText.trim() || "RosettaX";
            const severity = node.dataset.severity === "error" || node.classList.contains("alert-danger")
                ? "Error" : "Warning";
            notices.push({node, label: severity + " · " + source, text, severity});
        }
        return notices;
    }

    function synchronize() {
        pending = false;
        const drawer = document.getElementById("app-diagnostics");
        const messages = document.getElementById("app-diagnostics-messages");
        const badge = document.getElementById("app-diagnostics-badge");
        if (!drawer || !messages || !badge) return;
        const notices = collectNotices(drawer.parentElement);
        if (messages.childElementCount === notices.length && notices.length === previous.length &&
            notices.every(({node, label, text}, index) => node === previous[index].node &&
                label === previous[index].label && text === previous[index].text)) return;
        previous = notices;

        const errors = notices.filter(notice => notice.severity === "Error").length;
        const warnings = notices.length - errors;
        drawer.hidden = !notices.length;
        if (drawer.hidden) drawer.open = false;
        drawer.dataset.severity = errors ? "error" : "warning";
        badge.textContent = [
            errors ? errors + (errors === 1 ? " error" : " errors") : "",
            warnings ? warnings + (warnings === 1 ? " warning" : " warnings") : "",
        ].filter(Boolean).join(" · ");
        messages.replaceChildren(...notices.map(({node, label, text}) => {
            const item = document.createElement("button");
            item.type = "button";
            item.className = "app-diagnostics-message";
            const heading = document.createElement("strong");
            heading.textContent = label;
            item.append(heading, document.createTextNode(text));
            item.addEventListener("click", () => {
                drawer.open = false;
                if (!node.hasAttribute("tabindex")) node.tabIndex = -1;
                node.focus({preventScroll: true});
                node.scrollIntoView({block: "center"});
            });
            return item;
        }));
    }

    function schedule() {
        if (pending) return;
        pending = true;
        requestAnimationFrame(synchronize);
    }

    const observer = new MutationObserver(records => {
        if (!pending && records.some(record =>
            !record.target.parentElement?.closest("#app-diagnostics, .js-plotly-plot") &&
            record.target.id !== "app-diagnostics")) schedule();
    });
    observer.observe(document.documentElement, {
        subtree: true, childList: true, characterData: true, attributes: true,
        attributeFilter: ["class", "style", "hidden", "open", "data-severity", "data-diagnostics-source"],
    });
    window.addEventListener("resize", schedule);
    schedule();
})();
