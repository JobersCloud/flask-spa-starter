// login.js
const protocol = window.location.protocol;
const hostname = window.location.hostname;
const port = window.location.port;

// Build API_URL: use port only if non-standard (80/443) and not localhost with specific port
let API_URL;
if (hostname === 'localhost' || hostname === '127.0.0.1') {
    // Local always uses port 5000
    API_URL = `${protocol}//${hostname}:5000`;
} else {
    // Production (tunnel ngrok/cloudflare), use same host without port
    API_URL = `${protocol}//${hostname}${port ? ':' + port : ''}`;
}

let loginForm, btnLogin, alertContainer;

// Apply color theme
function applyColorTheme(tema) {
    const themes = {
        'rubi': { primary: '#FF4338', primaryDark: '#D32F2F', primaryLight: '#FF6B6B' },
        'zafiro': { primary: '#2196F3', primaryDark: '#1565C0', primaryLight: '#64B5F6' },
        'esmeralda': { primary: '#4CAF50', primaryDark: '#2E7D32', primaryLight: '#81C784' },
        'amatista': { primary: '#9C27B0', primaryDark: '#6A1B9A', primaryLight: '#BA68C8' },
        'ambar': { primary: '#FF9800', primaryDark: '#E65100', primaryLight: '#FFB74D' },
        'grafito': { primary: '#607D8B', primaryDark: '#37474F', primaryLight: '#90A4AE' },
        'corporativo': { primary: '#1a365d', primaryDark: '#0d1b2a', primaryLight: '#2c5282' },
        'ejecutivo': { primary: '#2d3748', primaryDark: '#1a202c', primaryLight: '#4a5568' },
        'oceano': { primary: '#0077b6', primaryDark: '#023e8a', primaryLight: '#0096c7' },
        'bosque': { primary: '#2d6a4f', primaryDark: '#1b4332', primaryLight: '#40916c' },
        'vino': { primary: '#722f37', primaryDark: '#4a1c23', primaryLight: '#a4343a' },
        'medianoche': { primary: '#1e3a5f', primaryDark: '#0d1b2a', primaryLight: '#2e5077' },
        'titanio': { primary: '#4a5568', primaryDark: '#2d3748', primaryLight: '#718096' },
        'bronce': { primary: '#8b5a2b', primaryDark: '#5c3d1e', primaryLight: '#a0522d' },
        'elegante': { primary: '#FF4438', primaryDark: '#1a1a1a', primaryLight: '#FF6B5B' }
    };
    if (!themes[tema]) tema = 'rubi';
    const colors = themes[tema];
    document.documentElement.setAttribute('data-color-theme', tema);
    localStorage.setItem('colorTheme', tema);
    document.documentElement.style.setProperty('--primary', colors.primary, 'important');
    document.documentElement.style.setProperty('--primary-dark', colors.primaryDark, 'important');
    document.documentElement.style.setProperty('--primary-light', colors.primaryLight, 'important');
}

// ==================== DARK MODE ====================

// Load saved theme
function loadTheme() {
    const savedTheme = localStorage.getItem('theme') || 'dark';
    applyTheme(savedTheme);
}

// Apply dark/light theme
function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);

    const isDark = theme === 'dark';
    const iconText = isDark ? '☀️' : '🌙';

    // Update switches and icons (desktop + mobile)
    ['', '-mobile'].forEach(suffix => {
        const sw = document.getElementById('theme-switch' + suffix);
        const ic = document.getElementById('theme-icon' + suffix);
        if (sw) sw.checked = isDark;
        if (ic) ic.textContent = iconText;
    });
}

// Toggle theme
function toggleTheme() {
    const currentTheme = document.documentElement.getAttribute('data-theme') || 'dark';
    const newTheme = currentTheme === 'dark' ? 'light' : 'dark';
    applyTheme(newTheme);
}

// Expose globally
window.toggleTheme = toggleTheme;

// Load color theme from saved preference or default
function cargarTemaColor() {
    const savedTheme = localStorage.getItem('colorTheme') || 'rubi';
    applyColorTheme(savedTheme);
}

// ==================== SESSION CHECK ====================

// Check if user is already authenticated
async function verificarSesionActiva() {
    try {
        const response = await fetch(`${API_URL}/api/current-user`, {
            credentials: 'include'
        });

        if (response.ok) {
            const user = await response.json();

            // If must change password, do NOT redirect (show modal)
            if (user.debe_cambiar_password) {
                console.log('User must change password, showing modal...');
                showPasswordChangeModal();
                return true;
            }

            // User authenticated and no pending password change
            console.log('User already authenticated, redirecting...');
            window.location.replace('/');
            return true;
        }
    } catch (error) {
        console.log('No active session');
    }
    return false;
}

