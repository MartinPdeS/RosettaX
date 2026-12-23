(() => {
    if (!document.body?.classList.contains("rx")) return;
    const $ = (id) => document.getElementById(id);
    const all = (selector) => [...document.querySelectorAll(selector)];
    const { chart, format, highlight, download } = window.RosettaPlots;
    const page = document.body.dataset.page;
    const root = document.documentElement;
    const scatter = page === "scattering",
        visual = page === "visualization";
    const stages = all(".stage");
    if (page === "sample-files") {
        const search = $("sample-search");
        const buttons = all(".sample-switch button");
        function filterRecordings() {
            const words = search.value.toLowerCase().trim().split(/\s+/);
            let count = 0;
            for (const button of buttons) {
                const collection = $(button.getAttribute("aria-controls"));
                collection.hidden = button.getAttribute("aria-pressed") !== "true";
                if (collection.hidden) continue;
                for (const group of collection.querySelectorAll(".sample-group")) {
                    const heading = group.querySelector("h2").textContent;
                    for (const row of group.querySelectorAll("article")) {
                        const label = (heading + " " + row.firstElementChild.textContent).toLowerCase();
                        row.hidden = !words.every((word) => label.includes(word));
                        if (!row.hidden) count++;
                    }
                    group.hidden = !group.querySelector("article:not([hidden])");
                }
            }
            $("sample-count").textContent = count + (count === 1 ? " file" : " files");
            $("sample-empty").hidden = count !== 0;
        }
        for (const button of buttons) {
            button.onclick = () => {
                for (const item of buttons) item.setAttribute("aria-pressed", String(item === button));
                filterRecordings();
            };
        }
        search.oninput = filterRecordings;
        filterRecordings();
    }

    const text = (tag, value, style = "") => {
        const element = document.createElement(tag);
        element.textContent = value;
        element.className = style;
        return element;
    };
    const number = (id) => $(id).valueAsNumber;
    const read = (key, fallback, session = false) => {
        try {
            return JSON.parse((session ? sessionStorage : localStorage).getItem(key)) ?? fallback;
        } catch {
            return fallback;
        }
    };
    const write = (key, value, session = false) => {
        try {
            (session ? sessionStorage : localStorage).setItem(key, JSON.stringify(value));
            return true;
        } catch {
            return false;
        }
    };
    const library = read("browser-profiles-store", JSON.parse($("seeds").textContent));
    const profileKey =
        library.selected_profile in library.profiles ? library.selected_profile : Object.keys(library.profiles)[0];
    const profile = library.profiles[profileKey] || {};
    const history = read("rx-recent", [], true);
    function saveProfile(key) {
        library.selected_profile = key;
        if (!write("browser-profiles-store", library)) return false;
        write("sidebar-selected-profile-store", key);
        write("runtime-config-store", library.profiles[key], true);
        return true;
    }
    for (const [key, item] of Object.entries(library.profiles))
        $("profile").add(new Option(item.profile_name || key, key));
    $("profile").value = profileKey;
    $("profile").onchange = () => {
        if (tokens.length && !confirm("Changing profile clears the current workspace. Continue?")) {
            $("profile").value = profileKey;
            return;
        }
        if (saveProfile($("profile").value)) location.reload();
    };
    $("menu").onclick = () => $("menu").setAttribute("aria-expanded", $("rail").classList.toggle("visible"));
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && $("rail").classList.contains("visible")) $("menu").click();
    });
    function updateRail() {
        const label = root.dataset.rail === "small" ? "Expand sidebar" : "Collapse sidebar";
        $("fold").title = label;
        $("fold").setAttribute("aria-label", label);
        $("theme").querySelector("span").textContent = root.dataset.mode === "dark" ? "Light mode" : "Dark mode";
    }
    $("fold").onclick = () => {
        root.dataset.rail = root.dataset.rail === "small" ? "wide" : "small";
        updateRail();
        try {
            localStorage.setItem("rx-rail", root.dataset.rail);
        } catch {}
    };
    $("theme").onclick = () => {
        const theme = root.dataset.mode === "dark" ? "light" : "dark";
        root.dataset.mode = theme;
        write("theme-store", { theme });
        const config = read("runtime-config-store", profile, true);
        config.ui = { ...config.ui, theme_mode: theme };
        write("runtime-config-store", config, true);
        updateRail();
    };
    updateRail();
    if ($("limit")) $("limit").value = Math.min(1000000, profile.calibration?.max_events_for_analysis || 100000);
    if ($("bins")) $("bins").value = Math.min(2000, Math.max(32, profile.calibration?.n_bins_for_plots || 256));
    let tokens = [],
        info,
        analysis,
        gate = null,
        markers = [],
        record = null,
        records = [],
        redraw,
        confirmed = false;
    if (page === "settings") {
        $("profileName").value = profile.profile_name || "Default";
        $("advance").checked = profile.ui?.auto_advance !== false;
        $("saveProfile").onclick = () => {
            const name = $("profileName").value.trim(),
                key = name === profile.profile_name ? profileKey : name.replace(/[^a-zA-Z0-9_-]+/g, "_") + ".json";
            if (
                !name ||
                !Number.isInteger(number("limit")) ||
                number("limit") < 1 ||
                number("limit") > 1000000 ||
                !Number.isInteger(number("bins")) ||
                number("bins") < 32 ||
                number("bins") > 2000
            ) {
                $("settingsStatus").textContent =
                    "Enter a profile name, 1–1,000,000 events and 32–2,000 histogram bins.";
                return;
            }
            if (key !== profileKey && library.profiles[key]) {
                $("settingsStatus").textContent = "Choose a unique profile name.";
                return;
            }
            library.profiles[key] = {
                ...profile,
                profile_name: name,
                ui: { ...profile.ui, auto_advance: $("advance").checked, theme_mode: root.dataset.mode },
                calibration: {
                    ...profile.calibration,
                    max_events_for_analysis: number("limit"),
                    n_bins_for_plots: number("bins"),
                },
            };
            if (saveProfile(key)) location.replace("/settings?saved=1");
            else $("settingsStatus").textContent = "Could not save in this browser.";
        };
        if (location.search === "?saved=1") $("settingsStatus").textContent = "Profile saved.";
    }
    if (!page && history.length) {
        $("recent").hidden = false;
        for (const saved of history) {
            const button = text("button", saved.name);
            button.append(text("small", saved.kind + " · " + saved.created_at?.replace("T", " ")));
            button.title = "Download calibration JSON";
            button.onclick = () => download(new Blob([JSON.stringify(saved, null, 2)], { type: "application/json" }), saved.name + ".json");
            document.querySelector(".recent-list").append(button);
        }
        $("forget").onclick = () => {
            write("rx-recent", [], true);
            $("recent").hidden = true;
        };
    }
    if (!stages.length) return;
    const memoryKey = "rx-cards-" + profileKey + "-" + page;
    const remembered = read(memoryKey, {}, true);
    for (const stage of stages) {
        stage.open = remembered[stage.id] ?? (stage.open || profile.ui?.collapse_calibration_cards === false);
        stage.ontoggle = () => {
            remembered[stage.id] = stage.open;
            write(memoryKey, remembered, true);
            if (!stage.dataset.state) stage.querySelector(".state").textContent = stage.open ? "Active" : "";
        };
        if (stage.open) stage.querySelector(".state").textContent = "Active";
    }
    function state(id, kind = "", message = "") {
        const stage = $(id);
        if (!stage) return;
        stage.dataset.state = kind;
        stage.querySelector("small").textContent = message;
        const notice = stage.querySelector(".notice");
        const warn = kind === "warn" || kind === "error";
        notice.hidden = !warn;
        notice.textContent = warn ? message : "";
        stage.querySelector(".state").textContent =
            { done: "✓ Completed", warn: "Review", error: "Check inputs", busy: "Working…" }[kind] ||
            (stage.open ? "Active" : "");
        if (warn) stage.open = true;
    }
    function show(id, forced = false) {
        if (!forced && profile.ui?.auto_advance === false) return;
        const stage = $(id);
        stage.open = true;
        stage.scrollIntoView({
            block: "start",
            behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
        });
    }
    function action(id, stage, handler, event = "click") {
        const button = $(id);
        if (!button) return;
        button.addEventListener(event, async () => {
            const saved = stages.map((card) => card.inert);
            stages.forEach((card) => (card.inert = true));
            button.setAttribute("aria-busy", "true");
            state(stage, "busy");
            try {
                await handler();
            } catch (error) {
                state(stage, "error", error.message || "Check the inputs and try again.");
                show(stage, true);
            } finally {
                if ($(stage).dataset.state === "busy") state(stage);
                button.removeAttribute("aria-busy");
                stages.forEach((card, i) => (card.inert = saved[i]));
            }
        });
    }
    async function request(url, body, headers) {
        const response = await fetch(url, { method: "POST", body, headers });
        const data = await response.json().catch(() => null);
        if (!response.ok || !data)
            throw Error(data?.error || "Unable to process this request. Check the file size and server.");
        return data;
    }
    const api = (name, body = {}) =>
        request("/api/workspace/" + name, JSON.stringify({ tokens, ...body }), {
            "Content-Type": "application/json",
        });
    function metrics(parent, values) {
        const group = text("div", "", "metrics");
        for (const [key, value] of Object.entries(values)) {
            const box = document.createElement("div");
            box.append(text("small", key), text("strong", value));
            group.append(box);
        }
        parent.append(group);
    }
    function invalidate() {
        record = null;
        if ($("saveRecord")) $("saveRecord").disabled = true;
        $("diagnostics")?.replaceChildren();
        if ($("empty")) $("empty").hidden = false;
        all("#pairs tr").forEach((row) => (row.lastChild.textContent = "—"));
        state("quality");
        state("save");
    }
    function clearPeaks() {
        invalidate();
        confirmed = false;
        markers = [];
        analysis = null;
        gate = null;
        $("distribution")?.replaceChildren();
        $("pairs")?.replaceChildren();
        if ($("peakTools")) $("peakTools").hidden = true;
        if ($("gateInputs")) $("gateInputs").hidden = true;
        state("detect");
        state("assign");
    }
    function clearDownloads() {
        $("downloads")?.replaceChildren();
        state("export");
    }
    const gating = page === "fcs-gating" && window.setupGating({ $, api, action, state, populate, download });
    function populate(select, channels, initial) {
        select.replaceChildren(...channels.map((channel) => new Option(channel, channel)));
        select.value = initial || channels[0];
    }
    if ($("files")) {
        const chooser = $("files").closest(".chooser");
        for (const type of ["dragover", "drop"]) {
            window.addEventListener(type, (event) => {
                if (!event.dataTransfer.types.includes("Files")) return;
                event.preventDefault();
                const accepted = chooser.contains(event.target) && !$("files").closest("[inert]");
                event.dataTransfer.dropEffect = accepted ? "copy" : "none";
                if (type !== "drop" || !accepted) return;
                const files = event.dataTransfer.files;
                if ((!$("files").multiple && files.length !== 1) || ![...files].every(file => /\.fcs$/i.test(file.name))) {
                    state("upload", "error", $("files").multiple ? "Drop FCS files only." : "Drop one FCS file.");
                    return;
                }
                $("files").files = files;
                $("files").dispatchEvent(new Event("change"));
            });
        }
    }
    if ($("columns")) {
        for (const id of ["selectAll", "deselectAll"]) {
            $(id).onclick = () => {
                for (const box of all("#columns input")) box.checked = id === "selectAll";
                clearDownloads();
            };
        }
        $("columns").onchange = clearDownloads;
        if ($("drop")) $("drop").onchange = clearDownloads;
    }
    action(
        "files",
        "upload",
        async () => {
            const files = [...$("files").files];
            if (gating) gating.reset();
            tokens = [];
            clearPeaks();
            clearDownloads();
            state("records");
            info = null;
            $("fileInfo").replaceChildren();
            $("columns")?.replaceChildren();
            $("keywords")?.replaceChildren();
            if (!files.length || files.length > 100) throw Error("Choose 1–100 FCS recordings.");
            const staged = [];
            for (const file of files) {
                state("upload", "busy", file.name);
                const upload = await request("/api/uploads/stream", file, {
                    "X-RosettaX-Filename": encodeURIComponent(file.name),
                });
                staged.push(upload.token);
            }
            if (gating && files.length > 1) {
                info = await api("gate-inspect", { tokens: staged });
                tokens = staged;
                const count = info.events.toLocaleString();
                metrics($("fileInfo"), { Recordings: files.length, Events: count, "Shared channels": info.channels.length });
                state("upload", "done", files.length + " recordings · " + count + " events");
                gating.open(info.channels, files, staged);
                show("population");
                return;
            }
            info = await api("inspect", { tokens: staged });
            tokens = staged;
            const names = files.map((file) => file.name).join(", ");
            const count = info.events.toLocaleString();
            metrics($("fileInfo"), {
                "First recording": files[0].name,
                Instrument: info.instrument || "Unknown",
                Events: count,
                Channels: info.channels.length,
            });
            state("upload", "done", names + " · " + count + " events" + (files.length > 1 ? " in first file" : ""));
            if ($("channel")) {
                const signal = info.defaults?.[0] || info.channels.find((c) => /ssc|lals|scatter/i.test(c));
                const marker = info.defaults?.[1] || info.channels.find((c) => /530|fitc|green|grn|fl1/i.test(c));
                populate($("channel"), info.channels, scatter || visual ? signal : marker);
                if ($("other")) populate($("other"), info.channels, marker || info.channels[1]);
            }
            if ($("columns"))
                for (const channel of info.channels) {
                    const field = text("label", "", "check"),
                        box = document.createElement("input");
                    box.type = "checkbox";
                    box.value = channel;
                    box.checked = true;
                    field.append(box, channel);
                    $("columns").append(field);
                }
            if ($("keywords")) {
                for (const [heading, items] of [
                    ["Acquisition", info.keywords],
                    ["Detector metadata", info.detectors],
                ]) {
                    const container = text("div", "", "scroll"),
                        table = document.createElement("table");
                    for (const [key, value] of Object.entries(items)) {
                        const row = table.insertRow();
                        row.insertCell().textContent = key;
                        row.insertCell().textContent = typeof value === "object" ? JSON.stringify(value) : value;
                    }
                    container.append(table);
                    $("keywords").append(text("h3", heading), container);
                }
                state("metadata", "done", info.version + " · " + info.channels.length + " channels");
            }
            if (gating) gating.open(info.channels, files, staged);
            show(stages[1].id);
        },
        "change",
    );
    function syncMethod() {
        if (!$("method")) return;
        const method = $("method").value;
        $("count").closest("label").hidden = ["manual", "mix"].includes(method);
        $("other").closest("label").hidden = !(
            method === "mix" ||
            method.startsWith("Rosetta") ||
            method.endsWith("2D")
        );
        $("analyze").textContent = $("method").value === "manual" ? "Show histogram" : "Detect peaks";
    }
    syncMethod();
    all("#detect .fields input:not(#lo,#hi),#detect select").forEach((element) =>
        element.addEventListener("input", () => {
            clearPeaks();
            syncMethod();
        }),
    );
    if ($("model")) {
        const syncModel = () => {
            const shell = $("model").value === "shell";
            for (const id of ["core", "shell", "thickness"]) $(id).closest("label").hidden = !shell;
            $(scatter ? "particle_refractive_index" : "particle").closest("label").hidden = shell;
        };
        $("model").onchange = syncModel;
        syncModel();
    }
    action(
        "presetName",
        "assign",
        async () => {
            const name = $("presetName").value;
            $("preset").textContent = name;
            if (name === "Generic detector") return;
            const values = await api("preset", { name });
            for (const [key, value] of Object.entries(values)) if (value != null) $(key).value = value;
        },
        "change",
    );
    for (const input of all("#geometry input"))
        input.addEventListener("input", () => {
            if (!/^(detector_|blocker_|wavelength_)/.test(input.id)) return;
            $("presetName").value = "Generic detector";
            $("preset").textContent = "Custom geometry uses generic angular weighting.";
        });
    function changedPeaks() {
        confirmed = false;
        invalidate();
        $("pairs")?.replaceChildren();
        if ($("confirm").disabled) {
            gateChanged();
            return;
        }
        state("assign");
        state(
            "detect",
            markers.length < 2 ? "warn" : "",
            markers.length < 2
                ? "Add at least two peaks in the histogram."
                : markers.length + " peaks · Confirm after review",
        );
    }
    function peakInputs() {
        $("peaks").replaceChildren();
        markers.forEach((position, index) => {
            const label = text("label", String(index + 1), "peak");
            label.dataset.point = index;
            const input = document.createElement("input");
            input.type = "number";
            input.step = "any";
            input.value = position;
            const remove = text("button", "×");
            remove.setAttribute("aria-label", "Remove peak " + (index + 1));
            remove.onclick = () => {
                markers.splice(index, 1);
                analysis.references.splice(index, 1);
                analysis.included.splice(index, 1);
                changedPeaks();
                peakInputs();
                redraw();
            };
            input.onchange = () => {
                const value = input.valueAsNumber;
                if (!Number.isFinite(value) || value < gate[0] || value > gate[1]) {
                    input.value = markers[index];
                    state("detect", "warn", "Choose a signal inside the current gate.");
                    return;
                }
                markers[index] = value;
                changedPeaks();
                redraw();
            };
            label.append(input, remove);
            $("peaks").append(label);
        });
    }
    async function analyze(interval = null) {
        if (!tokens.length) throw Error("Upload an FCS recording first.");
        clearPeaks();
        const channel = $("channel").value,
            other = $("other")?.closest("label").hidden ? null : $("other")?.value,
            method = $("method")?.value;
        const data = await api("analyze", {
            channel,
            other,
            scattering: scatter,
            method,
            count: $("count") ? number("count") : null,
            bins: number("bins"),
            limit: number("limit"),
            gate: interval,
        });
        analysis = data;
        analysis.included = [];
        gate = interval || [...data.bounds];
        markers = data.peaks;
        const area = $("distribution");
        metrics(area, {
            "Events read": data.total.toLocaleString(),
            "Positive signal": data.positive.toLocaleString(),
            "Inside gate": data.selected.toLocaleString(),
        });
        $("lo").value = gate[0];
        $("hi").value = gate[1];
        const mix = !visual && !["auto", "manual"].includes(method);
        $("gateInputs").hidden = mix;
        if (!visual) {
            $("peakTools").hidden = false;
            peakInputs();
            if (scatter) {
                for (const input of all("#geometry input")) {
                    input.value =
                        data.optics[input.id] ??
                        profile.optics?.[input.id] ??
                        profile.particle_model?.[input.id] ??
                        input.defaultValue;
                }
                $("presetName").value = data.optics.detector_configuration_preset || "Generic detector";
                $("preset").textContent =
                    data.optics.detector_configuration_preset || "No optical preset. Check each profile value.";
            }
            changedPeaks();
            if (!markers.length && method !== "manual")
                state(
                    "detect",
                    "warn",
                    data.warning || "No peaks detected. Review the detector channels or add peaks manually.",
                );
            else if (data.warning) state("detect", "warn", data.warning);
            else if (method === "auto" && markers.length < number("count"))
                state(
                    "detect",
                    "warn",
                    `Found ${markers.length} of ${number("count")} requested peaks. Check the gate and assignments.`,
                );
        } else state("detect", "done", channel + " · " + data.selected.toLocaleString() + " events in gate");
        redraw = chart(area, {
            name: "Signal histogram",
            points: data.centers.map((v, i) => [v, data.counts[i]]),
            histogram: true,
            xTitle: channel + " (a.u.)",
            yTitle: "Events per log-spaced bin",
            logX: true,
            logY: profile.calibration?.histogram_yscale !== "linear",
            markers: visual ? null : markers,
            gate: mix ? null : gate,
            bounds: data.bounds,
            onMove: (kind, index, value) => {
                if (kind === "gate") {
                    $(index ? "hi" : "lo").value = value;
                    gateChanged();
                } else {
                    all("#peaks input")[index].value = value;
                    changedPeaks();
                }
            },
            onAdd: visual
                ? null
                : (value) => {
                      if (value < gate[0] || value > gate[1] || markers.length >= 128) return;
                      analysis.references[markers.length] = null;
                      markers.push(value);
                      changedPeaks();
                      peakInputs();
                      redraw();
                  },
        });
        if (data.cloud?.length) {
            area.append(
                text(
                    "p",
                    `${data.cloud.length.toLocaleString()} paired events before gating. Nonpositive values are hidden on logarithmic axes.`,
                ),
            );
            chart(area, {
                name: "Event cloud",
                cloud: true,
                points: data.cloud,
                xTitle: channel + " (a.u.)",
                yTitle: other + " (a.u.)",
                logX: true,
                logY: true,
            });
        }
    }
    function gateChanged() {
        confirmed = false;
        invalidate();
        state("assign");
        state(
            "detect",
            "warn",
            "Apply or reset the gate before continuing. Repeating detection clears reference assignments.",
        );
        $("confirm")?.setAttribute("disabled", "");
    }
    for (const input of all("#lo,#hi")) input.oninput = gateChanged;
    for (const id of ["analyze", "gate", "resetGate"])
        action(id, "detect", async () => {
            const interval = id === "gate" ? [number("lo"), number("hi")] : null;
            if (
                interval &&
                (!interval.every(Number.isFinite) ||
                    interval[0] >= interval[1] ||
                    interval[0] < analysis.bounds[0] ||
                    interval[1] > analysis.bounds[1])
            )
                throw Error("Enter increasing gate limits inside the signal range.");
            await analyze(interval);
            $("confirm")?.removeAttribute("disabled");
        });
    action("confirm", "detect", async () => {
        if (
            markers.length < 2 ||
            new Set(markers).size !== markers.length ||
            markers.some((v) => !Number.isFinite(v) || v < gate[0] || v > gate[1])
        )
            throw Error("Confirm at least two distinct peaks inside the gate.");
        const ordered = markers
            .map((value, i) => [value, analysis.references[i], analysis.included[i]])
            .sort((a, b) => a[0] - b[0]);
        markers.splice(0, markers.length, ...ordered.map((pair) => pair[0]));
        analysis.included = ordered.map((pair) => pair[2]);
        analysis.references = ordered.map((pair) => pair[1]);
        peakInputs();
        redraw();
        if (!confirmed) {
            $("pairs").replaceChildren();
            if ($("ladder")) $("ladder").value = "";
            for (const [index, [position, reference]] of ordered.entries()) {
                const row = $("pairs").insertRow();
                row.dataset.point = index;
                row.innerHTML =
                    '<td><input aria-label="Include peak" type="checkbox" checked></td><td><input aria-label="Measured signal" type="number" step="any"></td><td><input aria-label="Reference" type="number" step="any"></td><td>—</td>';
                const [include, signal, target] = row.querySelectorAll("input");
                signal.value = position;
                target.value = reference ?? "";
                target.oninput = () => {
                    analysis.references[index] = target.value;
                };
                include.checked = analysis.included[index] ?? (!scatter || !!reference);
                include.oninput = () => {
                    analysis.included[index] = include.checked;
                };
                signal.oninput = () => {
                    if (signal.valueAsNumber > 0) {
                        markers[index] = signal.valueAsNumber;
                        all("#peaks input")[index].value = markers[index];
                        redraw();
                    }
                };
            }
            confirmed = true;
        }
        state("detect", "done", markers.length + " peaks · " + $("channel").value);
        show("assign");
    });
    if ($("ladder"))
        $("ladder").onchange = () => {
            const values = JSON.parse($("ladder").value || "[]");
            all("#pairs tr").forEach(
                (row, i) => (row.cells[2].firstChild.value = analysis.references[i] = values[i] ?? ""),
            );
            if (values.length !== markers.length)
                state("assign", "warn", "Check the ladder length against your peak count.");
        };
    for (const id of ["assign", "references"])
        $(id)?.addEventListener("input", () => {
            invalidate();
            state(id);
        });
    if ($("export")) $("export").oninput = clearDownloads;
    if ($("records"))
        $("records").oninput = () => {
            clearDownloads();
            state("records");
        };
    document.addEventListener("pointerover", (event) => {
        const point = event.target.closest(".peak,tr[data-point]");
        if (point) highlight(point.dataset.point);
    });
    document.addEventListener("pointerout", (event) => {
        if (event.target.closest(".peak,tr[data-point]")) highlight(null);
    });
    function review(data, indices, excluded = 0) {
        const { points, labels, slope, intercept, score, residuals, intervals } = data;
        record = data.record;
        const area = $("diagnostics");
        area.replaceChildren();
        $("empty").hidden = true;
        const values = points.map(([x, y], i) => [x, y, indices[i] ?? i]);
        const references = scatter
            ? record.payload.reference_table.map((item) =>
                  Number(
                      item.particle_diameter_nm ??
                          Number(item.core_diameter_nm) + 2 * Number(item.shell_thickness_nm),
                  ),
              )
            : points.map((pair) => 10 ** pair[1]);
        const range = format(Math.min(...references)) + " – " + format(Math.max(...references));
        metrics(area, {
            Included: points.length,
            Excluded: excluded,
            "R²": score.toFixed(5),
            "Fit slope": format(slope),
            Intercept: format(intercept),
            [scatter ? "Diameters (nm)" : "Reference range"]: range,
        });
        const warning =
            record.payload.warnings?.join(" ") ||
            (points.length === 2
                ? "Two points cannot establish curvature."
                : slope <= 0
                  ? "Check peak order and reference assignments."
                  : "");
        area.append(
            text(
                "p",
                warning || "Check peak order and residual trends. R² alone cannot verify the assignments.",
                warning ? "caution" : "",
            ),
        );
        area.append(
            text(
                "p",
                intervals
                    ? "Bars show pointwise 95% confidence intervals for the mean fit under independent, equal-variance Gaussian residuals."
                    : "No mean-response interval is available for this fit.",
            ),
        );
        const onSelect = (index) => {
            const row = all("#pairs tr")[index];
            if (row) {
                $("assign").open = true;
                row.cells[2].firstChild.focus();
            }
            highlight(String(index));
        };
        chart(area, {
            points: values,
            xTitle: labels[0],
            yTitle: labels[1],
            name: "Calibration fit",
            line: (x) => slope * x + intercept,
            errors: intervals,
            onSelect,
        });
        chart(area, {
            points: values.map(([x, , index], i) => [x, residuals[i], index]),
            xTitle: labels[0],
            yTitle: "Residual · " + labels[1],
            name: "Fit residuals",
            residual: true,
            onSelect,
        });
        indices.forEach((index, i) => (all("#pairs tr")[index].lastChild.textContent = format(residuals[i])));
        const next = text("button", "Review complete →", "primary");
        next.onclick = () => {
            state("quality", "done", "R² " + score.toFixed(5) + " · " + points.length + " standards");
            show("save", true);
        };
        area.append(next);
        if (page === "fluorescence") {
            const explore = text("a", "Explore fit and residuals ↗");
            explore.href = "/studio/fluorescence#workspace";
            explore.target = "_blank";
            explore.rel = "noopener";
            explore.onclick = (event) => {
                event.preventDefault();
                if (!write("rx-current", record, true)) {
                    state(
                        "quality",
                        "warn",
                        "Enable session storage or open the downloaded JSON in the fit explorer.",
                    );
                    return;
                }
                const tab = window.open(explore.href, "_blank");
                if (tab) tab.opener = null;
                else state("quality", "warn", "Allow new tabs to open the fit explorer.");
            };
            area.append(explore);
        }
        state("quality", warning ? "warn" : "", warning || "R² " + score.toFixed(5) + " · Review the residuals");
        $("saveRecord").disabled = false;
        show("quality");
    }
    action("fit", "assign", async () => {
        invalidate();
        if (!confirmed) throw Error("Review and confirm your peaks first.");
        const pairs = [],
            excluded = [],
            indices = [];
        all("#pairs tr").forEach((row, i) => {
            const [include, signal, target] = row.querySelectorAll("input");
            const pair = [signal.valueAsNumber, target.valueAsNumber];
            if (include.checked) {
                if (!pair.every((value) => value > 0) || pair[0] < gate[0] || pair[0] > gate[1])
                    throw Error("Enter positive references and in-gate signals for every included row.");
                pairs.push(pair);
                indices.push(i);
            } else excluded.push(pair);
        });
        if (pairs.length < 2) throw Error("Include at least two standards.");
        const optics = Object.fromEntries(all("#geometry input").map((input) => [input.id, input.valueAsNumber]));
        const data = await api("fit", {
            pairs,
            excluded,
            channel: $("channel").value,
            output: $("output").value,
            name: $("name").value.trim() || page,
            kind: page,
            gate,
            preset: $("presetName")?.value,
            model: $("model")?.value,
            method: $("method").value,
            limit: number("limit"),
            optics,
            zero: $("zero")?.checked,
        });
        review(data, indices, excluded.length);
        state("assign", "done", pairs.length + " included · " + excluded.length + " excluded");
    });
    async function readRecord(file) {
        const { jsonLimit, jsonLabel } = document.documentElement.dataset;
        if (!file || file.size > Number(jsonLimit)) throw Error("Choose a calibration JSON up to " + jsonLabel + ".");
        const data = JSON.parse(await file.text());
        if (data.schema !== "rosettax_calibration_v1") throw Error("Choose a saved RosettaX calibration JSON.");
        const payload = data.payload;
        if (!["fluorescence", "scattering"].includes(payload?.calibration_type))
            throw Error("Choose a fluorescence or scattering calibration.");
        return { filename: file.name, record: data };
    }
    action("transfer", "references", async () => {
        invalidate();
        const selected = await Promise.all([
            readRecord($("primary").files[0]),
            readRecord($("secondary").files[0]),
        ]);
        const data = await api("transfer", { records: selected, name: $("name").value });
        review(data, []);
        state("references", "done", selected.map((item) => item.filename).join(" → "));
    });
    action("saveRecord", "save", async () => {
        if (!record) throw Error("Create a fit first.");
        const name = record.name.replace(/[^\w.-]/g, "_") + ".json";
        download(new Blob([JSON.stringify(record, null, 2)], { type: "application/json" }), name);
        const recent = [record, ...history.filter((item) => item.name !== record.name)].slice(0, 5);
        const stored = record.kind && write("rx-recent", recent, true);
        state("save", "done", name + (stored ? " · Available in this tab" : ""));
    });
    function showRecords() {
        $("recordInfo").replaceChildren();
        for (const {
            filename,
            record: { payload },
        } of records)
            $("recordInfo").append(
                text("p", filename + " · " + payload.source_channel + " · " + payload.calibration_type),
            );
        $("target").hidden = !records.some((item) => item.record.payload.calibration_type === "scattering");
    }
    if (page === "calibrate") {
        const index = new URLSearchParams(location.search).get("recent");
        if (index !== null && history[index]?.payload) {
            records = [{ filename: history[index].name + ".json", record: history[index] }];
            showRecords();
        }
    }
    action(
        "recordsInput",
        "records",
        async () => {
            records = [];
            showRecords();
            records = await Promise.all([...$("recordsInput").files].map(readRecord));
            showRecords();
        },
        "change",
    );
    action("continue", "records", async () => {
        if (!records.length) throw Error("Choose a saved JSON file.");
        if (!info) throw Error("Upload your recordings first.");
        if (records.some((item) => !info.channels.includes(item.record.payload.source_channel)))
            throw Error("A source channel is missing from this recording.");
        state("records", "done", records.map((item) => item.filename).join(", "));
        show("export");
    });
    action("runExport", "export", async () => {
        $("downloads").replaceChildren();
        if (!tokens.length) throw Error("Choose FCS files first.");
        if (page === "calibrate" && !records.length) throw Error("Choose a saved calibration.");
        const columns = all("#columns input:checked").map((box) => box.value);
        if (page === "fcs-slicer" && !columns.length) throw Error("Select at least one channel.");
        const target = Object.fromEntries(all("#target input").map((input) => [input.id, input.valueAsNumber]));
        target.model = $("model")?.value;
        const data = await api({ calibrate: "apply", "fcs-slicer": "slice", "fcs-merge": "merge" }[page], {
            columns,
            records,
            target,
            drop: $("drop")?.checked,
        });
        for (const file of data.downloads) {
            const archive = page === "fcs-slicer" && file.name.endsWith(".zip");
            const a = text("a", archive ? "Download all sliced FCS files (ZIP)" : "Download " + file.name, "primary");
            a.href = file.href;
            a.download = file.name;
            $("downloads").append(a);
        }
        state(
            "export",
            data.warnings.length ? "warn" : "done",
            data.warnings.join(" ") || "Downloads ready · Available for one hour",
        );
    });
})();
