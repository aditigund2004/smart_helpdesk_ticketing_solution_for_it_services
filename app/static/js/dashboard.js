<script>
function loadTickets() {
    fetch("/ticket/api/user-tickets")
        .then(response => response.json())
        .then(data => {

            let container = document.getElementById("ticket-container");
            container.innerHTML = "";

            data.forEach(t => {
                container.innerHTML += `
                    <div class="ticket-card">
                        <h4>${t.ticket_number} ${t.title}</h4>
                        <p>${t.created_at}</p>
                        <p>${t.status} | Priority: ${t.priority}</p>
                    </div>
                `;
            });

        })
}

// 🔁 Refresh every 5 seconds
setInterval(loadTickets, 5000);
loadTickets();
</script>