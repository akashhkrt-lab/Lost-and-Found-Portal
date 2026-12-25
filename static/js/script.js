
// =========================================
// IMAGE PREVIEW - LOST AND FOUND FORMS
// =========================================

const imageInput = document.getElementById("item-image");
const imagePreview = document.getElementById("image-preview");

if (imageInput && imagePreview) {
    imageInput.addEventListener("change", function () {
        const file = this.files[0];

        if (file && file.type.startsWith("image/")) {
            imagePreview.src = URL.createObjectURL(file);
            imagePreview.style.display = "block";
        } else {
            imagePreview.src = "";
            imagePreview.style.display = "none";
        }
    });
}

// Also support forms using data-preview attributes
document.querySelectorAll('input[type="file"][data-preview]').forEach(input => {
    const preview = document.getElementById(input.dataset.preview);

    if (!preview) return;

    input.addEventListener("change", function () {
        const file = this.files[0];

        if (file && file.type.startsWith("image/")) {
            preview.src = URL.createObjectURL(file);
            preview.style.display = "block";
        } else {
            preview.src = "";
            preview.style.display = "none";
        }
    });
});


// =========================================
// AUTOMATIC ITEM SEARCH
// =========================================

const searchForm = document.getElementById("item-search-form");

if (searchForm) {

    const keywordInput = document.getElementById("keyword");
    const categoryInput = document.getElementById("category");
    const statusInput = document.getElementById("status");
    const locationInput = document.getElementById("location");

    const resultsList = document.getElementById("search-results-list");
    const loadingMessage = document.getElementById("search-loading");
    const errorMessage = document.getElementById("search-error");
    const noResults = document.getElementById("no-results");
    const resultsCount = document.getElementById("results-count");

    const contactModal = document.getElementById("contact-modal");
    const contactInformation = document.getElementById("contact-information");
    const closeContact = document.getElementById("close-contact");

    let searchTimer;

    function escapeHTML(value) {
        return String(value ?? "").replace(/[&<>"']/g, character => ({
            "&": "&amp;",
            "<": "&lt;",
            ">": "&gt;",
            '"': "&quot;",
            "'": "&#039;"
        })[character]);
    }

    function createItemCard(item) {

        const status = String(item.status || "").toLowerCase();
        const safeStatus = status === "lost" ? "lost" : "found";

        const imageHTML = item.image_url
            ? `<img class="search-result-image"
                    src="${escapeHTML(item.image_url)}"
                    alt="${escapeHTML(item.item_name)}"
                    loading="lazy">`
            : "";

        return `
            <article class="search-result-card">

                ${imageHTML}

                <span class="result-status ${safeStatus}">
                    ${escapeHTML(status)}
                </span>

                <h3>${escapeHTML(item.item_name)}</h3>

                <p><strong>Category:</strong>
                    ${escapeHTML(item.category)}</p>

                <p><strong>Description:</strong>
                    ${escapeHTML(item.description)}</p>

                <p><strong>Location:</strong>
                    ${escapeHTML(item.location)}</p>

                <p><strong>Date:</strong>
                    ${escapeHTML(item.date)}</p>

                <button
                    type="button"
                    class="view-contact-btn"
                    data-item-id="${escapeHTML(item.id)}">
                    View Contact
                </button>

                <button
                    type="button"
                    class="report-post-btn"
                    data-item-id="${escapeHTML(item.id)}">
                    Report Post
                </button>

            </article>
        `;
    }

    async function searchItems() {

        const params = new URLSearchParams({
            q: keywordInput.value.trim(),
            category: categoryInput.value,
            status: statusInput.value,
            location: locationInput.value.trim()
        });

        loadingMessage.hidden = false;
        errorMessage.hidden = true;
        noResults.hidden = true;
        resultsList.innerHTML = "";

        try {

            const response = await fetch(`/api/search?${params.toString()}`);

            if (!response.ok) {
                throw new Error("Search request failed");
            }

            const data = await response.json();

            const items = Array.isArray(data) ? data : data.items;

            if (!Array.isArray(items)) {
                throw new Error("Invalid search response");
            }

            loadingMessage.hidden = true;

            resultsCount.textContent =
                `${items.length} item(s) found`;

            if (items.length === 0) {
                noResults.hidden = false;
                return;
            }

            resultsList.innerHTML = items.map(createItemCard).join("");

        } catch (error) {

            loadingMessage.hidden = true;
            errorMessage.hidden = false;
            resultsCount.textContent = "Search unavailable";

            console.error("Search error:", error);
        }
    }

    function scheduleSearch() {
        clearTimeout(searchTimer);
        searchTimer = setTimeout(searchItems, 300);
    }

    keywordInput.addEventListener("input", scheduleSearch);
    locationInput.addEventListener("input", scheduleSearch);

    categoryInput.addEventListener("change", searchItems);
    statusInput.addEventListener("change", searchItems);

    searchForm.addEventListener("submit", function (event) {
        event.preventDefault();
        searchItems();
    });

    document.getElementById("clear-search").addEventListener("click", function () {
        keywordInput.value = "";
        categoryInput.value = "";
        statusInput.value = "";
        locationInput.value = "";

        searchItems();
    });


    // =====================================
    // VIEW CONTACT POPUP
    // =====================================

    resultsList.addEventListener("click", async function (event) {

        const button = event.target.closest(".view-contact-btn");

        if (!button) return;

        const itemId = button.dataset.itemId;

        contactModal.hidden = false;
        contactInformation.textContent = "Loading contact details...";

        try {

            const response = await fetch(
                `/api/items/${encodeURIComponent(itemId)}/contact`
            );

            if (!response.ok) {
                throw new Error("Unable to get contact details");
            }

            const data = await response.json();

            contactInformation.textContent =
                data.contact || "Contact details are not available.";

        } catch (error) {

            contactInformation.textContent =
                "Unable to load contact details. Please try again.";

            console.error("Contact error:", error);
        }
    });

    // Report a listing for admin review.

