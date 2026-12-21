(() => {
    const curve = document.querySelector("#curve");
    if (!document.body?.classList.contains("fit-page")) {
        // Dash swaps page content during navigation. Draw each shortcut once.
        const renderMethods = (records) => {
            if (
                records &&
                !records.some((record) =>
                    Array.from(record.addedNodes).some(
                        (node) =>
                            node.nodeType === 1 &&
                            (node.matches(".studio-launcher") || node.querySelector(".studio-launcher")),
                    ),
                )
            )
                return;
            const slots = document.querySelectorAll(".studio-illustration:empty");
            if (slots.length !== 3) return;
            const peaks = [36, 82, 136, 194, 248];
            const histogram = Array.from({ length: 281 }, (_, x) => {
                const height = peaks.reduce(
                    (sum, center, index) =>
                        sum + [17, 34, 54, 41, 28][index] * Math.exp(-(((x - center) / (7 + index)) ** 2)),
                    0,
                );
                return x + "," + (59 - height).toFixed(2);
            }).join(" ");
            const scatter = Array.from({ length: 235 }, (_, i) => {
                const t = (i * 0.618034) % 1;
                const x = 25 + t * 225 + 14 * Math.sin(i * 42);
                const y = 52 - t * 43 + 8 * Math.cos(i * 13) + 4 * Math.sin(i);
                return '<circle cx="' + x.toFixed(1) + '" cy="' + y.toFixed(1) + '" r="1.7" opacity=".65"/>';
            }).join("");
            const comparison =
                '<path d="M12 54L258 6M12 58L258 21" fill="none" stroke="currentColor" stroke-width="2"/>' +
                peaks
                    .map(
                        (x) =>
                            '<circle cx="' +
                            x +
                            '" cy="' +
                            (56 - x * 0.195) +
                            '" r="4"/><circle cx="' +
                            x +
                            '" cy="' +
                            (60 - x * 0.15) +
                            '" r="3" fill="white" stroke="currentColor" stroke-width="2"/>',
                    )
                    .join("");
            const art = [
                '<polygon points="' + histogram + '" fill-opacity=".12" stroke="currentColor" stroke-width="2"/>',
                scatter,
                comparison,
            ];
            slots.forEach((slot, index) => {
                slot.innerHTML =
                    '<svg viewBox="0 0 280 64" fill="currentColor" preserveAspectRatio="none">' +
                    art[index] +
                    "</svg>";
            });
        };
        if (document.body.classList.contains("rx")) {
            renderMethods();
            return;
        }
        const observer = new MutationObserver(renderMethods);
        observer.observe(document.documentElement, { subtree: true, childList: true });
        return;
    }

    try {
        if (JSON.parse(localStorage.getItem("theme-store"))?.theme === "dark") {
            document.body.classList.add("fit-dark");
            document.querySelector("header img").src = "/assets/logo/logo_dark.svg";
        }
    } catch {
        // Use the light palette when browser storage is unavailable.
    }
    const rows = document.querySelector("tbody");
    const status = document.querySelector("output");
    const source = document.querySelector("#source");
    const readout = document.querySelector("#readout");
    const download = document.querySelector("#export");
    const file = document.querySelector("#file");
    let timer,
        revision = 0;
    function addRow(pair) {
        const row = rows.insertRow();
        row.innerHTML =
            '<td><input aria-label="Include pair" type="checkbox" checked></td>' +
            '<td><input aria-label="Signal" type="number" step="any"></td>' +
            '<td><input aria-label="Reference" type="number" step="any"></td>' +
            '<td><button aria-label="Remove pair">×</button></td>';
        row.cells[1].firstChild.value = pair[0];
        row.cells[2].firstChild.value = pair[1];
        row.querySelector("button").onclick = () => {
            row.remove();
            refresh();
        };
        row.onfocusin = () => highlight(row.sectionRowIndex);
    }
    function highlight(index) {
        readout.textContent = "";
        for (const row of rows.rows) row.classList.toggle("selected", row.sectionRowIndex === index);
        for (const point of curve.querySelectorAll("circle")) {
            point.classList.toggle("selected", Number(point.dataset.index) === index);
            if (point.classList.contains("selected")) readout.textContent = point.textContent;
        }
    }
    function refresh() {
        clearTimeout(timer);
        const current = ++revision;
        curve.replaceChildren();
        download.disabled = true;
        readout.textContent = "";
        document.querySelector("#add").disabled = rows.rows.length >= 128;
        const pairs = [];
        const indices = [];
        for (const row of rows.rows) {
            if (!row.cells[0].firstChild.checked) continue;
            indices.push(row.sectionRowIndex);
            pairs.push([row.cells[1].firstChild.valueAsNumber, row.cells[2].firstChild.valueAsNumber]);
        }
        if (pairs.length < 2 || pairs.some((pair) => pair.some((value) => !(value > 0)))) {
            status.textContent = "Include at least two complete pairs with positive values.";
            return;
        }
        status.textContent = "Fitting…";
        timer = setTimeout(async () => {
            try {
                const response = await fetch("/api/studio/fluorescence", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify(pairs),
                });
                const fit = await response.json();
                if (current !== revision) return;
                if (!response.ok) {
                    status.textContent = fit.error;
                    return;
                }
                status.textContent =
                    "R²  " +
                    fit.r_squared.toFixed(5) +
                    "     Slope  " +
                    fit.slope.toPrecision(5) +
                    "     Intercept  " +
                    fit.intercept.toPrecision(5) +
                    (pairs.length === 2 ? "     Two points define a line." : "");
                const x = pairs.map((pair) => Math.log10(pair[0]));
                const y = pairs.map((pair) => Math.log10(pair[1]));
                const predicted = x.map((value) => fit.slope * value + fit.intercept);
                const residuals = y.map((value, i) => value - predicted[i]);
                const extent = Math.max(0.001, ...residuals.map(Math.abs));
                const left = Math.min(...x),
                    right = Math.max(...x);
                const low = Math.min(...y, ...predicted),
                    high = Math.max(...y, ...predicted);
                const px = (value) => 85 + ((value - left) / (right - left)) * 465;
                const py = (value) => 204 - ((value - low) / (high - low)) * 174;
                // Only numeric plot data enter SVG markup. File names stay in textContent.
                let chart = `
                    <rect width="600" height="390" fill="white"/>
                    <g font-family="system-ui,sans-serif" font-size="15" fill="#405778">
                    <text x="12" y="16">log₁₀ reference</text>
                    <text x="12" y="248">Residual (log₁₀)</text>
                    <text x="320" y="384" text-anchor="middle">log₁₀ signal (a.u.)</text>`;
                for (let i = 0; i <= 4; i++) {
                    const signal = left + ((right - left) * i) / 4;
                    const reference = low + ((high - low) * i) / 4;
                    chart += `
                        <path stroke="#e1eaf3" d="M85 ${py(reference)}H550M${px(signal)} 30V204M${px(signal)} 262V338"/>
                        <text text-anchor="end" x="74" y="${py(reference) + 5}">${reference.toFixed(2)}</text>
                        <text text-anchor="middle" x="${px(signal)}" y="360">${signal.toFixed(2)}</text>`;
                }
                const start = py(fit.slope * left + fit.intercept);
                const end = py(fit.slope * right + fit.intercept);
                chart += `
                    <path stroke="#90a5bc" stroke-dasharray="5 4" d="M85 300H550"/>
                    <path stroke="#1565c8" stroke-width="3" d="M85 ${start}L550 ${end}"/>`;
                for (const sign of [-1, 0, 1]) {
                    chart += `<text text-anchor="end" x="74" y="${305 - sign * 38}">${(extent * sign).toPrecision(2)}</text>`;
                }
                pairs.forEach(([signal, reference], i) => {
                    const label = `Signal ${signal} · Reference ${reference} · Residual ${residuals[i].toPrecision(4)}`;
                    for (const cy of [py(y[i]), 300 - (38 * residuals[i]) / extent]) {
                        chart += `<circle data-index="${indices[i]}" cx="${px(x[i])}" cy="${cy}" r="7"
                            stroke="white" stroke-width="2" fill="#029baa"><title>${label}</title></circle>`;
                    }
                });
                curve.innerHTML = chart + "</g>";
                const selectedRow = rows.querySelector(".selected");
                if (selectedRow) highlight(selectedRow.sectionRowIndex);
                download.disabled = false;
            } catch {
                if (current === revision)
                    status.textContent = "Could not load the fit. Check the server and edit a pair to retry.";
            }
        }, 160);
    }
    const pairsCard = document.querySelector("#pairs");
    const resultsCard = document.querySelector("#results");
    document.querySelector("#review").onclick = () => {
        resultsCard.open = true;
        resultsCard.querySelector("summary").focus();
        resultsCard.scrollIntoView({ block: "start" });
    };
    curve.onclick = (event) => {
        if (!event.target.matches("circle")) return;
        pairsCard.open = true;
        rows.rows[event.target.dataset.index].cells[1].firstChild.focus();
    };
    curve.onpointerover = (event) => {
        if (event.target.matches("circle")) highlight(Number(event.target.dataset.index));
    };
    download.onclick = () => {
        const link = document.createElement("a");
        link.href = URL.createObjectURL(
            new Blob([new XMLSerializer().serializeToString(curve)], { type: "image/svg+xml" }),
        );
        link.download = "fluorescence-fit.svg";
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href), 1000);
    };
    rows.oninput = refresh;
    document.querySelector("#add").onclick = () => {
        addRow(["", ""]);
        refresh();
        rows.lastChild.cells[1].firstChild.focus();
    };
    document.querySelector("#open-fit").onclick = () => file.click();
    function loadCalibration(data, name) {
        if (data.schema === "rosettax_calibration_v1") data = data.payload;
        const points = data.reference_points;
        if (
            data.calibration_type !== "fluorescence" ||
            !Array.isArray(points) ||
            points.length < 2 ||
            points.length > 128 ||
            !points.every((point) =>
                [point.measured_value, point.reference_value].every((value) => Number.isFinite(value) && value > 0),
            )
        )
            throw Error();
        rows.replaceChildren();
        points.forEach((point) => addRow([point.measured_value, point.reference_value]));
        source.textContent = name;
        refresh();
    }
    file.onchange = async () => {
        const selected = file.files[0];
        if (!selected) return;
        file.value = "";
        try {
            if (selected.size > 2000000) throw Error();
            const data = JSON.parse(await selected.text());
            loadCalibration(data, selected.name);
        } catch {
            source.textContent =
                "Could not open this file. Choose fluorescence JSON with 2–128 paired points (up to 2 MB). Current rows unchanged.";
        }
    };
    document.querySelector("#example").onclick = () => {
        source.textContent = "Illustrative data · MESF";
        rows.replaceChildren();
        [
            [150, 440],
            [530, 1250],
            [1820, 4860],
            [6330, 13800],
            [21000, 50200],
        ].forEach(addRow);
        refresh();
    };
    if (location.hash === "#current" || location.hash === "#workspace") {
        try {
            const saved = JSON.parse(
                sessionStorage.getItem(
                    location.hash === "#workspace" ? "rx-current" : document.body.dataset.calibrationStore,
                ),
            );
            loadCalibration(saved, saved.source_file || "Current fluorescence calibration");
        } catch {
            source.textContent = "No fit in this tab. Create a calibration first, open JSON or load the example.";
            refresh();
        }
    } else {
        document.querySelector("#example").click();
    }
})();
