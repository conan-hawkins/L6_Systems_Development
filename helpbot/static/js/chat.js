// Front-end chat: sends each message to POST /api/v1/chat with fetch()
// and shows the reply without reloading the page.
(function () {
    const form = document.getElementById("chat-form");
    const messages = document.getElementById("messages");
    let conversationId = null;   // null until the first reply gives us one

    // Add one message to the page.
    function show(role, text) {
        const p = document.createElement("p");
        p.className = role;
        p.textContent = text;   // textContent, never innerHTML
        messages.appendChild(p);
    }

    form.addEventListener("submit", async function (event) {
        event.preventDefault();   // stop the browser reloading the page
        const text = form.elements.text.value.trim();
        if (!text) return;
        show("user", text);
        form.elements.text.value = "";

        const response = await fetch("/api/v1/chat", {
            method: "POST",
            headers: {"Content-Type": "application/json", "X-CSRFToken": form.dataset.csrf},
            body: JSON.stringify({vehicle_id: Number(form.dataset.vehicleId), conversation_id: conversationId, text: text}),
        });
        if (!response.ok) {
            show("error", "Sorry, something went wrong. Please try again.");
            return;
        }
        const data = await response.json();
        conversationId = data.conversation_id;   // remember for next message
        show("assistant", data.reply);
    });
})();