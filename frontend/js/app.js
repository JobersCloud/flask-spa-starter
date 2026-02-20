// ============================================
// app.js - Home page JavaScript
// ============================================

document.addEventListener('DOMContentLoaded', async function() {
    // Check authentication
    try {
        const response = await fetch('/api/current-user', { credentials: 'include' });
        if (!response.ok) {
            window.location.href = '/login';
            return;
        }
        const user = await response.json();
        initPage(user);
    } catch (error) {
        console.error('Error checking auth:', error);
        window.location.href = '/login';
    }
});

function initPage(user) {
    // Update welcome message
    const welcomeEl = document.getElementById('welcome-message');
    if (welcomeEl) {
        welcomeEl.textContent = `Welcome, ${user.full_name || user.username}`;
    }

    // Update role badge
    const roleEl = document.getElementById('user-role');
    if (roleEl) {
        roleEl.textContent = user.rol;
        roleEl.className = `role-badge role-${user.rol}`;
    }

    // Load theme from localStorage
    const theme = localStorage.getItem('theme') || 'light';
    document.documentElement.setAttribute('data-theme', theme);

    const colorTheme = localStorage.getItem('colorTheme') || 'rubi';
    document.documentElement.setAttribute('data-color-theme', colorTheme);

    // Setup logout
    const logoutBtn = document.getElementById('logout-btn');
    if (logoutBtn) {
        logoutBtn.addEventListener('click', async () => {
            try {
                const csrfToken = localStorage.getItem('csrf_token');
                await fetch('/api/logout', {
                    method: 'POST',
                    credentials: 'include',
                    headers: { 'X-CSRF-Token': csrfToken || '' }
                });
            } catch (e) {
                // ignore
            }
            localStorage.removeItem('csrf_token');
            window.location.href = '/login';
        });
    }
}
