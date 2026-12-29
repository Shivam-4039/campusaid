document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("login-form");
    const studentTab = document.getElementById("student-tab");
    const facultyTab = document.getElementById("faculty-tab");
    const adminTab = document.getElementById("admin-tab");
    const studentFields = document.getElementById("student-fields");
    const facultyFields = document.getElementById("faculty-fields");
    const adminFields = document.getElementById("admin-fields");
    const identitySelect = document.getElementById("identity-select");
    const facultyIdentitySelect = document.getElementById("faculty-identity-select");
    const adminPassword = document.getElementById("admin-password");
    const error = document.getElementById("login-error");
    const themeToggle = document.getElementById("portal-theme-toggle");
    const themeIcon = document.getElementById("portal-theme-icon");
    let activeTab = "student";

    function renderTheme() {
        const dark = document.documentElement.classList.contains("dark");
        themeIcon.innerHTML = dark
            ? '<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.93 4.93l1.42 1.42m11.3 11.3 1.42 1.42M2 12h2m16 0h2M4.93 19.07l1.42-1.42m11.3-11.3 1.42-1.42"/>'
            : '<path d="M20.9 13A9 9 0 0 1 11 3.1 9 9 0 1 0 20.9 13Z"/>';
        themeToggle.setAttribute("aria-label", dark ? "Switch to light mode" : "Switch to dark mode");
        themeToggle.title = dark ? "Switch to light mode" : "Switch to dark mode";
    }

    function selectTab(tab) {
        activeTab = tab;
        const isStudent = tab === "student";
        const isFaculty = tab === "faculty";
        studentTab.classList.toggle("active", isStudent);
        facultyTab.classList.toggle("active", isFaculty);
        adminTab.classList.toggle("active", tab === "admin");
        studentTab.setAttribute("aria-selected", String(isStudent));
        facultyTab.setAttribute("aria-selected", String(isFaculty));
        adminTab.setAttribute("aria-selected", String(tab === "admin"));
        studentFields.classList.toggle("hidden", !isStudent);
        facultyFields.classList.toggle("hidden", !isFaculty);
        adminFields.classList.toggle("hidden", tab !== "admin");
        identitySelect.disabled = !isStudent;
        facultyIdentitySelect.disabled = !isFaculty;
        adminPassword.disabled = tab !== "admin";
        adminPassword.required = tab === "admin";
        error.textContent = "";
    }

    studentTab.addEventListener("click", () => selectTab("student"));
    facultyTab.addEventListener("click", () => selectTab("faculty"));
    adminTab.addEventListener("click", () => selectTab("admin"));
    themeToggle.addEventListener("click", () => {
        const dark = !document.documentElement.classList.contains("dark");
        document.documentElement.classList.toggle("dark", dark);
        localStorage.setItem("campusaid_theme", dark ? "dark" : "light");
        renderTheme();
    });

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        error.textContent = "";
        const submit = form.querySelector('[type="submit"]');
        submit.disabled = true;
        submit.textContent = "Signing in...";

        const payload = {
            role: activeTab === "admin"
                ? "admin"
                : activeTab === "faculty" ? facultyIdentitySelect.value : identitySelect.value,
            college_id: document.getElementById("college-select").value,
            password: adminPassword.value
        };

        try {
            const response = await fetch("/auth/login", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify(payload)
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.message || "Sign-in failed.");
            window.location.assign(result.redirect);
        } catch (requestError) {
            error.textContent = requestError.message || "Unable to sign in. Please try again.";
        } finally {
            submit.disabled = false;
            submit.textContent = "Continue to CampusAid";
        }
    });

    selectTab("student");
    renderTheme();
});
