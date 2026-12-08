(() => {
    const motionAllowed = window.matchMedia("(hover: hover) and (prefers-reduced-motion: no-preference)");
    const clipUrl = new URL("home-scatter-drift.webm", document.currentScript.src);

    document.addEventListener("pointerover", (event) => {
        const banner = event.target.closest(".home-hero");
        if (!banner || banner.contains(event.relatedTarget) || event.pointerType === "touch" || !motionAllowed.matches) {
            return;
        }

        let clip = banner.querySelector(".home-hero-motion");
        if (!clip) {
            clip = document.createElement("video");
            clip.className = "home-hero-motion";
            clip.setAttribute("aria-hidden", "true");
            clip.muted = true;
            clip.playsInline = true;
            clip.src = clipUrl.href;
            clip.addEventListener("playing", () => clip.classList.add("is-playing"));
            clip.addEventListener("ended", () => clip.classList.remove("is-playing"));
            banner.append(clip);
        }

        clip.currentTime = 0;
        clip.play().catch(() => clip.classList.remove("is-playing"));
    });
})();