// =====================================
// REPORT POST WITH CHECKBOX OPTIONS
// =====================================

resultsList.addEventListener("click", function (event) {
    const button = event.target.closest(".report-post-btn");

    if (!button) return;

    // Prevent opening multiple report forms
    if (document.getElementById("report-post-modal")) return;

    const itemId = button.dataset.itemId;

    const modal = document.createElement("div");
    modal.id = "report-post-modal";

    modal.style.cssText = `
        position: fixed;
        inset: 0;
        background: rgba(0,0,0,0.6);
        display: flex;
        justify-content: center;
        align-items: center;
        z-index: 9999;
        padding: 15px;
    `;

    modal.innerHTML = `
        <div style="
            background: white;
            padding: 25px;
            border-radius: 12px;
            width: 100%;
            max-width: 420px;
            color: #1e293b;
        ">
            <h2 style="margin-top:0;">Report Post</h2>

            <p>Select the reason for reporting this post:</p>

            <div id="report-reasons">
                <label><input type="checkbox" value="Inappropriate image">
                    Inappropriate image
                </label><br><br>

                <label><input type="checkbox" value="Fake or misleading post">
                    Fake or misleading post
                </label><br><br>

                <label><input type="checkbox" value="Spam">
                    Spam
                </label><br><br>

                <label><input type="checkbox" value="Abusive content">
                    Abusive content
                </label><br><br>

                <label><input type="checkbox" value="Other">
                    Other
                </label>
            </div>

            <div id="other-details-section" hidden style="margin-top:15px;">
                <label for="report-details">
                    Please explain the issue:
                </label>

                <textarea
                    id="report-details"
                    maxlength="500"
                    rows="4"
                    placeholder="Enter your reason..."
                    style="
                        width:100%;
                        box-sizing:border-box;
                        margin-top:8px;
                        padding:10px;
                        border:1px solid #cbd5e1;
                        border-radius:6px;
                    "
                ></textarea>
            </div>

            <p id="report-error" style="color:red;"></p>

            <div style="
                display:flex;
                justify-content:flex-end;
                gap:10px;
                margin-top:20px;
            ">
                <button type="button" id="cancel-report">
                    Cancel
                </button>

                <button type="button" id="submit-report"
                    style="
                        background:#2563eb;
                        color:white;
                        border:none;
                        padding:9px 16px;
                        border-radius:6px;
                        cursor:pointer;
                    ">
                    Submit Report
                </button>
            </div>
        </div>
    `;

    document.body.appendChild(modal);

    const checkboxes = modal.querySelectorAll(
        '#report-reasons input[type="checkbox"]'
    );

    const otherSection =
        modal.querySelector("#other-details-section");

    const detailsInput =
        modal.querySelector("#report-details");

    const errorMessage =
        modal.querySelector("#report-error");

    // Allow only one reason to be selected.
    checkboxes.forEach(checkbox => {
        checkbox.addEventListener("change", function () {
            if (this.checked) {
                checkboxes.forEach(other => {
                    if (other !== this) other.checked = false;
                });
            }

            otherSection.hidden =
                !modal.querySelector('input[value="Other"]').checked;

            if (otherSection.hidden) {
                detailsInput.value = "";
            }

            errorMessage.textContent = "";
        });
    });

    // Cancel report
    modal.querySelector("#cancel-report").addEventListener("click", () => {
        modal.remove();
    });

    // Submit report
    modal.querySelector("#submit-report").addEventListener(
        "click",
        async function () {

            const selected = Array.from(checkboxes)
                .find(checkbox => checkbox.checked);

            if (!selected) {
                errorMessage.textContent =
                    "Please select a reason.";
                return;
            }

            const reason = selected.value;

            const details = reason === "Other"
                ? detailsInput.value.trim()
                : "";

            if (reason === "Other" && !details) {
                errorMessage.textContent =
                    "Please explain why you are reporting this post.";
                return;
            }

            const submitButton = this;
            submitButton.disabled = true;
            submitButton.textContent = "Submitting...";

            try {
                const response = await fetch(
                    `/api/items/${encodeURIComponent(itemId)}/report`,
                    {
                        method: "POST",
                        headers: {
                            "Content-Type": "application/json"
                        },
                        body: JSON.stringify({
                            reason: reason,
                            details: details
                        })
                    }
                );

                const data = await response.json();

                if (!response.ok) {
                    errorMessage.textContent =
                        data.error || "Unable to submit report.";

                    submitButton.disabled = false;
                    submitButton.textContent = "Submit Report";
                    return;
                }

                modal.remove();
                alert(data.message || "Report submitted successfully.");

            } catch (error) {
                console.error("Report post error:", error);

                errorMessage.textContent =
                    "Unable to submit the report. Please try again.";

                submitButton.disabled = false;
                submitButton.textContent = "Submit Report";
            }
        }
    );

    // Close when clicking outside the form
    modal.addEventListener("click", function (event) {
        if (event.target === modal) {
            modal.remove();
        }
    });
});


    closeContact.addEventListener("click", function () {
        contactModal.hidden = true;
    });

    contactModal.addEventListener("click", function (event) {
        if (event.target === contactModal) {
            contactModal.hidden = true;
        }
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") {
            contactModal.hidden = true;
        }
    });


    // Load items when the page first opens
    searchItems();
}


