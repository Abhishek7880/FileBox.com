document.addEventListener("DOMContentLoaded", () => {
    const input = document.getElementById("tool-search");
    if (!input) return;

    const categories = Array.from(document.querySelectorAll(".tool-category"));
    const noResults = document.getElementById("no-results");
    const noResultsQuery = document.getElementById("no-results-query");

    input.addEventListener("input", () => {
        const query = input.value.trim().toLowerCase();
        let anyVisible = false;

        categories.forEach((section) => {
            let sectionHasMatch = false;
            section.querySelectorAll(".tool-card").forEach((card) => {
                const matches = !query || card.dataset.search.includes(query);
                card.hidden = !matches;
                if (matches) sectionHasMatch = true;
            });
            section.hidden = !sectionHasMatch;
            if (sectionHasMatch) anyVisible = true;
        });

        noResults.hidden = anyVisible || !query;
        if (!anyVisible && query) noResultsQuery.textContent = input.value.trim();
    });
});
