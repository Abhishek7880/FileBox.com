document.addEventListener("DOMContentLoaded", () => {
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const finePointer = window.matchMedia("(hover: hover) and (pointer: fine)").matches;

    initScrollReveal();
    initTypographyReveal(reducedMotion);
    initBackgroundParallax(reducedMotion);

    if (!reducedMotion && finePointer) {
        initCustomCursor();
        initMagneticButtons();
    }
});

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

/* ---------------- Custom reactive cursor ---------------- */

function initCustomCursor() {
    const dot = document.createElement("div");
    dot.className = "cursor-dot";
    const ring = document.createElement("div");
    ring.className = "cursor-ring";
    document.body.append(dot, ring);
    document.body.classList.add("custom-cursor-active");

    let mouseX = -100;
    let mouseY = -100;
    let ringX = -100;
    let ringY = -100;

    window.addEventListener("mousemove", (e) => {
        mouseX = e.clientX;
        mouseY = e.clientY;
        dot.style.transform = `translate(${mouseX}px, ${mouseY}px)`;
    });

    function animateRing() {
        ringX += (mouseX - ringX) * 0.18;
        ringY += (mouseY - ringY) * 0.18;
        ring.style.transform = `translate(${ringX}px, ${ringY}px)`;
        requestAnimationFrame(animateRing);
    }
    animateRing();

    const hoverSelector = "a, button, .tool-card, input, select, .file-picker-btn";
    document.addEventListener("mouseover", (e) => {
        if (e.target.closest && e.target.closest(hoverSelector)) ring.classList.add("cursor-ring--active");
    });
    document.addEventListener("mouseout", (e) => {
        if (e.target.closest && e.target.closest(hoverSelector)) ring.classList.remove("cursor-ring--active");
    });

    document.addEventListener("mouseleave", () => { dot.style.opacity = "0"; ring.style.opacity = "0"; });
    document.addEventListener("mouseenter", () => { dot.style.opacity = "1"; ring.style.opacity = "1"; });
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
