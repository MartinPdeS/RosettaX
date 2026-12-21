(() => {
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
        slots.forEach((surface, index) => {
            const canvas = document.createElement("canvas");
            canvas.setAttribute("aria-hidden", "true");
            surface.append(canvas);
            const ctx = canvas.getContext("2d");

            const colors = ["#6fbcff", "#35f1e7", "#bc9aff"];
            const ink = colors[index];
            const gradient = (g, colors) => {
                colors.forEach((color, i) => g.addColorStop(i / (colors.length - 1), color));
                return g;
            };
            function dot(x, y, r, fill) {
                ctx.beginPath();
                ctx.arc(x, y, r, 0, Math.PI * 2);
                ctx.fillStyle = fill;
                ctx.fill();
            }
            function bloom(x, y, rx, ry, color) {
                ctx.save();
                ctx.translate(x, y);
                ctx.scale(rx, ry);
                dot(
                    0,
                    0,
                    1,
                    gradient(ctx.createRadialGradient(0, 0, 0, 0, 0, 1), [color, color.slice(0, 7) + "00"]),
                );
                ctx.restore();
            }
            function stroke(path, color, width) {
                ctx.strokeStyle = color;
                ctx.lineWidth = width;
                ctx.stroke(path);
            }
            function line(x, y, endX, endY, color, width = 1) {
                const path = new Path2D();
                path.moveTo(x, y);
                path.lineTo(endX, endY);
                stroke(path, color, width);
            }
            // Keep the decorative point clouds stable through resizes.
            let seed;
            function random() {
                seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
                return seed / 4294967296;
            }
            const normal = () => random() + random() + random() + random() - 2;
            function peaks(t, phase) {
                return [0.13, 0.3, 0.49, 0.68, 0.86].reduce((sum, x, i) => {
                    const d = (t - x - Math.sin(phase * 3 + i) * 0.013) / (0.032 + i * 0.003);
                    return (
                        sum +
                        (0.78 + 0.22 * Math.cos(i * 1.35 + phase * 4)) *
                            [0.36, 0.63, 1, 0.84, 0.48][i] *
                            Math.exp(-d * d)
                    );
                }, 0);
            }
            function ridges(x, y, w, h, depth, count, palette) {
                const paint = gradient(ctx.createLinearGradient(x, y, x + w, y), palette);
                for (let i = 0; i < count; i++) {
                    const t = i / (count - 1);
                    const path = new Path2D();
                    for (let j = 0; j <= 360; j++) {
                        const u = j / 360;
                        path.lineTo(
                            x + w * u + depth * (0.5 - t) * 0.64,
                            y + t * depth - h * peaks(u, t) - u * h * 0.19,
                        );
                    }
                    ctx.globalAlpha = 0.35 + 0.64 * t;
                    stroke(path, paint, 1.55);
                    path.closePath();
                    ctx.fillStyle = "#09234172";
                    ctx.fill(path);
                    ctx.globalAlpha = 1;
                }
            }
            function paint() {
                const w = canvas.clientWidth,
                    h = canvas.clientHeight;
                if (!w || !h) return;
                seed = 5345;
                const resolution = Math.min(Math.max(1.5, devicePixelRatio || 1), 2);
                canvas.width = Math.round(w * resolution);
                canvas.height = Math.round(h * resolution);
                const width = 360,
                    height = 136;
                const scale = Math.min(canvas.width / width, canvas.height / height);
                ctx.setTransform(
                    scale,
                    0,
                    0,
                    scale,
                    (canvas.width - width * scale) / 2,
                    (canvas.height - height * scale) / 2,
                );
                bloom(196, 92, 239, 125, ink + "39");
                const grid = "#96cbff18";
                for (let i = -6; i < 21; i++) line(i * 24, -12, i * 24, 150, grid, 0.7);
                for (let i = 0; i < 7; i++) line(-120, i * 24, 480, i * 24, grid, 0.7);
                if (index === 0) {
                    ridges(12, 94, 336, 78, 32, 9, ["#3695ff", "#5bffff", "#71aaff"]);
                } else if (index === 1) {
                    for (let i = 0; i < 2600; i++) {
                        const k = Math.floor(random() * 4);
                        const x = normal() * 30,
                            y = normal() * 16;
                        dot(64 + k * 76 + x, 105 - 24 * k + y - x * 0.18, random() * 1.6 + 0.38, ink + "7d");
                    }
                } else {
                    const accent = "#59ddff";
                    const band = new Path2D("M35 87L325 22L325 56L35 116Z");
                    ctx.fillStyle = gradient(ctx.createLinearGradient(166, 40, 179, 93), [
                        ink + "24",
                        accent + "12",
                    ]);
                    ctx.fill(band);
                    for (let i = 0; i < 6; i++) {
                        const x = 35 + 58 * i,
                            y = 87 - 13 * i,
                            z = 116 - 12 * i;
                        line(x, y, x, z, ink + "60", 1.4);
                        if (i < 5) {
                            line(x, y, x + 58, y - 13, ink, 2.3);
                            line(x, z, x + 58, z - 12, accent, 2.3);
                        }
                    }
                    for (let i = 0; i < 6; i++) {
                        const x = 35 + 58 * i,
                            y = 87 - 13 * i,
                            z = 116 - 12 * i;
                        dot(x, y, 6, ink);
                        dot(x, z, 5.5, accent);
                        dot(x, z, 3, "#12345c");
                        bloom(x, y, 17, 17, "#b377ff6a");
                    }
                }
            }
            new ResizeObserver(paint).observe(canvas);
        });
    };
    renderMethods();
    if (!document.body?.classList.contains("rx")) {
        new MutationObserver(renderMethods).observe(document.documentElement, { subtree: true, childList: true });
    }
})();
