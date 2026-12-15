(function() {
    "use strict";

    const deleteButton = document.getElementById("delete-account");
    if (!deleteButton) {
        return;
    }

    deleteButton.addEventListener("click", async function() {
        const confirmed = confirm("Are you sure you want to delete your account? This will remove all your cars and chat history and cannot be undone.");
        if (!confirmed) {
            return;
        }

        const csrfToken = deleteButton.dataset.csrf;

        try {
            const response = await fetch("/api/v1/account", {
                method: "DELETE",
                headers: {
                    "X-CSRFToken": csrfToken
                }
            });

            if (response.ok) {
                window.location.href = "/";
            } else {
                alert("Sorry, your account couldn't be deleted.");
            }
        } catch (error) {
            console.error("Error deleting account:", error);
            alert("Sorry, your account couldn't be deleted.");
        }
    });
})();