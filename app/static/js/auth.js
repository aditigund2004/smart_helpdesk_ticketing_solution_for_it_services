let isLogin = true;

function toggleForm() {
    const loginForm = document.getElementById("loginForm");
    const registerForm = document.getElementById("registerForm");
    const title = document.getElementById("formTitle");
    const toggleText = document.getElementById("toggleText");

    if (isLogin) {
        loginForm.classList.add("hidden");
        registerForm.classList.remove("hidden");
        title.innerText = "Register";
        toggleText.innerText = "Already have an account?";
    } else {
        loginForm.classList.remove("hidden");
        registerForm.classList.add("hidden");
        title.innerText = "Login";
        toggleText.innerText = "Don't have an account?";
    }
    isLogin = !isLogin;
}

/* LOGIN HANDLER */
document.getElementById("loginForm").addEventListener("submit", function(e) {
    e.preventDefault();

    const role = document.getElementById("role").value;

    alert(`Logged in as ${role.toUpperCase()}`);

    
});

/* REGISTER HANDLER */
document.getElementById("registerForm").addEventListener("submit", function(e) {
    e.preventDefault();

    alert("Registration Successful!");

    toggleForm();
});