// ==================== INIT ====================

// Initialize after i18n is ready
async function initLogin() {
    // Load dark/light theme immediately
    loadTheme();

    // Load color theme from localStorage
    cargarTemaColor();

    // Initialize i18n (needed for messages)
    await I18n.init();

    loginForm = document.getElementById('login-form');
    btnLogin = document.getElementById('btn-login');
    alertContainer = document.getElementById('alert-container');

    // Setup forms
    setupLoginForm();
    setupChangePasswordForm();

    // Check if there is already an active session
    const yaAutenticado = await verificarSesionActiva();
    if (yaAutenticado) {
        return; // Already redirected or showing modal
    }

    verificarRegistroHabilitado();
    document.getElementById('username').focus();
}

// ==================== ALERTS ====================

function showAlert(message, type = 'error') {
    const alertClass = type === 'error' ? 'alert-error' : 'alert-success';
    alertContainer.innerHTML = `
        <div class="alert ${alertClass}">
            ${message}
        </div>
    `;
}

function clearAlert() {
    alertContainer.innerHTML = '';
}

function setLoading(loading) {
    if (loading) {
        btnLogin.disabled = true;
        btnLogin.innerHTML = `<span class="loading-spinner"></span>${t('auth.loggingIn')}`;
    } else {
        btnLogin.disabled = false;
        btnLogin.innerHTML = t('auth.loginButton');
    }
}

// ==================== LOGIN FORM ====================

function setupLoginForm() {
    loginForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        clearAlert();

        const username = document.getElementById('username').value.trim();
        const password = document.getElementById('password').value;

        if (!username || !password) {
            showAlert(t('auth.fillAllFields'));
            return;
        }

        setLoading(true);

        try {
            const response = await fetch(`${API_URL}/api/login`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                credentials: 'include',
                body: JSON.stringify({
                    username,
                    password
                })
            });

            const data = await response.json();

            if (data.success) {
                // Save CSRF token for POST/PUT/DELETE protection
                if (data.csrf_token) {
                    localStorage.setItem('csrf_token', data.csrf_token);
                }

                // Check if must change password
                if (data.debe_cambiar_password) {
                    showPasswordChangeModal();
                    setLoading(false);
                } else {
                    showAlert(t('auth.loginSuccess'), 'success');
                    setTimeout(() => {
                        // Use replace to not add to history (prevents going back to login)
                        window.location.replace('/');
                    }, 1000);
                }
            } else {
                showAlert(data.message || t('auth.loginError'));
                setLoading(false);
            }
        } catch (error) {
            console.error('Login error:', error);
            showAlert(t('auth.connectionError'));
            setLoading(false);
        }
    });
}

// ==================== REGISTRATION CHECK ====================

// Check if registration is enabled
async function verificarRegistroHabilitado() {
    try {
        const response = await fetch(`${API_URL}/api/registro-habilitado`);
        const data = await response.json();

        if (data.habilitado) {
            // Show register link
            const registerLink = document.getElementById('register-link-container');
            if (registerLink) registerLink.style.display = 'block';
            // Show resend verification link
            const resendLink = document.getElementById('resend-link-container');
            if (resendLink) resendLink.style.display = 'block';
        }
    } catch (error) {
        console.error('Error checking registration status:', error);
    }
}

// ==================== RESEND VERIFICATION ====================

function mostrarFormularioReenvio(e) {
    e.preventDefault();
    document.getElementById('resend-form').style.display = 'block';
    document.getElementById('resend-email').focus();
}

function ocultarFormularioReenvio() {
    document.getElementById('resend-form').style.display = 'none';
    document.getElementById('resend-email').value = '';
    document.getElementById('resend-alert').innerHTML = '';
}

