document.addEventListener("DOMContentLoaded", () => {
    const input = document.getElementById("tool-search");
    if (!input) return;

    const categories = Array.from(document.querySelectorAll(".tool-category"));
    const noResults = document.getElementById("no-results");
    const noResultsQuery = document.getElementById("no-results-query");
    const tabs = Array.from(document.querySelectorAll(".search-tab"));

    let activeCategory = "all";

    function applyFilter() {
        const query = input.value.trim().toLowerCase();
        let anyVisible = false;

        categories.forEach((section) => {
            const categoryMatches = activeCategory === "all" || section.dataset.category === activeCategory;
            let sectionHasMatch = false;

            section.querySelectorAll(".tool-card").forEach((card) => {
                const matches = categoryMatches && (!query || card.dataset.search.includes(query));
                card.hidden = !matches;
                if (matches) sectionHasMatch = true;
            });

            section.hidden = !sectionHasMatch;
            if (sectionHasMatch) anyVisible = true;
        });

        noResults.hidden = anyVisible || !query;
        if (!anyVisible && query) noResultsQuery.textContent = input.value.trim();
    }

    input.addEventListener("input", applyFilter);

    tabs.forEach((tab) => {
        tab.addEventListener("click", () => {
            activeCategory = tab.dataset.category;
            tabs.forEach((t) => {
                const active = t === tab;
                t.classList.toggle("is-active", active);
                t.setAttribute("aria-selected", String(active));
            });
            applyFilter();
        });
    });
});
