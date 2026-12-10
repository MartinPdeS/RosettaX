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
        let pointerY = null;
        let position = 0;
        let renderedFrame = -1;
        let pendingFrame = 0;
        let previousTick = null;

        function update(now) {
            pendingFrame = 0;
            if (!motionAllowed.matches || !banner.isConnected) {
                position = 0;
                pointerY = null;
                previousTick = null;
                canvas.classList.remove("is-ready");
                return;
            }

            const bounds = banner.getBoundingClientRect();
            const amount = pointerY === null ? 0 : Math.max(0, Math.min(1, (bounds.bottom - pointerY) / bounds.height));
            const target = amount * lastFrame;
            const elapsed = previousTick === null ? 16 : now - previousTick;
            previousTick = now;
            const smoothing = pointerY === null ? 480 : 55;
            position += (target - position) * (1 - Math.exp(-elapsed / smoothing));
            const settled = Math.abs(target - position) < 0.45;
            if (settled) position = target;

            const index = Math.round(position);
            if (index !== renderedFrame) {
                const x = (index % columns) * frameWidth;
                const y = Math.floor(index / columns) * frameHeight;
                context.drawImage(atlas, x, y, frameWidth, frameHeight, 0, 0, frameWidth, frameHeight);
                renderedFrame = index;
            }
            canvas.classList.toggle("is-ready", pointerY !== null || index > 0);
            if (!settled) schedule();
            else previousTick = null;
        }

        function schedule() {
            if (atlas && !pendingFrame) pendingFrame = requestAnimationFrame(update);
        }

        function track(event) {
            if (event.pointerType === "touch" || !motionAllowed.matches) return;
            pointerY = event.clientY;
            schedule();
        }

        function reset() {
            pointerY = null;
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