async function reenviarVerificacion() {
    const email = document.getElementById('resend-email').value.trim();
    const btnResend = document.getElementById('btn-resend');
    const resendAlert = document.getElementById('resend-alert');

    if (!email) {
        resendAlert.innerHTML = '<div class="alert alert-error">Por favor ingresa tu email</div>';
        return;
    }

    btnResend.disabled = true;
    btnResend.textContent = 'Enviando...';
    resendAlert.innerHTML = '';

    try {
        const response = await fetch(`${API_URL}/api/resend-verification`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ email })
        });

        const data = await response.json();

        if (data.success) {
            resendAlert.innerHTML = '<div class="alert alert-success">' + data.message + '</div>';
            setTimeout(() => {
                ocultarFormularioReenvio();
            }, 3000);
        } else {
            resendAlert.innerHTML = '<div class="alert alert-error">' + data.message + '</div>';
        }
    } catch (error) {
        console.error('Error resending verification:', error);
        resendAlert.innerHTML = '<div class="alert alert-error">Error de conexion. Intenta de nuevo.</div>';
    } finally {
        btnResend.disabled = false;
        btnResend.textContent = t('auth.resendButton');
    }
}

// ==================== FORGOT PASSWORD ====================

function mostrarFormularioRecuperacion(e) {
    e.preventDefault();
    document.getElementById('forgot-password-form').style.display = 'block';
    document.getElementById('forgot-email').focus();
}

function ocultarFormularioRecuperacion() {
    document.getElementById('forgot-password-form').style.display = 'none';
    document.getElementById('forgot-email').value = '';
    document.getElementById('forgot-alert').innerHTML = '';
}

async function enviarRecuperacion() {
    const email = document.getElementById('forgot-email').value.trim();
    const btnForgot = document.getElementById('btn-forgot');
    const forgotAlert = document.getElementById('forgot-alert');

    if (!email) {
        forgotAlert.innerHTML = `<div class="alert alert-error">${t('auth.fillAllFields') || 'Por favor ingresa tu email'}</div>`;
        return;
    }

    btnForgot.disabled = true;
    btnForgot.innerHTML = `<span class="loading-spinner"></span>${t('common.loading') || 'Enviando...'}`;
    forgotAlert.innerHTML = '';

    try {
        const response = await fetch(`${API_URL}/api/forgot-password`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ email })
        });

        const data = await response.json();

        forgotAlert.innerHTML = `<div class="alert alert-success">${data.message || t('auth.forgotPasswordSent')}</div>`;
        setTimeout(() => {
            ocultarFormularioRecuperacion();
        }, 5000);
    } catch (error) {
        console.error('Error sending recovery:', error);
        forgotAlert.innerHTML = '<div class="alert alert-error">Error de conexion. Intenta de nuevo.</div>';
    } finally {
        btnForgot.disabled = false;
        btnForgot.textContent = t('auth.forgotPasswordButton') || 'Enviar instrucciones';
    }
}

// ==================== PASSWORD CHANGE MODAL ====================

// Setup change password form (call once)
function setupChangePasswordForm() {
    const form = document.getElementById('change-password-form');
    if (form) {
        form.addEventListener('submit', handlePasswordChange);
    }
}

let _loginPasswordPolicy = null;

async function loadLoginPasswordPolicy() {
    if (_loginPasswordPolicy) return _loginPasswordPolicy;
    try {
        const resp = await fetch(`${API_URL}/api/password-policy`);
        if (resp.ok) _loginPasswordPolicy = await resp.json();
    } catch (e) { /* fallback */ }
    if (!_loginPasswordPolicy) {
        _loginPasswordPolicy = { min_length: 8, require_uppercase: true, require_lowercase: true, require_number: true, require_special: true };
    }
    return _loginPasswordPolicy;
}

function buildLoginPwdReqHtml(policy) {
    const items = [];
    if (policy.min_length) items.push({ key: 'min_length', text: t('changePassword.reqMinLength').replace('{n}', policy.min_length) });
    if (policy.require_uppercase) items.push({ key: 'uppercase', text: t('changePassword.reqUppercase') });
    if (policy.require_lowercase) items.push({ key: 'lowercase', text: t('changePassword.reqLowercase') });
    if (policy.require_number) items.push({ key: 'number', text: t('changePassword.reqNumber') });
    if (policy.require_special) items.push({ key: 'special', text: t('changePassword.reqSpecial') });
    return `<div class="password-requirements">
        <div class="password-requirements-title">${t('changePassword.requirementsTitle')}</div>
        <ul class="password-req-list">
            ${items.map(i => `<li class="password-req-item" data-req="${i.key}"><span class="req-icon">&#10003;</span>${i.text}</li>`).join('')}
        </ul>
    </div>`;
}

function checkLoginPwdReq(password, container) {
    if (!container) return;
    container.querySelectorAll('.password-req-item').forEach(item => {
        const req = item.getAttribute('data-req');
        let met = false;
        switch (req) {
            case 'min_length': met = password.length >= (_loginPasswordPolicy?.min_length || 8); break;
            case 'uppercase': met = /[A-Z]/.test(password); break;
            case 'lowercase': met = /[a-z]/.test(password); break;
            case 'number': met = /[0-9]/.test(password); break;
            case 'special': met = /[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>/?~`]/.test(password); break;
        }
        item.classList.toggle('met', met);
    });
}

