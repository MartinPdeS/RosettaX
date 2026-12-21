(() => {
    // The atlas stores every second frame from the original clip, in row-major order.
    const columns = 8;
    const frameWidth = 480;
    const frameHeight = 270;
    const atlasUrl = new URL(`home-scatter-frames.webp?v=${frameWidth}x${frameHeight}`, document.currentScript.src);
    const lastFrame = 60;
    let atlasPromise;

    function loadAtlas() {
        atlasPromise ??= (async () => {
            const atlas = new Image();
            atlas.src = atlasUrl.href;
            await atlas.decode();
            return atlas;
        })().catch(() => {
            atlasPromise = undefined;
            return null;
        });
        return atlasPromise;
    }

    const variant = document.body?.dataset.banner || "drift";
    const reduced = matchMedia("(prefers-reduced-motion: reduce)");
    // The preview overlays share the original recording's 480 × 270 coordinate system.
    function accents(ctx, phase, spread, focus) {
        const cyan = "#40ffee",
            blue = "#497bff";
        const glow = (x, y, r, color) => {
            const gradient = ctx.createRadialGradient(x, y, 0, x, y, r);
            gradient.addColorStop(0, color);
            gradient.addColorStop(1, color.slice(0, 7) + "00");
            ctx.fillStyle = gradient;
            ctx.fillRect(x - r, y - r, r * 2, r * 2);
        };
        ctx.save();
        ctx.globalCompositeOperation = "lighter";
        if (variant === "contours") {
            ctx.lineWidth = 0.48;
            ctx.strokeStyle = "#74cdf332";
            ctx.beginPath();
            for (let x = 28; x < 480; x += 26) {
                ctx.moveTo(x, 18);
                ctx.lineTo(x, 253);
            }
            for (let y = 19; y < 258; y += 26) {
                ctx.moveTo(14, y);
                ctx.lineTo(472, y);
            }
            ctx.stroke();
            for (const [x, y, a, color] of [
                [255, 154, -0.46, cyan],
                [369, 86, -0.56, "#729bff"],
            ]) {
                ctx.save();
                ctx.translate(x, y);
                ctx.rotate(a);
                const expansion = 1 + spread * 0.44;
                for (let i = 0; i < 4; i++) {
                    const rx = (48 + 11 * i) * expansion,
                        ry = (19 + 8 * i) * expansion;
                    ctx.beginPath();
                    ctx.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2);
                    ctx.strokeStyle = color + ["65", "95", "75", "42"][i];
                    ctx.lineWidth = 0.7;
                    ctx.stroke();
                    if (i === 2) {
                        const theta = phase * (x === 255 ? 1 : -1) + focus * 1.3;
                        const px = rx * Math.cos(theta),
                            py = ry * Math.sin(theta);
                        glow(px, py, 9, color + "bb");
                        ctx.fillStyle = "white";
                        ctx.beginPath();
                        ctx.arc(px, py, 1.65, 0, Math.PI * 2);
                        ctx.fill();
                    }
                }
                ctx.restore();
            }
            // Marginal curves echo the two populations in the cloud.
            const path = new Path2D();
            for (let x = 118; x <= 466; x++) {
                const width = 30 + spread * 10;
                path.lineTo(
                    x,
                    243 - 22 * Math.exp(-(((x - 255) / width) ** 2)) - 16 * Math.exp(-(((x - 369) / width) ** 2)),
                );
            }
            const ink = ctx.createLinearGradient(155, 0, 460, 0);
            ink.addColorStop(0, "#35ebff00");
            ink.addColorStop(0.35, cyan);
            ink.addColorStop(0.9, blue);
            ink.addColorStop(1, "#356aff00");
            ctx.strokeStyle = ink;
            ctx.lineWidth = 1;
            ctx.stroke(path);
        } else if (variant === "trails") {
            const tones = [cyan, "#68bdff", "#a67aff"];
            ctx.translate(307, 123);
            ctx.rotate(-0.53);
            for (let i = 0; i < 184; i++) {
                const t = ((phase / (Math.PI * 2)) * (1 + (i % 3)) + i * 0.618034 + focus * 0.13) % 1;
                const x = 540 * t - 315;
                const s = Math.sin(i * 28.2) * Math.cos(i * 13.72);
                const y = s * (49 + 30 * spread + x * x * 0.00095) + 9 * Math.sin(x * 0.021 + i + phase);
                const color = tones[x < -18 ? 0 : x > 59 ? 2 : 1];
                const size = 0.47 + (i % 8) * 0.12;
                const length = 8 + (i % 9) * 3;
                const trail = ctx.createLinearGradient(x - length, 0, x, 0);
                trail.addColorStop(0, color + "00");
                trail.addColorStop(1, color + "ab");
                ctx.beginPath();
                ctx.moveTo(x - length, y - s * x * length * 0.0019);
                ctx.lineTo(x, y);
                ctx.lineWidth = size * 0.7;
                ctx.strokeStyle = trail;
                ctx.stroke();
                if (i % 6 === 0) glow(x, y, 6, color + "99");
                ctx.fillStyle = color;
                ctx.beginPath();
                ctx.arc(x, y, size, 0, Math.PI * 2);
                ctx.fill();
            }
        } else {
            // A low ribbon follows the wave on the workflow headers.
            const wave = ctx.createLinearGradient(75, 0, 490, 0);
            wave.addColorStop(0, "#008eff00");
            wave.addColorStop(0.37, "#14f7f45a");
            wave.addColorStop(0.69, "#1fa5fe36");
            wave.addColorStop(1, "#404cff75");
            ctx.strokeStyle = wave;
            ctx.lineWidth = 0.52;
            for (let i = 0; i < 29; i++) {
                const d = i / 28;
                const offset = 14 * Math.sin(phase + d * 2) + 18 * (focus - 0.5);
                ctx.beginPath();
                ctx.moveTo(20, 206 + 72 * d);
                ctx.bezierCurveTo(168, 312 - 122 * d, 174, 138 + d * 80 + offset, 278, 207 + 18 * d + offset);
                ctx.bezierCurveTo(387, 290 - 30 * d, 400, 123 + 100 * d - offset, 500, 174 - 54 * d);
                ctx.stroke();
            }
            const t = (1 - Math.cos(phase)) * 0.5;
            glow(245 + 130 * t, 157 - 75 * t, 94, cyan + "25");
            glow(370 - 70 * t, 85 + 42 * t, 98, blue + "42");
        }
        ctx.restore();
    }

    function attachDispersion(banner) {
        const canvas = document.createElement("canvas");
        canvas.className = "home-hero-motion";
        canvas.setAttribute("aria-hidden", "true");
        const resolution = 2;
        canvas.width = frameWidth * resolution;
        canvas.height = frameHeight * resolution;
        const context = canvas.getContext("2d", { alpha: false });
        if (!context) return;
        context.scale(resolution, resolution);
        const still = new Image();
        still.src = new URL("home-scatter-cloud.png", atlasUrl).href;
        const radius = 83;
        const patch = document.createElement("canvas");
        patch.width = patch.height = 2 * radius * resolution;
        const local = patch.getContext("2d");
        local.scale(resolution, resolution);
        const falloff = local.createRadialGradient(radius, radius, 0, radius, radius, radius);
        falloff.addColorStop(0, "#000");
        falloff.addColorStop(0.35, "#000b");
        falloff.addColorStop(1, "transparent");
        let centerX = 0,
            centerY = 0,
            strength = 0;
        let visible = true,
            phase = 0;
        const active = () => !reduced.matches && visible && !document.hidden;

        let atlas;
        let pointer = null;
        let position = 0;
        let focus = 0.5;
        let pendingFrame = 0;
        let previousTick = null;

        function update(now) {
            pendingFrame = 0;
            if (!active() || !banner.isConnected) {
                position = 0;
                pointer = null;
                previousTick = null;
                canvas.classList.remove("is-ready");
                return;
            }

            if (previousTick !== null && now - previousTick < (pointer ? 16 : 39)) {
                schedule();
                return;
            }
            const bounds = banner.getBoundingClientRect();
            const clamp = (value) => Math.max(0, Math.min(1, value));
            const elapsed = previousTick === null ? 16 : Math.min(now - previousTick, 100);
            phase = (phase + (elapsed * Math.PI) / 6000) % (2 * Math.PI);
            const idle = 5 - 4.5 * Math.cos(phase);
            // Match object-fit: contain and the right-aligned canvas, including on narrow screens.
            const rect = canvas.getBoundingClientRect();
            const scale = Math.min(rect.width / frameWidth, rect.height / frameHeight);
            if (!scale) return;
            const x = pointer ? frameWidth - (rect.right - pointer.x) / scale : 0;
            const y = pointer ? (pointer.y - rect.top - (rect.height - scale * frameHeight) / 2) / scale : 0;
            const hovering = pointer && x >= 0 && x <= frameWidth && y >= 0 && y <= frameHeight;
            const targetFocus = hovering ? x / frameWidth : 0.63 - 0.16 * Math.cos(phase);
            const vertical = pointer ? clamp((bounds.bottom - pointer.y) / bounds.height) : 0;
            const target = pointer ? vertical * lastFrame * (variant === "drift" ? 0.84 : 1) : idle;
            previousTick = now;
            const ease = 1 - Math.exp(-elapsed / (pointer ? 90 : 320));
            position += (target - position) * ease;
            focus += (targetFocus - focus) * ease;
            const follow = 1 - Math.exp(-elapsed / 60);
            if (hovering) {
                centerX += (x - centerX) * (strength < 0.01 ? 1 : follow);
                centerY += (y - centerY) * (strength < 0.01 ? 1 : follow);
            }
            strength += ((hovering ? 1 : 0) - strength) * (1 - Math.exp(-elapsed / (hovering ? 100 : 230)));

            drawCloud(context, position);
            // Retain the fine detail of the full-resolution cloud near its resting position.
            if (still.naturalWidth && position < 12) {
                context.globalAlpha = 1 - position / 12;
                context.drawImage(still, 0, 0, frameWidth, frameHeight);
            }
            context.globalAlpha = 1;

            // Sample a later point in the same recorded dispersion only near the cursor.
            // Scaling about the pointer gives the local burst an outward direction.
            if (variant === "drift" && strength > 0.01) {
                local.save();
                local.clearRect(0, 0, radius * 2, radius * 2);
                local.translate(radius, radius);
                local.scale(1 + 0.085 * strength, 1 + 0.085 * strength);
                local.translate(-centerX, -centerY);
                drawCloud(local, Math.min(lastFrame, position + 11 * strength));
                local.restore();
                local.globalCompositeOperation = "destination-in";
                local.fillStyle = falloff;
                local.fillRect(0, 0, radius * 2, radius * 2);
                local.globalCompositeOperation = "source-over";
                context.globalAlpha = strength * 0.9;
                context.drawImage(patch, centerX - radius, centerY - radius, 2 * radius, 2 * radius);
                context.globalAlpha = 1;
            }
            const center = focus * frameWidth;
            const light = context.createLinearGradient(center - 75, 0, center + 75, 0);
            light.addColorStop(0, "transparent");
            light.addColorStop(0.5, "rgba(255,255,255," + (0.33 + 0.67 * strength) + ")");
            light.addColorStop(1, "transparent");
            context.globalCompositeOperation = "overlay";
            context.fillStyle = light;
            context.fillRect(0, 0, frameWidth, frameHeight);
            context.globalCompositeOperation = "source-over";
            accents(context, phase, position / lastFrame, focus);
            canvas.classList.add("is-ready");
            schedule();
        }

        function drawCloud(destination, time) {
            const index = Math.floor(time);
            for (let frame = index; frame <= Math.ceil(time); frame++) {
                const x = (frame % columns) * frameWidth;
                const y = Math.floor(frame / columns) * frameHeight;
                destination.globalAlpha = frame === index ? 1 : time - index;
                destination.drawImage(atlas, x, y, frameWidth, frameHeight, 0, 0, frameWidth, frameHeight);
            }
            destination.globalAlpha = 1;
        }

        function schedule() {
            if (atlas && active() && !pendingFrame) pendingFrame = requestAnimationFrame(update);
        }

        function track(event) {
            if (event.pointerType === "touch" || !active()) return reset();
            pointer = { x: event.clientX, y: event.clientY };
            schedule();
        }

        function reset() {
            pointer = null;
            schedule();
        }

        banner.addEventListener("pointermove", track);
        banner.addEventListener("pointerenter", track);
        banner.addEventListener("pointerleave", reset);
        banner.append(canvas);
        const sync = () => {
            previousTick = null;
            if (active()) {
                schedule();
                return;
            }
            pointer = null;
            cancelAnimationFrame(pendingFrame);
            pendingFrame = 0;
            if (reduced.matches) canvas.classList.remove("is-ready");
        };
        reduced.addEventListener("change", sync);
        document.addEventListener("visibilitychange", sync);
        const observer = new IntersectionObserver(([entry]) => {
            visible = entry.isIntersecting;
            sync();
        });
        observer.observe(banner);
        loadAtlas().then((image) => {
            if (!banner.isConnected) return;
            if (!image) {
                banner.removeEventListener("pointermove", track);
                banner.removeEventListener("pointerenter", track);
                banner.removeEventListener("pointerleave", reset);
                canvas.remove();
                return;
            }
            atlas = image;
            schedule();
        });
        return () => {
            observer.disconnect();
            reduced.removeEventListener("change", sync);
            document.removeEventListener("visibilitychange", sync);
            cancelAnimationFrame(pendingFrame);
            banner.removeEventListener("pointermove", track);
            banner.removeEventListener("pointerenter", track);
            banner.removeEventListener("pointerleave", reset);
            canvas.remove();
        };
    }

    // Dash mounts a fresh home page after navigation from calibration.
    let mounted, dispose;
    function mount() {
        const banner = document.querySelector(".home-hero-main");
        if (banner === mounted) return;
        dispose?.();
        mounted = banner;
        dispose = banner ? attachDispersion(banner) : null;
    }
    mount();
    if (!document.body?.classList.contains("rx")) {
        new MutationObserver(mount).observe(document.documentElement, { childList: true, subtree: true });
    }
})();
