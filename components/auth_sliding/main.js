(function () {
    const container = document.getElementById("authContainer");
    const signUpButton = document.getElementById("signUp");
    const signInButton = document.getElementById("signIn");
    const loginForm = document.getElementById("loginForm");
    const registerForm = document.getElementById("registerForm");
    const forgotPasswordButton = document.getElementById("forgotPassword");
    let initialMode = "login";
    let lastNonce = "";

    function post(type, value) {
        window.parent.postMessage(
            Object.assign({ isStreamlitMessage: true, type: type }, value || {}),
            "*"
        );
    }

    function setReady() {
        post("streamlit:componentReady", { apiVersion: 1 });
    }

    function setHeight() {
        post("streamlit:setFrameHeight", { height: 620 });
    }

    function nonce() {
        return Date.now().toString() + "-" + Math.random().toString(16).slice(2);
    }

    function switchMode(mode) {
        if (mode === "register") {
            container.classList.add("right-panel-active");
            registerForm.scrollTop = 0;
        } else {
            container.classList.remove("right-panel-active");
            loginForm.scrollTop = 0;
        }
        initialMode = mode;
    }

    signUpButton.addEventListener("click", function () {
        switchMode("register");
        const value = nonce();
        lastNonce = value;
        window.setTimeout(function () {
            post("streamlit:setComponentValue", {
                value: { action: "switch_register", mode: "register", nonce: value }
            });
        }, 700);
    });

    signInButton.addEventListener("click", function () {
        switchMode("login");
        const value = nonce();
        lastNonce = value;
        window.setTimeout(function () {
            post("streamlit:setComponentValue", {
                value: { action: "switch_login", mode: "login", nonce: value }
            });
        }, 700);
    });

    document.querySelectorAll(".password-toggle").forEach(function (button) {
        button.addEventListener("click", function () {
            const input = button.parentElement.querySelector("input");
            const show = input.type === "password";
            input.type = show ? "text" : "password";
            button.textContent = show ? "Ẩn" : "Hiện";
            button.setAttribute("aria-label", show ? "Ẩn mật khẩu" : "Hiện mật khẩu");
        });
    });

    loginForm.addEventListener("submit", function (event) {
        event.preventDefault();
        const data = new FormData(loginForm);
        const identifier = String(data.get("identifier") || "").trim();
        const password = String(data.get("password") || "");
        const error = document.getElementById("loginError");
        error.textContent = "";
        if (!identifier || !password) {
            error.textContent = "Vui lòng nhập email/tên đăng nhập và mật khẩu.";
            return;
        }
        post("streamlit:setComponentValue", {
            value: {
                action: "login",
                identifier: identifier,
                password: password,
                remember: data.get("remember") === "on",
                nonce: nonce()
            }
        });
    });

    forgotPasswordButton.addEventListener("click", function () {
        const data = new FormData(loginForm);
        const identifier = String(data.get("identifier") || "").trim();
        const error = document.getElementById("loginError");
        if (!identifier.includes("@")) {
            error.textContent = "Vui lòng nhập email đăng ký vào ô Email.";
            return;
        }
        error.textContent = "Đang gửi yêu cầu đặt lại mật khẩu...";
        post("streamlit:setComponentValue", {
            value: {
                action: "forgot_password",
                email: identifier,
                nonce: nonce()
            }
        });
    });

    registerForm.addEventListener("submit", function (event) {
        event.preventDefault();
        const data = new FormData(registerForm);
        const username = String(data.get("username") || "").trim();
        const email = String(data.get("email") || "").trim();
        const password = String(data.get("password") || "");
        const confirm = String(data.get("confirm_password") || "");
        const error = document.getElementById("registerError");
        error.textContent = "";
        if (username.length < 3) {
            error.textContent = "Tên đăng nhập cần ít nhất 3 ký tự.";
            return;
        }
        if (!email.includes("@") || !email.includes(".")) {
            error.textContent = "Email không đúng định dạng.";
            return;
        }
        if (password.length < 8) {
            error.textContent = "Mật khẩu cần ít nhất 8 ký tự.";
            return;
        }
        if (password !== confirm) {
            error.textContent = "Mật khẩu nhập lại không khớp.";
            return;
        }
        post("streamlit:setComponentValue", {
            value: {
                action: "register",
                username: username,
                email: email,
                password: password,
                confirm_password: confirm,
                nonce: nonce()
            }
        });
    });

    window.addEventListener("message", function (event) {
        const data = event && event.data;
        if (!data || data.type !== "streamlit:render") {
            return;
        }
        const args = data.args || {};
        initialMode = args.mode === "register" ? "register" : "login";
        switchMode(initialMode);
        const loginError = document.getElementById("loginError");
        const registerError = document.getElementById("registerError");
        if (args.error) {
            if (initialMode === "register") {
                registerError.textContent = args.error;
            } else {
                loginError.textContent = args.error;
            }
        }
    });

    setReady();
    setHeight();
})();
