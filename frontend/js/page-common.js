// ============================================
// ARCHIVO: js/page-common.js
// Descripcion: Funciones comunes reutilizables para todas las paginas admin/usuario
// Extrae el codigo duplicado de theme, auth, logo, menu, password, csrf, utilidades
// ============================================

(function() {
    'use strict';

    // ==================== CONFIGURACION ====================
    const hostname = window.location.hostname;
    const protocol = window.location.protocol;
    const isLocalhost = hostname === 'localhost' || hostname === '127.0.0.1';
    const API_URL = isLocalhost ? `${protocol}//${hostname}:5000` : `${protocol}//${hostname}`;

    let currentUser = null;
    let csrfToken = null;

    // ==================== TEMAS DE COLOR ====================
    const COLOR_THEMES = {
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

    // ==================== TEMA (DARK/LIGHT) ====================
    function loadTheme() {
        const savedTheme = localStorage.getItem('theme') || 'dark';
        applyTheme(savedTheme);
    }

    function applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        const icon = document.getElementById('theme-icon');
        if (icon) icon.textContent = theme === 'dark' ? '☀️' : '🌙';
    }

    function toggleTheme() {
        const current = document.documentElement.getAttribute('data-theme');
        const newTheme = current === 'dark' ? 'light' : 'dark';
        localStorage.setItem('theme', newTheme);
        applyTheme(newTheme);
    }

    // ==================== COLOR THEME ====================
    function applyColorTheme(tema) {
        if (!COLOR_THEMES[tema]) tema = 'rubi';
        const colors = COLOR_THEMES[tema];
        document.documentElement.setAttribute('data-color-theme', tema);
        localStorage.setItem('colorTheme', tema);
        document.documentElement.style.setProperty('--primary', colors.primary, 'important');
        document.documentElement.style.setProperty('--primary-dark', colors.primaryDark, 'important');
        document.documentElement.style.setProperty('--primary-light', colors.primaryLight, 'important');
    }

    // ==================== LOGO ESTATICO ====================
    function cargarLogoEmpresa() {
        // Load color theme from localStorage (no server fetch needed)
        const savedTheme = localStorage.getItem('colorTheme') || 'rubi';
        applyColorTheme(savedTheme);

        // Set static logo on all logo elements
        const logoElements = document.querySelectorAll('.logo, #header-logo');
        logoElements.forEach(el => {
            el.src = 'assets/logo.png';
            el.style.filter = 'brightness(0) invert(1)';
            el.style.visibility = 'visible';
        });

        // Set static favicon
        let faviconLink = document.querySelector('link[rel="icon"]');
        if (!faviconLink) {
            faviconLink = document.createElement('link');
            faviconLink.rel = 'icon';
            document.head.appendChild(faviconLink);
        }
        faviconLink.href = 'assets/favicon.ico';

        // Make logo clickable -> go to home
        const headerLogo = document.querySelector('.header-logo');
        if (headerLogo) {
            headerLogo.style.cursor = 'pointer';
            headerLogo.addEventListener('click', () => {
                window.location.href = 'index.html';
            });
        }
    }

    // ==================== ACORDEON ====================
    function toggleAccordion(header) {
        const accordion = header.closest('.sidebar-accordion');
        accordion.classList.toggle('expanded');
    }

    // ==================== MENU USUARIO ====================
    function toggleUserMenu() {
        const dropdown = document.getElementById('menu-dropdown');
        dropdown.classList.toggle('show');
        // Cerrar sidebar movil si esta abierto
        if (dropdown.classList.contains('show')) {
            const mobileMenu = document.getElementById('mobile-menu-panel');
            if (mobileMenu) {
                mobileMenu.remove();
                const overlay = document.querySelector('.sidebar-overlay');
                if (overlay) overlay.style.display = '';
            }
        }
    }

    // Cerrar menu al hacer clic fuera
    document.addEventListener('click', (e) => {
        const menuContainer = document.querySelector('.menu-container');
        const dropdown = document.getElementById('menu-dropdown');
        if (menuContainer && !menuContainer.contains(e.target) && dropdown) {
            dropdown.classList.remove('show');
        }
    });

    // ==================== AUTENTICACION ====================

    /**
     * Verifica autenticacion y opcionalmente restringe acceso por rol.
     * @param {string} requiredRole - 'usuario' | 'administrador' | 'superusuario'
     *   'usuario' = cualquier usuario autenticado
     *   'administrador' = admin o superusuario
     *   'superusuario' = solo superusuario
     * @returns {object|null} datos del usuario o null si redirige
     */
    async function checkAuth(requiredRole) {
        try {
            const response = await fetch(`${API_URL}/api/current-user`, { credentials: 'include' });
            if (!response.ok) {
                window.location.href = 'login.html';
                return null;
            }
            const data = await response.json();
            currentUser = data;

            // Actualizar UI con datos del usuario
            const nameDisplay = document.getElementById('user-name-display');
            const menuName = document.getElementById('menu-user-name');
            const menuRol = document.getElementById('menu-user-rol');
            if (nameDisplay) nameDisplay.textContent = data.full_name || data.username;
            if (menuName) menuName.textContent = data.full_name || data.username;
            if (menuRol) menuRol.textContent = data.rol;

            // Verificar rol requerido
            if (requiredRole === 'administrador') {
                if (data.rol !== 'administrador' && data.rol !== 'superusuario') {
                    window.location.href = 'index.html';
                    return null;
                }
            } else if (requiredRole === 'superusuario') {
                if (data.rol !== 'superusuario') {
                    window.location.href = 'index.html';
                    return null;
                }
            }

            // Mostrar secciones admin si corresponde
            if (data.rol === 'administrador' || data.rol === 'superusuario') {
                const adminSection = document.getElementById('sidebar-admin-section');
                const configSection = document.getElementById('sidebar-config-section');
                if (adminSection) adminSection.style.display = 'block';
                if (configSection) configSection.style.display = 'block';
            }

            return data;
        } catch (error) {
            console.error('Error checking auth:', error);
            window.location.href = 'login.html';
            return null;
        }
    }

    async function logout() {
        try {
            await fetch(`${API_URL}/api/logout`, { method: 'POST', credentials: 'include' });
        } catch (e) {}
        localStorage.removeItem('csrf_token');
        window.location.href = 'login.html';
    }

    // ==================== CSRF ====================
    async function obtenerCsrfToken() {
        try {
            csrfToken = localStorage.getItem('csrf_token');
            const response = await fetch(`${API_URL}/api/csrf-token`, { credentials: 'include' });
            if (response.ok) {
                const data = await response.json();
                csrfToken = data.csrf_token;
                localStorage.setItem('csrf_token', csrfToken);
            }
        } catch (e) {}
    }

    function getCsrfToken() {
        return csrfToken || localStorage.getItem('csrf_token');
    }

    // ==================== FETCH CON CSRF ====================
    /**
     * Wrapper around fetch that automatically includes credentials and CSRF token.
     * @param {string} url - The URL to fetch
     * @param {object} options - fetch options (method, body, headers, etc.)
     * @returns {Promise<Response>}
     */
    async function fetchWithCsrf(url, options = {}) {
        const headers = options.headers || {};
        if (!headers['Content-Type'] && !(options.body instanceof FormData)) {
            headers['Content-Type'] = 'application/json';
        }
        headers['X-CSRF-Token'] = getCsrfToken();
        return fetch(url, {
            ...options,
            headers,
            credentials: 'include'
        });
    }

    // ==================== CAMBIO DE CONTRASENA ====================
    async function showChangePasswordModal() {
        const modal = document.getElementById('change-password-modal');
        if (!modal) return;
        modal.style.display = 'flex';
        document.getElementById('current-password').value = '';
        document.getElementById('new-password').value = '';
        document.getElementById('confirm-password').value = '';
        document.getElementById('change-password-error').style.display = 'none';
        document.getElementById('change-password-success').style.display = 'none';
        const btn = document.getElementById('change-password-btn');
        btn.disabled = false;
        btn.textContent = t('changePassword.changeButton');

        // Inject password requirements
        const policy = await loadPasswordPolicy();
        const newPwdInput = document.getElementById('new-password');
        let reqContainer = modal.querySelector('.password-requirements');
        if (!reqContainer && newPwdInput) {
            newPwdInput.insertAdjacentHTML('afterend', buildPasswordRequirementsHtml(policy));
            reqContainer = modal.querySelector('.password-requirements');
            newPwdInput.addEventListener('input', function() {
                checkPasswordRequirements(this.value, reqContainer);
            });
        }
        if (reqContainer) checkPasswordRequirements('', reqContainer);
    }

    function hideChangePasswordModal() {
        const modal = document.getElementById('change-password-modal');
        if (modal) modal.style.display = 'none';
    }

    async function handleVoluntaryPasswordChange() {
        const currentPwd = document.getElementById('current-password').value;
        const newPwd = document.getElementById('new-password').value;
        const confirmPwd = document.getElementById('confirm-password').value;
        const errorEl = document.getElementById('change-password-error');
        const successEl = document.getElementById('change-password-success');
        const btn = document.getElementById('change-password-btn');

        errorEl.style.display = 'none';
        successEl.style.display = 'none';

        if (!currentPwd) {
            errorEl.textContent = t('changePassword.currentPasswordRequired');
            errorEl.style.display = 'block';
            return;
        }
        const reqContainer = document.querySelector('#change-password-modal .password-requirements');
        if (reqContainer && !allRequirementsMet(reqContainer)) {
            errorEl.textContent = t('changePassword.minLength');
            errorEl.style.display = 'block';
            return;
        }
        if (newPwd.length < (_passwordPolicy?.min_length || 8)) {
            errorEl.textContent = t('changePassword.minLength');
            errorEl.style.display = 'block';
            return;
        }
        if (newPwd !== confirmPwd) {
            errorEl.textContent = t('changePassword.mismatch');
            errorEl.style.display = 'block';
            return;
        }

        btn.disabled = true;
        btn.textContent = t('changePassword.changing');

        try {
            const response = await fetch(`${API_URL}/api/usuarios/cambiar-password`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRF-Token': getCsrfToken()
                },
                credentials: 'include',
                body: JSON.stringify({ current_password: currentPwd, new_password: newPwd })
            });
            const data = await response.json();
            if (response.ok && data.success) {
                successEl.textContent = t('changePassword.success');
                successEl.style.display = 'block';
                setTimeout(() => hideChangePasswordModal(), 2000);
            } else {
                errorEl.textContent = data.error || t('changePassword.error');
                errorEl.style.display = 'block';
                btn.disabled = false;
                btn.textContent = t('changePassword.changeButton');
            }
        } catch (error) {
            errorEl.textContent = t('changePassword.error');
            errorEl.style.display = 'block';
            btn.disabled = false;
            btn.textContent = t('changePassword.changeButton');
        }
    }

    // Cerrar modal de password al clic fuera (se registra tras DOMContentLoaded)
    function _initPasswordModal() {
        const modal = document.getElementById('change-password-modal');
        if (modal) {
            modal.addEventListener('click', function(e) {
                if (e.target === this) hideChangePasswordModal();
            });
        }
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', _initPasswordModal);
    } else {
        _initPasswordModal();
    }

    // ==================== PASSWORD POLICY ====================
    let _passwordPolicy = null;

    async function loadPasswordPolicy() {
        if (_passwordPolicy) return _passwordPolicy;
        try {
            const resp = await fetch(`${API_URL}/api/password-policy`);
            if (resp.ok) _passwordPolicy = await resp.json();
        } catch (e) { /* fallback defaults */ }
        if (!_passwordPolicy) {
            _passwordPolicy = { min_length: 8, require_uppercase: true, require_lowercase: true, require_number: true, require_special: true };
        }
        return _passwordPolicy;
    }

    function buildPasswordRequirementsHtml(policy) {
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

    function checkPasswordRequirements(password, container) {
        if (!container) return;
        const items = container.querySelectorAll('.password-req-item');
        items.forEach(item => {
            const req = item.getAttribute('data-req');
            let met = false;
            switch (req) {
                case 'min_length': met = password.length >= (_passwordPolicy?.min_length || 8); break;
                case 'uppercase': met = /[A-Z]/.test(password); break;
                case 'lowercase': met = /[a-z]/.test(password); break;
                case 'number': met = /[0-9]/.test(password); break;
                case 'special': met = /[!@#$%^&*()_+\-=\[\]{};':"\\|,.<>/?~`]/.test(password); break;
            }
            item.classList.toggle('met', met);
        });
    }

    function allRequirementsMet(container) {
        if (!container) return true;
        const items = container.querySelectorAll('.password-req-item');
        return Array.from(items).every(i => i.classList.contains('met'));
    }

    // ==================== UTILIDADES ====================
    function formatDate(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleDateString('es-ES', { year: 'numeric', month: '2-digit', day: '2-digit' });
    }

    function formatDateTime(dateString) {
        if (!dateString) return '-';
        const date = new Date(dateString);
        return date.toLocaleDateString('es-ES', { year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
    }

    function formatCurrency(value) {
        if (value === null || value === undefined) return '0,00';
        const num = typeof value === 'string' ? parseFloat(value) : Number(value);
        if (isNaN(num)) return '0,00';
        const fixed = num.toFixed(2);
        const [intPart, decPart] = fixed.split('.');
        const miles = intPart.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
        return miles + ',' + decPart;
    }

    function truncateText(text, maxLength) {
        if (!text) return '';
        if (text.length <= maxLength) return text;
        return text.substring(0, maxLength) + '...';
    }

    function getApiUrl() {
        return API_URL;
    }

    function getCurrentUser() {
        return currentUser;
    }

    // ==================== EXPONER API PUBLICA ====================
    window.PageCommon = {
        // Theme
        loadTheme,
        applyTheme,
        toggleTheme,
        applyColorTheme,
        // Logo
        cargarLogoEmpresa,
        // Accordion
        toggleAccordion,
        // Menu
        toggleUserMenu,
        // Auth
        checkAuth,
        logout,
        // CSRF
        obtenerCsrfToken,
        getCsrfToken,
        fetchWithCsrf,
        // Password
        showChangePasswordModal,
        hideChangePasswordModal,
        handleVoluntaryPasswordChange,
        loadPasswordPolicy,
        buildPasswordRequirementsHtml,
        checkPasswordRequirements,
        allRequirementsMet,
        // Utilities
        formatDate,
        formatDateTime,
        formatCurrency,
        truncateText,
        getApiUrl,
        getCurrentUser,
        // Constants
        API_URL,
        COLOR_THEMES
    };

    // Exponer funciones globales para onclick inline en HTML
    window.loadTheme = loadTheme;
    window.toggleTheme = toggleTheme;
    window.toggleAccordion = toggleAccordion;
    window.toggleUserMenu = toggleUserMenu;
    window.logout = logout;
    window.showChangePasswordModal = showChangePasswordModal;
    window.hideChangePasswordModal = hideChangePasswordModal;
    window.handleVoluntaryPasswordChange = handleVoluntaryPasswordChange;

})();