// =====================================
// SHOW / HIDE PASSWORD
// =====================================

document.querySelectorAll(".toggle-password").forEach(button => {

    button.addEventListener("click", function () {

        const input = document.getElementById(this.dataset.target);

        if (!input) return;

        if (input.type === "password") {
            input.type = "text";
            this.textContent = "Hide";
        } else {
            input.type = "password";
            this.textContent = "Show";
        }
    });

});


// =====================================
// REGISTRATION PASSWORD VALIDATION
// =====================================

const registerForm = document.getElementById("register-form");

if (registerForm) {

    const password = document.getElementById("register-password");
    const confirmPassword = document.getElementById("confirm-password");
    const passwordMessage = document.getElementById("password-message");

    function checkPasswords() {

        if (!confirmPassword.value) {
            passwordMessage.textContent = "";
            passwordMessage.className = "auth-hint";
            confirmPassword.setCustomValidity("");
            return;
        }

        if (password.value !== confirmPassword.value) {

            passwordMessage.textContent = "Passwords do not match.";
            passwordMessage.className = "auth-hint password-error";
            confirmPassword.setCustomValidity("Passwords do not match.");

        } else {

            passwordMessage.textContent = "Passwords match.";
            passwordMessage.className = "auth-hint password-match";
            confirmPassword.setCustomValidity("");

        }
    }

    password.addEventListener("input", checkPasswords);
    confirmPassword.addEventListener("input", checkPasswords);

    registerForm.addEventListener("submit", function (event) {

        checkPasswords();

        if (!registerForm.checkValidity()) {
            event.preventDefault();
            registerForm.reportValidity();
        }

    });
}
