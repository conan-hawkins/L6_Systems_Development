// Front-end chat: sends each message to POST /api/v1/chat with fetch()
// and shows the reply without reloading the page.
(function () {
    const form = document.getElementById("chat-form");
    const messages = document.getElementById("messages");
    let conversationId = null;   // null until the first reply gives us one
    const lockedBox = document.getElementById("chat-locked");
    const newChatButton = document.getElementById("new-chat");

    // Lock or unlock the chat box.
    function setLocked(isLocked) {
        form.elements.text.disabled = isLocked;
        form.querySelector("button").disabled = isLocked;
        lockedBox.hidden = !isLocked;
    }

    // Start a fresh conversation.
    newChatButton.addEventListener("click", function () {
        conversationId = null;
        messages.replaceChildren();   // clear the old messages from the page
        setLocked(false);
    });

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
        // A warning reply gets an extra class, so it is styled differently.
        show(data.warning ? "assistant warning" : "assistant", data.reply);
        if (data.warning) {
            setLocked(true);
        }
    });
})();