console.log("Chatbot JS Loaded");

async function sendMessage() {
    console.log("Button clicked");

    const input = document.getElementById("userInput");
    const message = input.value.trim();

    if (message === "") return;

    const chatBody = document.getElementById("chatBody");

    // Show user message
    chatBody.innerHTML += `
        <div class="user-msg">${message}</div>
    `;

    input.value = "";
    chatBody.scrollTop = chatBody.scrollHeight;

        fetch("/chatbot/ask", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
        },
        body: JSON.stringify({ message: message })
    })
    .then(res => res.json())
    .then(data => {
        chatBody.innerHTML += `
            <div class="bot-msg">
                ${data.response}
            </div>
        `;
    })
    .catch(err => {
        console.error(err);
        chatBody.innerHTML += `
            <div class="bot-msg error">
                Server error
            </div>
        `;
});

//     fetch("/chatbot/ask", {
//         method: "POST",
//         headers: {
//             "Content-Type": "application/json"
//         },
//         body: JSON.stringify({ message: message })
//     })
//     .then(res => res.json())
//     .then(data => {
//         let suggestionsHTML = "";

//         if (data.suggestions && data.suggestions.length > 0) {
//             suggestionsHTML = "<ul>";
//             data.suggestions.forEach(s => {
//                 suggestionsHTML += `<li>${s}</li>`;
//             });
//             suggestionsHTML += "</ul>";
//         }

//         chatBody.innerHTML += `
//             <div class="bot-msg">
//                 ${data.answer}
//                 ${suggestionsHTML}
//             </div>
//         `;

//         chatBody.scrollTop = chatBody.scrollHeight;
//     })
//     .catch(err => {
//         console.error(err);

//         chatBody.innerHTML += `
//             <div class="bot-msg error">
//                 Server error
//             </div>
//         `;
//     });
// }



function addMessage(message, className) {
    const chatBody = document.getElementById("chatBody");

    let div = document.createElement("div");
    div.className = className;
    chatBody.appendChild(div);

    let i = 0;
    function typing() {
        if (i < message.length) {
            div.innerHTML += message.charAt(i);
            i++;
            setTimeout(typing, 15);
        }
    }
    typing();
}
}