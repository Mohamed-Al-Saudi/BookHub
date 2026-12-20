document.addEventListener("DOMContentLoaded", () => {

    // Handle unavailable book cover images.
    document.querySelectorAll(".book-cover").forEach(img => {

        img.addEventListener("error", () => {
            img.style.display = "none";

            const fallback = document.createElement("span");

            fallback.textContent = img.alt;
            fallback.className = "cover-fallback";

            img.parentElement.appendChild(fallback);
        }, { once: true });

    });

    // Automatically dismiss notification messages.
    document.querySelectorAll(".alert").forEach(alert => {

        setTimeout(() => {
            alert.style.opacity = "0";

            setTimeout(() => alert.remove(), 300);
        }, 3500);

    });

});
