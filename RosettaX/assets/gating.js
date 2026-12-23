window.setupGating = function ({ $, api, action, state, populate, download }) {
    const canvas = $("gateChart"),
        context = canvas.getContext("2d");
    const background = document.createElement("canvas");
    const shapes = [...document.querySelectorAll("[data-shape]")];
    let shape = "rectangle",
        vertices = [],
        draft = [],
        plot,
        approved,
        filename,
        tokens = [],
        names = [],
        results = [],
        exportTokens = [],
        revision = 0;
    let left, top, width, height, pointer;
    const project = (v, i) => (v - plot.limits[i][0]) / (plot.limits[i][1] - plot.limits[i][0]);
    const px = (v) => left + width * project(v, 0);
    const py = (v) => top + height * (1 - project(v, 1));

    function render(reuse = false) {
        const range = shape === "range";
        if (reuse && background.width === canvas.width && background.height === canvas.height) {
            context.resetTransform();
            context.clearRect(0, 0, canvas.width, canvas.height);
            context.drawImage(background, 0, 0);
            context.scale(devicePixelRatio, devicePixelRatio);
        } else {
            const w = canvas.clientWidth,
                h = canvas.clientHeight;
            if (!w || !h) return;
            canvas.width = w * devicePixelRatio;
            canvas.height = h * devicePixelRatio;
            if (!plot) return;
            context.scale(devicePixelRatio, devicePixelRatio);
            left = 78;
            top = 20;
            width = w - left - 29;
            height = h - top - 48;
            const style = getComputedStyle(canvas);
            const ink = style.getPropertyValue("--studio-muted");
            const labels = new Intl.NumberFormat("en", { notation: "compact", maximumSignificantDigits: 3 });
            const peak = plot.density.reduce((maximum, bin) => Math.max(maximum, bin.at(-1)), 0);
            context.font = "12px system-ui";
            context.textBaseline = "middle";
            for (const i of [0, 1]) {
                const divisions = i ? 5 : Math.max(2, Math.floor(width / 90));
                const scale = $(i ? "scaleY" : "scaleX").value;
                const [low, high] = plot.limits[i] || [0, peak];
                for (let j = 0; j <= divisions; j++) {
                    const f = j / divisions,
                        t = low + f * (high - low);
                    const raw =
                        i && range
                            ? Math.round(t)
                            : scale === "linear"
                              ? t
                              : scale === "log"
                                ? 10 ** t
                                : 150 * Math.sinh(Math.LN10 * t);
                    const x = left + width * f,
                        y = top + height * (1 - f);
                    context.fillStyle = style.getPropertyValue("--studio-line");
                    if (i) context.fillRect(left, y, width, 1);
                    else context.fillRect(x, top, 1, height);
                    context.fillStyle = ink;
                    context.textAlign = i ? "right" : "center";
                    const label = labels.format(raw);
                    context.fillText(label, i ? left - 8 : x, i ? y : top + height + 15, 54);
                }
            }
            context.textAlign = "center";
            context.fillText($("axisX").value, left + width / 2, h - 12, width);
            context.save();
            context.translate(13, top + height / 2);
            context.rotate(-Math.PI / 2);
            context.fillText(range ? "Events" : $("axisY").value, 0, 0, height);
            context.restore();
            const dx = width / plot.bins[0],
                dy = height / plot.bins[1];
            for (const [x, y, count] of plot.density) {
                if (range) {
                    context.fillStyle = "#3987d9";
                    const size = (height * y) / peak;
                    context.fillRect(left + x * dx, top + height - size, dx + 0.3, size);
                } else {
                    const density = Math.log1p(count) / Math.log1p(peak);
                    context.fillStyle = "hsla(" + (224 - density * 65) + ",78%,43%," + (0.32 + density * 0.68) + ")";
                    context.fillRect(left + x * dx, top + height - (y + 1) * dy, dx + 0.3, dy + 0.3);
                }
            }
            background.width = canvas.width;
            background.height = canvas.height;
            background.getContext("2d").drawImage(canvas, 0, 0);
        }
        const points = draft.length ? draft : vertices;
        if (!points.length) return;
        context.save();
        context.beginPath();
        context.rect(left, top, width, height);
        context.clip();
        context.beginPath();
        if (shape === "polygon") {
            for (const [x, y] of points) context.lineTo(px(x), py(y));
            if (!draft.length) context.closePath();
        } else {
            const [a, b] = points;
            context.rect(px(a[0]), range ? top : py(a[1]), px(b[0]) - px(a[0]), range ? height : py(b[1]) - py(a[1]));
        }
        context.lineWidth = 2;
        context.strokeStyle = "#ed7618";
        context.stroke();
        context.fillStyle = "#ff951729";
        if ($("invertGate").checked) context.rect(left, top, width, height);
        context.fill("evenodd");
        if (shape === "polygon") {
            for (const [x, y] of points) {
                context.beginPath();
                context.arc(px(x), py(y), 4, 0, 2 * Math.PI);
                context.fillStyle = "#ed7618";
                context.fill();
            }
        }
        context.restore();
    }
    new ResizeObserver(() => render()).observe(canvas);

    function invalidate() {
        revision++;
        approved = null;
        exportTokens = [];
        $("gateResults").hidden = true;
        $("saveGate").disabled = $("exportGate").disabled = true;
        $("gateCount").textContent = "";
        state("export");
        state("population");
    }

    function syncControls() {
        const range = shape === "range";
        for (const button of shapes) {
            button.setAttribute("aria-pressed", button.dataset.shape === shape);
            button.disabled = $("axisX").length < 2 && button.dataset.shape !== "range";
        }
        $("axisY").parentElement.hidden = $("scaleY").parentElement.hidden = range;
        $("numericGate").hidden = shape === "polygon";
        for (const label of document.querySelectorAll('[data-limit-axis="Y"]')) label.hidden = range;
        $("finishGate").hidden = shape !== "polygon";
        $("finishGate").disabled = true;
        $("invertGate").disabled = !vertices.length;
        $("gateHint").textContent = {
            rectangle: "Drag a box around a population.",
            polygon: "Click each corner, then finish the polygon.",
            range: "Drag across the histogram to select an interval.",
        }[shape];
    }
    async function refresh(imported, switching = false) {
        if (!switching) results = [];
        const preview = $("gatePreview").selectedIndex;
        const batch = tokens.length > 1;
        invalidate();
        const ticket = revision;
        pointer = null;
        draft = [];
        syncControls();
        const range = shape === "range";
        const gate = imported || {
            schema: "rosettax_gate_v1",
            shape,
            vertices,
            invert: $("invertGate").checked,
            axes: (range ? ["X"] : ["X", "Y"]).map((id) => ({
                channel: $("axis" + id).value,
                scale: $("scale" + id).value,
            })),
        };
        if (switching || (!vertices.length && !imported)) plot = null;
        render();
        $("gateHidden").textContent = "";
        state("population", "busy");
        try {
            if (
                imported &&
                !gate.axes?.every((axis) => [...$("axisX").options].some((option) => option.value === axis.channel))
            )
                throw Error("Choose a gate using channels shared by these recordings.");
            const result = await api("gate", { gate, tokens: [tokens[preview]] });
            if (ticket !== revision) return;
            if (imported) {
                shape = imported.shape;
                vertices = imported.vertices;
                $("invertGate").checked = imported.invert;
                imported.axes.forEach(({ channel, scale }, i) => {
                    $("axis" + "XY"[i]).value = channel;
                    $("scale" + "XY"[i]).value = scale;
                });
                syncControls();
            }
            const entered = result.plot_vertices ? gate.vertices : null;
            if (result.plot_vertices) {
                vertices = gate.vertices = result.plot_vertices;
                delete gate.channel_units;
            }
            plot = result;
            $("limitError").textContent = "";
            if (shape !== "polygon") {
                for (const [index, axis] of ["X", "Y"].entries()) {
                    if (index && shape === "range") break;
                    if (entered) {
                        $("lower" + axis).value = entered[0][index];
                        $("upper" + axis).value = entered[1][index];
                        continue;
                    }
                    const scale = $("scale" + axis).value;
                    const values = vertices.map(point => {
                        const value = point[index];
                        return scale === "linear" ? value : scale === "log" ? 10 ** value : 150 * Math.sinh(Math.LN10 * value);
                    });
                    $("lower" + axis).value = values.length ? Number(Math.min(...values).toPrecision(13)) : "";
                    $("upper" + axis).value = values.length ? Number(Math.max(...values).toPrecision(13)) : "";
                }
            }
            render();
            const { hidden, selected, total } = result;
            $("gateHidden").textContent = hidden
                ? hidden.toLocaleString() + " events outside the axis scales stay excluded, even when inverted."
                : "";
            if (selected === null) {
                state("population");
                return;
            }
            const summary =
                selected.toLocaleString() +
                " of " +
                total.toLocaleString() +
                " events selected (" +
                ((100 * selected) / total).toFixed(1) +
                "%)";
            $("gateCount").textContent = summary;
            exportTokens = selected ? [tokens[preview]] : [];
            if (batch) {
                results[preview] = { selected, total, hidden };
                $("gateRows").replaceChildren();
                $("gateResults").hidden = false;
                $("gateSkipped").textContent = "";
                for (const [index, token] of tokens.entries()) {
                    if (!results[index]) {
                        state("population", "busy", "Checking recording " + (index + 1) + " of " + tokens.length);
                        const counts = await api("gate-count", { gate, tokens: [token] });
                        if (ticket !== revision) return;
                        results[index] = counts;
                    }
                    const counts = results[index];
                    const row = $("gateRows").insertRow();
                    if (index === preview) row.className = "gate-current";
                    const fraction = counts.total ? ((100 * counts.selected) / counts.total).toFixed(1) + "%" : "—";
                    for (const value of [
                        names[index],
                        counts.selected.toLocaleString(),
                        counts.total.toLocaleString(),
                        fraction,
                    ]) {
                        const cell = row.insertCell();
                        cell.textContent = value;
                        if (cell.cellIndex)
                            cell.dataset.label = row.closest("table").tHead.rows[0].cells[cell.cellIndex].textContent;
                    }
                }
                exportTokens = tokens.filter((_, index) => results[index].selected > 0);
                if (exportTokens.length !== tokens.length)
                    $("gateSkipped").textContent = "Recordings with no selected events are omitted from the ZIP.";
            }
            state("population", "done", batch ? tokens.length + " recordings" : summary);
            state(
                "export",
                "",
                exportTokens.length
                    ? batch
                        ? exportTokens.length + " of " + tokens.length + " files ready"
                        : "Ready to download"
                    : "Select events to export FCS",
            );
            approved = gate;
            $("saveGate").disabled = false;
            $("exportGate").disabled = !exportTokens.length;
        } catch (error) {
            if (ticket === revision) {
                state("population", "error", error.message);
                if (!imported && !switching) vertices = [];
                render();
            }
        }
    }

    function clear() {
        vertices = [];
        $("invertGate").checked = false;
        refresh();
    }
    for (const button of shapes)
        button.onclick = () => {
            shape = button.dataset.shape;
            if (shape !== "range" && $("axisX").value === $("axisY").value)
                $("axisY").selectedIndex = $("axisX").selectedIndex === 0 ? 1 : 0;
            clear();
        };
    for (const id of ["axisX", "axisY", "scaleX", "scaleY"]) $(id).onchange = clear;
    $("invertGate").onchange = () => refresh();
    $("clearGate").onclick = clear;
    $("numericGate").oninput = () => {
        invalidate();
        $("invertGate").disabled = true;
        $("limitError").textContent = "Apply limits to update the gate.";
    };
    $("applyLimits").onclick = () => {
        const ids = shape === "range" ? ["X"] : ["X", "Y"];
        const bounds = ["lower", "upper"].map(bound => ids.map(id => $(bound + id).valueAsNumber));
        if (!bounds.flat().every(Number.isFinite) || bounds[0].some((value, i) => value >= bounds[1][i])) {
            $("limitError").textContent = "Enter a lower and a higher value for each axis.";
            return;
        }
        refresh({
            schema: "rosettax_gate_v1",
            shape,
            vertices: bounds,
            channel_units: true,
            invert: $("invertGate").checked,
            axes: ids.map(id => ({channel: $("axis" + id).value, scale: $("scale" + id).value})),
        });
    };
    $("finishGate").onclick = () => {
        if (draft.length < 3) return;
        vertices = draft;
        refresh();
    };
    function location(event) {
        const rect = canvas.getBoundingClientRect();
        const fractions = [(event.clientX - rect.left - left) / width, 1 - (event.clientY - rect.top - top) / height];
        return plot.limits.map(([low, high], i) => low + (high - low) * Math.max(0, Math.min(1, fractions[i])));
    }
    canvas.onpointerdown = (event) => {
        if (!plot || $("population").dataset.state === "busy" || !event.isPrimary || event.button !== 0) return;
        const point = location(event);
        invalidate();
        $("invertGate").disabled = true;
        vertices = [];
        results = [];
        if (shape === "polygon") {
            if (draft.length >= 3 && Math.hypot(px(point[0]) - px(draft[0][0]), py(point[1]) - py(draft[0][1])) < 10) {
                $("finishGate").click();
                return;
            }
            draft.push(point);
            $("finishGate").disabled = draft.length < 3;
            if (draft.length === 128) $("finishGate").click();
        } else {
            pointer = event.pointerId;
            canvas.setPointerCapture(pointer);
            draft = [point, point];
        }
        render(true);
    };
    canvas.onpointermove = (event) => {
        if (pointer !== event.pointerId) return;
        draft[1] = location(event);
        render(true);
    };
    canvas.onpointerup = (event) => {
        if (pointer !== event.pointerId) return;
        draft[1] = location(event);
        if (draft[0].some((v, i) => v === draft[1][i])) return clear();
        vertices = draft;
        refresh();
    };
    canvas.onpointercancel = () => {
        if (pointer !== null) clear();
    };
    $("loadGate").onclick = () => $("gateFile").click();
    action(
        "gateFile",
        "population",
        async () => {
            invalidate();
            const file = $("gateFile").files[0];
            $("gateFile").value = "";
            const { jsonLimit, jsonLabel } = document.documentElement.dataset;
            if (!file || file.size > Number(jsonLimit)) throw Error("Choose a gate JSON up to " + jsonLabel + ".");
            let gate;
            try {
                gate = JSON.parse(await file.text());
            } catch {
                throw Error("Choose a valid gate JSON.");
            }
            if (!gate?.vertices?.length) throw Error("Choose a saved gate.");
            await refresh(gate);
        },
        "change",
    );
    $("gatePreview").onchange = () => refresh(null, true);
    $("saveGate").onclick = () =>
        download(new Blob([JSON.stringify(approved, null, 2)], { type: "application/json" }), filename + "-gate.json");
    action("exportGate", "export", async () => {
        const result = await api(tokens.length > 1 ? "gate-archive" : "gate-export", {
            gate: approved,
            tokens: exportTokens,
        });
        const link = document.createElement("a");
        link.href = result.downloads[0].href;
        link.download = result.downloads[0].name;
        link.click();
        state("export", "done", link.download);
    });
    return {
        reset() {
            invalidate();
            plot = null;
            $("gatePanel").hidden = true;
            $("gateEmpty").hidden = false;
        },
        open(channels, files, staged) {
            tokens = staged;
            names = files.map((file) => file.name);
            $("gateBatch").hidden = files.length === 1;
            $("gatePreview").replaceChildren(
                ...names.map((name, index) => new Option(index + 1 + " · " + name, index)),
            );
            $("exportGate").textContent = files.length > 1 ? "Download gated ZIP" : "Download gated FCS";
            filename = files[0].name.replace(/\.fcs$/i, "");
            populate($("axisX"), channels, channels[0]);
            populate($("axisY"), channels, channels[1]);
            shape = channels.length > 1 ? "rectangle" : "range";
            $("gatePanel").hidden = false;
            $("gateEmpty").hidden = true;
            clear();
        },
    };
};
