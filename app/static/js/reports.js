fetch("/technician/analytics")
.then(res => res.json())
.then(data => {

    // STATUS CHART
    new Chart(document.getElementById("statusChart"), {
        type: "doughnut",
        data: {
            labels: Object.keys(data.status),
            datasets: [{
                data: Object.values(data.status)
            }]
        }
    });

    // CATEGORY CHART
    new Chart(document.getElementById("categoryChart"), {
        type: "bar",
        data: {
            labels: Object.keys(data.category),
            datasets: [{
                label: "Tickets",
                data: Object.values(data.category)
            }]
        }
    });

    // PRIORITY CHART
    new Chart(document.getElementById("priorityChart"), {
        type: "pie",
        data: {
            labels: Object.keys(data.priority),
            datasets: [{
                data: Object.values(data.priority)
            }]
        }
    });

});