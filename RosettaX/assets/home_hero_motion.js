(() => {
    const motionAllowed = matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)");
    const framesPerSecond = 60;
    const clipUrl = new URL("home-scatter-drift.webm", document.currentScript.src);

    function attachDispersion(banner, entry) {
        const clip = document.createElement("video");
        clip.className = "home-hero-motion";
        clip.setAttribute("aria-hidden", "true");
        clip.muted = true;
        clip.playsInline = true;
        clip.preload = "auto";
        let pointerY = null;
        let frame = 0;
        let position = 0;
        let previousTick = null;

        // The paused clip stores compact-to-dispersed states.
        // Allow one seek at a time and always use the latest pointer position.
        function update(now) {
            frame = 0;
            if (!motionAllowed.matches || !banner.isConnected) {
                position = 0;
                previousTick = null;
                clip.classList.remove("is-ready");
                return;
            }
            if (!Number.isFinite(clip.duration) || clip.seeking) return;
            const bounds = banner.getBoundingClientRect();
            const amount = pointerY === null ? 0 : Math.max(0, Math.min(1, (bounds.bottom - pointerY) / bounds.height));
            const target = Math.round(amount * (Math.round(clip.duration * framesPerSecond) - 1));
            const elapsed = previousTick === null ? 16 : now - previousTick;
            previousTick = now;
            const smoothing = pointerY === null ? 480 : 55;
            position += (target - position) * (1 - Math.exp(-elapsed / smoothing));
            const settled = Math.abs(target - position) < 1;
            if (settled) position = target;
            const time = Math.round(position) / framesPerSecond;
            if (Math.abs(clip.currentTime - time) > 0.5 / framesPerSecond) clip.currentTime = time;
            else if (clip.readyState >= 2) {
                clip.classList.toggle("is-ready", pointerY !== null || position > 0);
            }
            if (!settled && !clip.seeking) schedule();
            if (settled) previousTick = null;
        }

        function schedule() {
            if (!frame) frame = requestAnimationFrame(update);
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

        clip.addEventListener("loadeddata", schedule);
        clip.addEventListener("seeked", () => {
            if (motionAllowed.matches && (pointerY !== null || position > 0)) clip.classList.add("is-ready");
            schedule();
        });
        banner.addEventListener("pointermove", track);
        banner.addEventListener("pointerenter", track);
        banner.addEventListener("pointerleave", reset);
        clip.src = clipUrl.href;
        banner.append(clip);
        track(entry);
    }

    document.addEventListener("pointerover", event => {
        if (event.pointerType === "touch" || !motionAllowed.matches) return;
        const banner = event.target.closest(".home-hero");
        if (banner && !banner.querySelector(".home-hero-motion")) attachDispersion(banner, event);
    });
})();
