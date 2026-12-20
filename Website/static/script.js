document.addEventListener("DOMContentLoaded", () => {

    // Handle unavailable book cover images.
    document.querySelectorAll(".book-cover").forEach(img => {

        img.addEventListener("error", () => {

            // First try the generated cover from the catalog.
            if (img.dataset.fallback && img.src !== img.dataset.fallback) {
                img.src = img.dataset.fallback;
                return;
            }

            img.style.display = "none";

            const fallback = document.createElement("span");

            fallback.textContent = img.alt;
            fallback.className = "cover-fallback";

            img.parentElement.appendChild(fallback);
        });

    });

    // Automatically dismiss notification messages.
    document.querySelectorAll(".alert").forEach(alert => {

        setTimeout(() => {
            alert.style.opacity = "0";

            setTimeout(() => alert.remove(), 300);
        }, 3500);

    });

});

// ---------- Login / Register helpers ----------
document.addEventListener("DOMContentLoaded", () => {

    // Show / hide password
    document.querySelectorAll(".toggle-password").forEach(button => {
        button.addEventListener("click", () => {
            const input = document.getElementById(button.dataset.target);
            const hidden = input.type === "password";

            input.type = hidden ? "text" : "password";
            button.textContent = hidden ? "Hide" : "Show";
        });
    });

    const password = document.getElementById("password");
    const confirm = document.getElementById("confirm_password");

    // Password strength meter (register page only)
    const strength = document.getElementById("strength");

    if (password && strength) {
        const fill = document.getElementById("strength-fill");
        const text = document.getElementById("strength-text");
        const levels = [
            ["Too short", "#c0392b", 20],
            ["Weak", "#e67e22", 40],
            ["Okay", "#d5ad63", 65],
            ["Strong", "#2e7d4f", 100],
        ];

        password.addEventListener("input", () => {
            const value = password.value;
            strength.hidden = value.length === 0;

            let score = 0;
            if (value.length >= 8) score++;
            if (/[A-Z]/.test(value) && /[a-z]/.test(value)) score++;
            if (/\d/.test(value)) score++;
            if (/[^A-Za-z0-9]/.test(value) || value.length >= 12) score++;

            const [label, color, width] =
                value.length < 8 ? levels[0] : levels[Math.min(score, 3)];

            fill.style.width = width + "%";
            fill.style.background = color;
            text.textContent = label;
        });
    }

    // Confirm password match hint
    if (password && confirm) {
        const hint = document.getElementById("match-hint");

        const check = () => {
            if (!confirm.value) {
                hint.textContent = "";
                hint.className = "field-hint";
            } else if (confirm.value === password.value) {
                hint.textContent = "Passwords match";
                hint.className = "field-hint ok";
            } else {
                hint.textContent = "Passwords do not match";
                hint.className = "field-hint bad";
            }
        };

        password.addEventListener("input", check);
        confirm.addEventListener("input", check);
    }
});
