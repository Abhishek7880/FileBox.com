document.addEventListener("DOMContentLoaded", () => {
    const input = document.getElementById("tool-search");
    if (!input) return;

    const categories = Array.from(document.querySelectorAll(".tool-category"));
    const noResults = document.getElementById("no-results");
    const noResultsQuery = document.getElementById("no-results-query");
    const tabs = Array.from(document.querySelectorAll(".search-tab"));
    const suggestionsBox = document.getElementById("search-suggestions");
    const allCards = Array.from(document.querySelectorAll(".tool-card"));

    let activeCategory = "all";
    let activeSuggestionIndex = -1;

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

    /* ---------------- Suggestions dropdown ---------------- */
    /* Built entirely from the tool cards already in the DOM -- no separate
       data source to keep in sync. Suggests across every category
       regardless of the active tab, since it's meant as a quick global
       jump to any tool, not a preview of the filtered grid below. */

    function renderSuggestions(query) {
        suggestionsBox.innerHTML = "";
        activeSuggestionIndex = -1;

        if (!query) {
            suggestionsBox.hidden = true;
            input.setAttribute("aria-expanded", "false");
            return;
        }

        const matches = allCards.filter((card) => card.dataset.search.includes(query)).slice(0, 6);

        if (!matches.length) {
            suggestionsBox.hidden = true;
            input.setAttribute("aria-expanded", "false");
            return;
        }

        matches.forEach((card) => {
            const link = document.createElement("a");
            link.className = "search-suggestion";
            link.href = card.getAttribute("href");
            link.setAttribute("role", "option");
            // The cloned badge below loses its original .tool-card/.tool-category
            // ancestry, which is what the icon-color/shape CSS keys off of --
            // carry the same data-* over so a parallel set of selectors
            // (.search-suggestion[data-tool=...] etc.) can pick it back up.
            link.dataset.tool = card.dataset.tool;
            link.dataset.category = card.closest(".tool-category").dataset.category;

            const badge = card.querySelector(".tool-icon-badge").cloneNode(true);
            const text = document.createElement("span");
            text.className = "search-suggestion-text";

            const name = document.createElement("span");
            name.className = "search-suggestion-name";
            name.textContent = card.querySelector("h3").textContent;

            const category = document.createElement("span");
            category.className = "search-suggestion-category";
            category.textContent = link.dataset.category;

            text.append(name, category);
            link.append(badge, text);
            suggestionsBox.appendChild(link);
        });

        suggestionsBox.hidden = false;
        input.setAttribute("aria-expanded", "true");
    }

    function setActiveSuggestion(index) {
        const items = Array.from(suggestionsBox.children);
        items.forEach((item, i) => item.classList.toggle("is-active", i === index));
        if (index >= 0 && items[index]) items[index].scrollIntoView({ block: "nearest" });
        activeSuggestionIndex = index;
    }

    input.addEventListener("input", () => {
        applyFilter();
        renderSuggestions(input.value.trim().toLowerCase());
    });

    input.addEventListener("keydown", (e) => {
        const items = Array.from(suggestionsBox.children);
        if (suggestionsBox.hidden || !items.length) return;

        if (e.key === "ArrowDown") {
            e.preventDefault();
            setActiveSuggestion((activeSuggestionIndex + 1) % items.length);
        } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setActiveSuggestion((activeSuggestionIndex - 1 + items.length) % items.length);
        } else if (e.key === "Enter") {
            const target = activeSuggestionIndex >= 0 ? items[activeSuggestionIndex] : items[0];
            if (target) {
                e.preventDefault();
                window.location.href = target.getAttribute("href");
            }
        } else if (e.key === "Escape") {
            suggestionsBox.hidden = true;
            input.setAttribute("aria-expanded", "false");
        }
    });

    // Delay hiding on blur so a click on a suggestion has time to register
    // (blur fires before click otherwise, hiding the target mid-click).
    input.addEventListener("blur", () => {
        setTimeout(() => {
            suggestionsBox.hidden = true;
            input.setAttribute("aria-expanded", "false");
        }, 150);
    });

    input.addEventListener("focus", () => {
        if (input.value.trim()) renderSuggestions(input.value.trim().toLowerCase());
    });
});
