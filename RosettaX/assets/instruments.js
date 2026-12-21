(() => {
    if (!document.body?.classList.contains("rx")) return;
    const format = (number) => Number(number.toPrecision(4)).toString();
    const label = (value) => String(value).replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
    function download(blob, name) {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = name;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 3000);
    }
    function highlight(index) {
        document.querySelectorAll(".rx .highlight").forEach((node) => node.classList.remove("highlight"));
        if (index != null && /^\d+$/.test(index)) {
            document.querySelectorAll(`[data-point="${index}"]`).forEach((node) => node.classList.add("highlight"));
        }
    }

    // Work in plot coordinates for pointer motion. Data remain in detector units.
    function chart(parent, config) {
        const { points, xTitle, yTitle, name, markers, gate, cloud, histogram, line, errors } = config;
        const panel = document.createElement("div");
        panel.className = "chart";
        panel.innerHTML = `<div class="toolbar">
            <button data-tool="reset">Reset</button><button data-tool="zoom" aria-label="Zoom in">＋</button>
            <button data-tool="out" aria-label="Zoom out">−</button>
            <select aria-label="Horizontal scale"><option value="linear">Linear X</option><option value="log">Log X</option></select>
            <select aria-label="Vertical scale"><option value="linear">Linear Y</option><option value="log">Log Y</option></select>
            <button data-tool="limits">Limits</button><button data-tool="full">Fullscreen</button>
            <button data-tool="svg">SVG</button><button data-tool="png">PNG</button>
            </div><div class="toolbar" hidden>
            <input type="number" step="any" aria-label="X minimum"><input type="number" step="any" aria-label="X maximum">
            <input type="number" step="any" aria-label="Y minimum"><input type="number" step="any" aria-label="Y maximum">
            <button data-tool="apply">Set limits</button></div>
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 398" role="img"></svg><output></output>`;
        parent.append(panel);
        const svg = panel.querySelector("svg"),
            note = panel.querySelector("output");
        svg.setAttribute("aria-label", name);
        const [xs, ys] = panel.querySelectorAll("select");
        const limits = panel.querySelectorAll(".toolbar")[1],
            fields = [...limits.querySelectorAll("input")];
        xs.value = config.logX ? "log" : "linear";
        ys.value = config.logY ? "log" : "linear";
        const scale = (value, select) => (select.value === "log" ? Math.log10(value) : value);
        const unscale = (value, select) => (select.value === "log" ? 10 ** value : value);
        let left, right, bottom, top, drag, frame;
        const x = (value) => 100 + (780 * (scale(value, xs) - left)) / (right - left);
        const y = (value) => 334 - (300 * (scale(value, ys) - bottom)) / (top - bottom);
        const signal = (px) => unscale(left + ((px - 100) * (right - left)) / 780, xs);
        const amplitude = (py) => unscale(bottom + ((334 - py) * (top - bottom)) / 300, ys);
        const coords = (event) =>
            new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
        const id = "clip-" + name.replace(/\W/g, "");
        const hint = histogram
            ? "Pan by dragging · Ctrl + scroll to zoom · Drag markers to adjust"
            : "Pan by dragging · Ctrl + scroll to zoom";
        note.textContent = hint;
        // A persistent off-screen drawing buffer keeps dense event clouds out of the DOM.
        let canvas, gl, context, buffer;
        if (cloud) {
            canvas = document.createElement("canvas");
            canvas.width = 1560;
            canvas.height = 600;
            gl = canvas.getContext("webgl2", { preserveDrawingBuffer: true, alpha: true });
            if (gl) {
                const program = gl.createProgram();
                for (const [type, src] of [
                    [
                        gl.VERTEX_SHADER,
                        "in vec2 position;void main(){gl_Position=vec4(position,0.,1.);gl_PointSize=4.;}",
                    ],
                    [
                        gl.FRAGMENT_SHADER,
                        "precision mediump float;out vec4 color;void main(){color=vec4(.04,.44,.84,.30);}",
                    ],
                ]) {
                    const shader = gl.createShader(type);
                    gl.shaderSource(shader, "#version 300 es\n" + src);
                    gl.compileShader(shader);
                    gl.attachShader(program, shader);
                }
                gl.linkProgram(program);
                gl.useProgram(program);
                const location = gl.getAttribLocation(program, "position");
                buffer = gl.createBuffer();
                gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
                gl.enableVertexAttribArray(location);
                gl.vertexAttribPointer(location, 2, gl.FLOAT, false, 0, 0);
                gl.enable(gl.BLEND);
                gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
            } else context = canvas.getContext("2d");
        }
        function draw() {
            frame = null;
            let content = `<rect width="920" height="398" fill="white"/><defs><clipPath id="${id}"><rect x="100" y="34" width="780" height="300"/></clipPath></defs>
                <g font-family="Arial,sans-serif" fill="#365371" font-size="15">
                <text x="20" y="20" font-weight="bold">${label(yTitle)}</text>
                <text x="490" y="388" text-anchor="middle" font-weight="bold">${label(xTitle)}</text>`;
            for (let i = 0; i <= 5; i++) {
                const px = 100 + 156 * i,
                    py = 334 - i * 60;
                content += `<path stroke="#e1e9f2" d="M${px} 34V334M100 ${py}H880"/>
                    <text x="${px}" y="357" text-anchor="middle">${format(signal(px))}</text>
                    <text x="90" y="${py + 5}" text-anchor="end">${format(amplitude(py))}</text>`;
            }
            content += `</g><g clip-path="url(#${id})">`;
            if (cloud) {
                const positions = [];
                for (const [a, b] of points) {
                    const px = x(a),
                        py = y(b);
                    if (px >= 100 && px <= 880 && py >= 34 && py <= 334)
                        positions.push((px - 100) / 390 - 1, 1 - (py - 34) / 150);
                }
                if (gl) {
                    gl.clear(gl.COLOR_BUFFER_BIT);
                    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(positions), gl.DYNAMIC_DRAW);
                    gl.drawArrays(gl.POINTS, 0, positions.length / 2);
                } else {
                    context.clearRect(0, 0, 1560, 600);
                    context.fillStyle = "rgba(12,104,219,.32)";
                    for (let i = 0; i < positions.length; i += 2)
                        context.fillRect((positions[i] + 1) * 780, (1 - positions[i + 1]) * 300, 4, 4);
                }
                content += `<image x="100" y="34" width="780" height="300" href="${canvas.toDataURL()}"/>`;
            } else if (histogram) {
                const trace = points.map(([a, b]) => x(a) + "," + (b === 0 ? 334 : y(b))).join(" ");
                content += `<polygon points="${x(points[0][0])},334 ${trace} ${x(points.at(-1)[0])},334" fill="#12c4d5" fill-opacity=".16"/>
                    <polyline stroke="#077eb2" fill="none" stroke-width="2.1" points="${trace}"/>`;
            } else {
                if (line) {
                    const fitted = Array.from({ length: 301 }, (_, i) => {
                        const px = 100 + i * 2.6,
                            py = y(line(signal(px)));
                        return Number.isFinite(py) ? px + "," + py : null;
                    }).filter(Boolean);
                    content += `<polyline stroke="#326bff" fill="none" stroke-width="2.5" points="${fitted.join(" ")}"/>`;
                }
                if (config.residual)
                    content += `<path stroke="#7092b3" stroke-dasharray="6 4" d="M100 ${y(0)}H880"/>`;
                points.forEach(([a, b, index], i) => {
                    const px = x(a),
                        py = y(b);
                    if (!Number.isFinite(px + py)) return;
                    if (errors?.[i]) {
                        const [low, high] = errors[i].map(y);
                        if (Number.isFinite(low + high))
                            content += `<path stroke="#07748a" stroke-width="2" d="M${px} ${low}V${high} M${px - 6} ${low}h12 M${px - 6} ${high}h12"/>`;
                    }
                    content += `<circle data-point="${index}" cx="${px}" cy="${py}" r="7" stroke="white" stroke-width="2" fill="#009caa"><title>${format(a)}, ${format(b)}</title></circle>`;
                });
            }
            if (gate) {
                const [a, b] = gate.map(x);
                content += `<rect x="100" y="34" width="${Math.max(0, a - 100)}" height="300" fill="#092745" opacity=".14"/>
                    <rect x="${b}" y="34" width="${Math.max(0, 880 - b)}" height="300" fill="#092745" opacity=".14"/>`;
            }
            content += "</g>";
            for (const [kind, values] of [
                ["gate", gate],
                ["peak", markers],
            ]) {
                values?.forEach((value, i) => {
                    const px = x(value);
                    if (!(px >= 99 && px <= 881)) return;
                    const color = kind === "gate" ? "#9c560e" : "#254cc6";
                    const cy = kind === "gate" ? 318 : 51;
                    content += `<g data-move="${kind}" data-index="${i}" ${kind === "peak" ? 'data-point="' + i + '"' : ""}>
                    <path d="M${px} 34V334" stroke="${color}" stroke-width="2" stroke-dasharray="5 3"/>
                    <rect x="${px - 14}" y="${cy - 14}" width="28" height="28" rx="7" fill="${color}"/>
                    <text x="${px}" y="${cy + 5}" font-size="14" font-family="Arial" fill="white" text-anchor="middle">${kind === "gate" ? "↔" : i + 1}</text></g>`;
                });
            }
            svg.innerHTML = content;
            [signal(100), signal(880), amplitude(334), amplitude(34)].forEach(
                (v, i) => (fields[i].value = Number(v.toPrecision(12))),
            );
        }
        function reset() {
            let low = Infinity,
                high = -Infinity,
                min = Infinity,
                max = -Infinity;
            points.forEach(([a, b], i) => {
                const u = scale(a, xs),
                    v = scale(b, ys);
                if (histogram && Number.isFinite(u)) {
                    low = Math.min(low, u);
                    high = Math.max(high, u);
                }
                if (!Number.isFinite(u + v)) return;
                const [lower, upper] = errors?.[i] || [b, b];
                low = Math.min(low, u);
                high = Math.max(high, u);
                min = Math.min(min, Number.isFinite(scale(lower, ys)) ? scale(lower, ys) : v);
                max = Math.max(max, scale(upper, ys));
            });
            if (!Number.isFinite(low + high + min + max)) {
                xs.value = ys.value = "linear";
                note.textContent = "No positive values on this scale. Showing linear axes.";
                if (points.length) reset();
                return;
            }
            const pad = (high - low || 1) * 0.06;
            left = low - pad;
            right = high + pad;
            if (config.residual) {
                top = Math.max(Math.abs(min), Math.abs(max), 1e-10) * 1.22;
                bottom = -top;
            } else {
                bottom = histogram && ys.value === "linear" ? 0 : min - (max - min || 1) * 0.12;
                top = max + (max - min || 1) * 0.15;
            }
            draw();
        }
        function zoom(factor, px = 490, py = 184) {
            const a = (px - 100) / 780,
                b = (334 - py) / 300;
            const dx = (right - left) * (1 - factor),
                dy = (top - bottom) * (1 - factor);
            if ((right - left) * factor < 1e-15 || (top - bottom) * factor < 1e-15) return;
            left += a * dx;
            right -= (1 - a) * dx;
            bottom += b * dy;
            top -= (1 - b) * dy;
            draw();
        }
        xs.onchange = ys.onchange = reset;
        if (xTitle.startsWith("log₁₀")) {
            xs.disabled = true;
            xs.options[0].text = "log₁₀ X";
        }
        if (yTitle.startsWith("log₁₀")) {
            ys.disabled = true;
            ys.options[0].text = "log₁₀ Y";
        }
        if (config.residual) ys.disabled = true;
        svg.onwheel = (event) => {
            if (!event.ctrlKey && !event.metaKey && !panel.matches(":fullscreen")) return;
            event.preventDefault();
            const p = coords(event);
            zoom(event.deltaY > 0 ? 1.12 : 0.88, p.x, p.y);
        };
        svg.onpointerdown = (event) => {
            if (event.button !== 0) return;
            const handle = event.target.closest("[data-move]");
            drag = {
                start: coords(event),
                left,
                right,
                bottom,
                top,
                kind: handle?.dataset.move,
                index: Number(handle?.dataset.index),
                point: event.target.dataset.point,
            };
            svg.setPointerCapture(event.pointerId);
        };
        svg.onpointermove = (event) => {
            const p = coords(event),
                a = signal(p.x);
            note.textContent = `${xTitle}  ${format(a)}    ·    ${yTitle}  ${format(amplitude(p.y))}`;
            if (!drag) {
                highlight(event.target.closest("[data-point]")?.dataset.point);
                return;
            }
            const dx = p.x - drag.start.x,
                dy = p.y - drag.start.y;
            if (Math.hypot(dx, dy) < 3 && !drag.moved) return;
            drag.moved = true;
            if (drag.kind) {
                const values = drag.kind === "gate" ? gate : markers;
                const bounded = Math.min(config.bounds[1], Math.max(config.bounds[0], a));
                if (drag.kind === "gate" && (drag.index ? bounded <= gate[0] : bounded >= gate[1])) return;
                values[drag.index] = bounded;
                config.onMove(drag.kind, drag.index, bounded);
            } else {
                const shiftX = (dx * (drag.right - drag.left)) / 780,
                    shiftY = (dy * (drag.top - drag.bottom)) / 300;
                left = drag.left - shiftX;
                right = drag.right - shiftX;
                bottom = drag.bottom + shiftY;
                top = drag.top + shiftY;
            }
            if (!frame) frame = requestAnimationFrame(draw);
        };
        svg.onpointerup = (event) => {
            if (!drag) return;
            const { kind, moved, point, start } = drag;
            drag = null;
            if (!moved && !kind && point != null) config.onSelect?.(Number(point));
            else if (!moved && !kind && start.x >= 100 && start.x <= 880 && start.y >= 34 && start.y <= 334)
                config.onAdd?.(signal(start.x));
        };
        svg.onpointercancel = () => {
            drag = null;
        };
        svg.onpointerleave = () => {
            highlight(null);
            note.textContent = hint;
        };
        panel.onclick = async (event) => {
            const action = event.target.dataset.tool;
            if (action === "reset") reset();
            if (action === "zoom" || action === "out") zoom(action === "zoom" ? 0.75 : 1.33333);
            if (action === "limits") limits.hidden = !limits.hidden;
            if (action === "apply") {
                const [a, b, c, d] = fields.map((field, i) => scale(field.valueAsNumber, i < 2 ? xs : ys));
                if (!Number.isFinite(a + b + c + d) || a >= b || c >= d) {
                    note.textContent = "Enter increasing limits. Log scales require positive values.";
                    return;
                }
                [left, right, bottom, top] = [a, b, c, d];
                draw();
            }
            if (action === "full") {
                if (document.fullscreenElement) await document.exitFullscreen();
                else await panel.requestFullscreen();
            }
            if (action === "svg" || action === "png") {
                const blob = new Blob([new XMLSerializer().serializeToString(svg)], { type: "image/svg+xml" });
                if (action === "svg") download(blob, name + ".svg");
                else {
                    const image = new Image();
                    image.src = URL.createObjectURL(blob);
                    await image.decode();
                    const bitmap = document.createElement("canvas");
                    bitmap.width = 2760;
                    bitmap.height = 1194;
                    bitmap.getContext("2d").drawImage(image, 0, 0, bitmap.width, bitmap.height);
                    bitmap.toBlob((data) => download(data, name + ".png"));
                    URL.revokeObjectURL(image.src);
                }
            }
        };
        reset();
        return draw;
    }
    window.RosettaPlots = { chart, highlight, download, format };
})();
