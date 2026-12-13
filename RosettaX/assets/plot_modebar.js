(() => {
    const toolbarSelector = ".modebar";
    const plotSelector = ".js-plotly-plot";
    const observedPlots = new WeakSet();
    const pendingPlots = new WeakSet();
    const inset = 4;

    function setExpanded(button, expanded) {
        button.setAttribute("aria-expanded", String(expanded));
        button.title = expanded ? "Hide plot tools" : "Show plot tools";
    }

    function installToggle(toolbar) {
        const container = toolbar.parentElement;
        let button = container.querySelector(".plot-tools-toggle");
        if (button) return button;
        button = document.createElement("button");
        button.type = "button";
        button.className = "plot-tools-toggle";
        button.setAttribute("aria-label", "Plot tools");
        button.textContent = "•••";
        toolbar.setAttribute("role", "group");
        toolbar.setAttribute("aria-label", "Plot actions");
        setExpanded(button, false);
        button.addEventListener("click", () => {
            button.focus({preventScroll: true});
            setExpanded(button, button.getAttribute("aria-expanded") !== "true");
            schedulePosition(toolbar.closest(plotSelector));
        });
        container.addEventListener("keydown", event => {
            if (event.key === "Escape" && button.getAttribute("aria-expanded") === "true") {
                setExpanded(button, false);
                button.focus();
            }
        });
        container.addEventListener("focusout", event => {
            if (!container.contains(event.relatedTarget)) setExpanded(button, false);
        });
        container.prepend(button);
        return button;
    }

    function positionToolbar(plot) {
        const layout = plot._fullLayout;
        const toolbar = plot.querySelector(toolbarSelector);
        const area = layout?._size;
        if (!toolbar || !area || area.w <= 2 * inset || area.h <= 2 * inset) return;

        if (plot.closest("#page-content") && !plot._context.staticPlot) {
            const button = installToggle(toolbar);
            button.style.top = Math.max(0, area.t - 38) + "px";
            button.style.right = Math.max(inset, layout.width - area.l - area.w) + "px";
            toolbar.style.setProperty("--rosettax-tools-offset", Math.max(0, 36 - area.t) + "px");
        }
        toolbar.classList.add("rosettax-positioned-modebar");
        toolbar.style.setProperty("--rosettax-modebar-top", `${area.t + inset}px`);
        toolbar.style.setProperty("--rosettax-modebar-right", `${layout.width - area.l - area.w + inset}px`);
        toolbar.style.setProperty("--rosettax-modebar-width", `${area.w - 2 * inset}px`);

        const legend = plot.querySelector(".infolayer .legend")?.getBoundingClientRect();
        if (!legend?.width || !legend.height) return;
        const bounds = toolbar.getBoundingClientRect();
        if (bounds.left >= legend.right || bounds.right <= legend.left ||
            bounds.bottom <= legend.top || bounds.top >= legend.bottom) return;

        const shift = legend.bottom - bounds.top + inset;
        if (bounds.height + shift <= area.h - 2 * inset) {
            toolbar.style.setProperty("--rosettax-modebar-top", `${area.t + inset + shift}px`);
        }
    }

    function schedulePosition(plot) {
        if (pendingPlots.has(plot)) return;
        pendingPlots.add(plot);
        requestAnimationFrame(() => {
            pendingPlots.delete(plot);
            if (plot.isConnected) positionToolbar(plot);
        });
    }

    function watchToolbar(toolbar) {
        const plot = toolbar.closest(plotSelector);
        if (!plot || typeof plot.on !== "function") return;
        if (!observedPlots.has(plot)) {
            observedPlots.add(plot);
            plot.on("plotly_afterplot", () => schedulePosition(plot));
        }
        schedulePosition(plot);
    }

    const observer = new MutationObserver(records => {
        for (const record of records) {
            for (const node of record.addedNodes) {
                if (!(node instanceof HTMLElement)) continue;
                if (node.matches(toolbarSelector)) watchToolbar(node);
                node.querySelectorAll(toolbarSelector).forEach(watchToolbar);
            }
        }
    });
    observer.observe(document.documentElement, {childList: true, subtree: true});
    document.querySelectorAll(toolbarSelector).forEach(watchToolbar);
})();
