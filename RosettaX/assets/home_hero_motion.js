(() => {
    const motionAllowed = matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)");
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

    function attachDispersion(banner, entry) {
        const canvas = document.createElement("canvas");
        canvas.className = "home-hero-motion";
        canvas.setAttribute("aria-hidden", "true");
        canvas.width = frameWidth;
        canvas.height = frameHeight;
        const context = canvas.getContext("2d", { alpha: false });
        if (!context) return;

        let atlas;
        let pointer = null;
        let position = 0;
        let focus = 0.5;
        let pendingFrame = 0;
        let previousTick = null;

        function update(now) {
            pendingFrame = 0;
            if (!motionAllowed.matches || !banner.isConnected) {
                position = 0;
                pointer = null;
                previousTick = null;
                canvas.classList.remove("is-ready");
                return;
            }

            const bounds = banner.getBoundingClientRect();
            const clamp = value => Math.max(0, Math.min(1, value));
            const target = pointer ? clamp((bounds.bottom - pointer.y) / bounds.height) * lastFrame : 0;
            // The atlas is fitted to the right of the banner, with the copy on the left.
            const width = Math.min(bounds.width, bounds.height * frameWidth / frameHeight);
            const targetFocus = pointer ? clamp(1 - (bounds.right - pointer.x) / width) : 0.5;
            const elapsed = previousTick === null ? 16 : now - previousTick;
            previousTick = now;
            const ease = 1 - Math.exp(-elapsed / (pointer ? 90 : 320));
            position += (target - position) * ease;
            focus += (targetFocus - focus) * ease;
            const settled = Math.abs(target - position) < 0.05 && Math.abs(targetFocus - focus) < 0.001;
            if (settled) {
                position = target;
                focus = targetFocus;
            }

            // Blend adjacent frames so slow pointer motion stays continuous.
            const index = Math.floor(position);
            drawFrame(index, 1);
            if (position > index) drawFrame(index + 1, position - index);
            context.globalAlpha = 1;

            // Brighten the events under the pointer without adding synthetic points.
            const center = focus * frameWidth;
            const light = context.createLinearGradient(center - 75, 0, center + 75, 0);
            light.addColorStop(0, "transparent");
            light.addColorStop(0.5, "white");
            light.addColorStop(1, "transparent");
            context.globalCompositeOperation = "overlay";
            context.fillStyle = light;
            context.fillRect(0, 0, frameWidth, frameHeight);
            context.globalCompositeOperation = "source-over";
            canvas.classList.toggle("is-ready", Boolean(pointer) || !settled);
            if (!settled) schedule();
            else previousTick = null;
        }

        function drawFrame(index, opacity) {
            const x = (index % columns) * frameWidth;
            const y = Math.floor(index / columns) * frameHeight;
            context.globalAlpha = opacity;
            context.drawImage(atlas, x, y, frameWidth, frameHeight, 0, 0, frameWidth, frameHeight);
        }

        function schedule() {
            if (atlas && !pendingFrame) pendingFrame = requestAnimationFrame(update);
        }

        function track(event) {
            if (event.pointerType === "touch" || !motionAllowed.matches) return;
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
        track(entry);
        loadAtlas().then(image => {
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
    }

    document.addEventListener("pointerover", event => {
        if (event.pointerType === "touch" || !motionAllowed.matches) return;
        const banner = event.target.closest?.(".home-hero-main");
        if (banner && !banner.querySelector(".home-hero-motion")) attachDispersion(banner, event);
    });
})();