async function showPasswordChangeModal() {
    const modal = document.getElementById('change-password-modal');
    modal.style.display = 'flex';

    // Inject password requirements
    const policy = await loadLoginPasswordPolicy();
    const newPwdInput = document.getElementById('new-password');
    let reqContainer = modal.querySelector('.password-requirements');
    if (!reqContainer && newPwdInput) {
        newPwdInput.insertAdjacentHTML('afterend', buildLoginPwdReqHtml(policy));
        reqContainer = modal.querySelector('.password-requirements');
        newPwdInput.addEventListener('input', function() {
            checkLoginPwdReq(this.value, reqContainer);
        });
    }
    if (reqContainer) checkLoginPwdReq('', reqContainer);
    newPwdInput.focus();
}

function hidePasswordChangeModal() {
    document.getElementById('change-password-modal').style.display = 'none';
}

function showPasswordAlert(message, type = 'error') {
    const container = document.getElementById('password-alert-container');
    const alertClass = type === 'error' ? 'alert-error' : 'alert-success';
    container.innerHTML = `
        <div class="alert ${alertClass}">
            ${message}
        </div>
    `;
}

function clearPasswordAlert() {
    document.getElementById('password-alert-container').innerHTML = '';
}

async function handlePasswordChange(e) {
    e.preventDefault();
    clearPasswordAlert();

    const newPassword = document.getElementById('new-password').value;
    const confirmPassword = document.getElementById('confirm-password').value;
    const btnChange = document.getElementById('btn-change-password');

    // Validate against policy
    const reqContainer = document.querySelector('#change-password-modal .password-requirements');
    if (reqContainer) {
        checkLoginPwdReq(newPassword, reqContainer);
        const allMet = Array.from(reqContainer.querySelectorAll('.password-req-item')).every(i => i.classList.contains('met'));
        if (!allMet) {
            showPasswordAlert(t('changePassword.minLength'));
            return;
        }
    } else if (newPassword.length < (_loginPasswordPolicy?.min_length || 8)) {
        showPasswordAlert(t('changePassword.minLength'));
        return;
    }

    if (newPassword !== confirmPassword) {
        showPasswordAlert(t('changePassword.mismatch'));
        return;
    }

    // Disable button and show loading
    const originalText = btnChange.textContent;
    btnChange.disabled = true;
    btnChange.innerHTML = `<span class="loading-spinner"></span>${t('changePassword.changing')}`;

    try {
        // Get CSRF token saved at login
        const csrfToken = localStorage.getItem('csrf_token');

        const response = await fetch(`${API_URL}/api/usuarios/cambiar-password`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-CSRF-Token': csrfToken || ''
            },
            credentials: 'include',
            body: JSON.stringify({ new_password: newPassword })
        });

        const data = await response.json();

        if (data.success) {
            showPasswordAlert(t('changePassword.success'), 'success');
            setTimeout(() => {
                hidePasswordChangeModal();
                window.location.replace('/');
            }, 1500);
        } else {
            showPasswordAlert(data.error || t('changePassword.error'));
            btnChange.disabled = false;
            btnChange.textContent = originalText;
        }
    } catch (error) {
        console.error('Error changing password:', error);
        showPasswordAlert(t('changePassword.error'));
        btnChange.disabled = false;
        btnChange.textContent = originalText;
    }
}

// ==================== TOGGLE SHOW/HIDE PASSWORD ====================

function togglePassword(inputId, button) {
    const input = document.getElementById(inputId);
    const eyeIcon = button.querySelector('.eye-icon');
    const eyeOffIcon = button.querySelector('.eye-off-icon');

    if (input.type === 'password') {
        input.type = 'text';
        eyeIcon.style.display = 'none';
        eyeOffIcon.style.display = 'block';
        button.setAttribute('aria-label', 'Ocultar contrasena');
    } else {
        input.type = 'password';
        eyeIcon.style.display = 'block';
        eyeOffIcon.style.display = 'none';
        button.setAttribute('aria-label', 'Mostrar contrasena');
    }
}

// Initialize on page load
initLogin();
