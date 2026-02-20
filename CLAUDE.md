# Flask SPA Starter - AI Assistant Notes

## Project Overview
- **Type**: Flask + Vanilla JS SPA template with SQL Server
- **Purpose**: Reusable starter for admin panel applications
- **Auth**: Session-based (frontend) + API Key (integrations)

## Architecture
- Backend: Flask with Blueprint pattern, static methods on models
- Frontend: Vanilla JS (no frameworks), CSS variables for theming
- Database: SQL Server 2008+ via pyodbc
- Single-database (no multi-tenant)

## Key Patterns
- `Database.get_connection()` - no parameters, uses env vars
- Models use static methods with `Database.get_connection()`
- Routes use Flask Blueprints
- Auth decorators: `@administrador_required`, `@csrf_required`, `@api_key_or_login_required`
- i18n: `t('namespace.key')` in JS, `data-i18n="namespace.key"` in HTML
- Theme: `data-theme="dark"` on `<html>`, `data-color-theme="rubi"` for colors

## File Organization
- `page-common.js`: Shared IIFE with `window.PageCommon` (theme, auth, menu, CSRF)
- `data-grid.js`: `DataGrid` class for tables with filtering/sorting
- `grid-filters.js`: `GridFilters` class for column filter popups
- `sidebar.js`: Sidebar navigation component
- Admin pages have inline `<script>` blocks
- All styles in single `css/styles.css`

## Roles
- `usuario` (level 1), `administrador` (level 2), `superusuario` (level 3)
- Session expiration: 2h / 8h / 7d respectively

## Version
- `APP_VERSION` constant in `backend/app.py`
- Increment on each change (semver: vMAJOR.MINOR.PATCH)

## i18n Files
- 3 files: `es.json`, `en.json`, `fr.json` in `frontend/js/i18n/`
- New keys must go in all 3 files

## Adding Features
1. Create model in `backend/models/`
2. Create route in `backend/routes/`
3. Register blueprint in `backend/app.py`
4. Create HTML page in `frontend/`
5. Add route for page in `app.py`
6. Add to sidebar navigation
7. Add i18n keys
