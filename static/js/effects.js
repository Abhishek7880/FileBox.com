document.addEventListener("DOMContentLoaded", () => {
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

    initScrollReveal();
    initTypographyReveal(reducedMotion);
    initBackgroundParallax(reducedMotion);
    initHeaderScrollShadow();
    initHeroDropzone();

    if (!reducedMotion && finePointer) {
        initMagneticButtons();
        initCardSpotlight();
    }
});

/* ---------------- Hero drop-zone (visual only -- see home.html) ---------------- */

function initHeroDropzone() {
    const zone = document.getElementById("hero-dropzone");
    if (!zone) return;

    ["dragenter", "dragover"].forEach((evt) =>
        zone.addEventListener(evt, (e) => {
            e.preventDefault();
            zone.classList.add("is-dragover");
        })
    );
    ["dragleave", "drop"].forEach((evt) =>
        zone.addEventListener(evt, (e) => {
            e.preventDefault();
            zone.classList.remove("is-dragover");
        })
    );
}

/* ---------------- Header shadow on scroll ---------------- */

function initHeaderScrollShadow() {
    const header = document.querySelector(".site-header");
    if (!header) return;

    const apply = () => header.classList.toggle("is-scrolled", window.scrollY > 8);
    apply();
    window.addEventListener("scroll", apply, { passive: true });
}

/* ---------------- Card cursor-glow spotlight ---------------- */

function initCardSpotlight() {
    document.querySelectorAll(".tool-card").forEach((card) => {
        card.addEventListener("mousemove", (e) => {
            const rect = card.getBoundingClientRect();
            card.style.setProperty("--spot-x", `${((e.clientX - rect.left) / rect.width) * 100}%`);
            card.style.setProperty("--spot-y", `${((e.clientY - rect.top) / rect.height) * 100}%`);
        });
    });
}

/* ---------------- Scroll parallax on the background blobs ---------------- */

function initBackgroundParallax(reducedMotion) {
    // Parallax is applied to the wrapper .bg-fx__layer, not .bg-fx__shape itself --
    // the shape already has a CSS `animation` driving its own transform (the idle
    // drift), and an animation's transform always wins over one set from JS, so
    // setting scroll offset directly on the shape would have no visible effect.
    const layers = document.querySelectorAll(".bg-fx__layer");
    if (!layers.length || reducedMotion) return;

    const speeds = [0.06, -0.04, 0.03, -0.05, 0.045];
    let ticking = false;

    function apply() {
        const y = window.scrollY;
        layers.forEach((layer, i) => {
            layer.style.transform = `translateY(${y * speeds[i % speeds.length]}px)`;
        });
        ticking = false;
    }

    window.addEventListener("scroll", () => {
        if (!ticking) {
            requestAnimationFrame(apply);
            ticking = true;
        }
    }, { passive: true });
}

/* ---------------- Scroll-triggered reveal ---------------- */

function initScrollReveal() {
    const targets = document.querySelectorAll(".reveal");
    if (!targets.length) return;

    if (!("IntersectionObserver" in window)) {
        targets.forEach((el) => el.classList.add("is-visible"));
        return;
    }

    const observer = new IntersectionObserver(
        (entries) => {
            entries.forEach((entry) => {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    observer.unobserve(entry.target);
                }
            });
        },
        { threshold: 0.15, rootMargin: "0px 0px -40px 0px" }
    );
    targets.forEach((el) => observer.observe(el));
}

/* ---------------- Word/letter typography reveal ---------------- */

function initTypographyReveal(reducedMotion) {
    document.querySelectorAll(".reveal-text").forEach((el) => {
        const text = el.textContent;
        el.setAttribute("aria-label", text);

        if (reducedMotion) return; // leave plain text, no animation

        el.textContent = "";
        const words = text.split(" ");
        words.forEach((word, wi) => {
            const wordSpan = document.createElement("span");
            wordSpan.className = "reveal-word";
            [...word].forEach((ch, ci) => {
                const charSpan = document.createElement("span");
                charSpan.className = "reveal-char";
                charSpan.textContent = ch;
                charSpan.style.transitionDelay = `${(wi * 4 + ci) * 22}ms`;
                wordSpan.appendChild(charSpan);
            });
            el.appendChild(wordSpan);
            if (wi < words.length - 1) el.appendChild(document.createTextNode(" "));
        });

        requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add("is-visible")));
    });
}

/* ---------------- Magnetic buttons ---------------- */

function initMagneticButtons() {
    const radius = 90;
    const strength = 0.35;

    document.querySelectorAll(".primary-btn, .file-picker-btn").forEach((btn) => {
        btn.addEventListener("mousemove", (e) => {
            const rect = btn.getBoundingClientRect();
            const cx = rect.left + rect.width / 2;
            const cy = rect.top + rect.height / 2;
            const dx = e.clientX - cx;
            const dy = e.clientY - cy;
            if (Math.hypot(dx, dy) < radius + rect.width / 2) {
                btn.style.transform = `translate(${dx * strength}px, ${dy * strength}px)`;
            }
        });
        btn.addEventListener("mouseleave", () => { btn.style.transform = ""; });
    });
}
