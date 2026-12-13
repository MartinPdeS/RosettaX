// Dash mounts the index on navigation. Filter its links locally, including topic names.
document.addEventListener("input", (event) => {
    if (event.target.id !== "documentation-search") return;
    const index = event.target.closest(".rosettax-docs-index");
    const words = event.target.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
    let count = 0;
    for (const section of index.querySelectorAll(".rosettax-docs-topics section")) {
        const topic = section.querySelector("h2").textContent;
        let matches = 0;
        for (const item of section.querySelectorAll("li")) {
            const text = [topic, ...Array.from(item.querySelectorAll("span"), span => span.textContent)].join(" ").toLowerCase();
            item.hidden = !words.every(word => text.includes(word));
            if (!item.hidden) matches++;
        }
        section.hidden = matches === 0;
        count += matches;
    }
    const status = index.querySelector("#documentation-matches");
    status.textContent = !words.length ? "" : count ? `${count} ${count === 1 ? "match" : "matches"}` : "No matches. Try a shorter term or clear the search.";
});
