# Flask SPA Starter

A production-ready template for building Flask + Vanilla JS single-page applications with SQL Server.

## Features

- **Authentication**: Login/logout with Flask-Login, password hashing, CSRF protection
- **User Registration**: Public registration with email verification
- **Role System**: 3 roles (usuario, administrador, superusuario) with decorators
- **API Keys**: Dual authentication (session + API Key) for external integrations
- **Session Management**: Active session tracking with expiration by role
- **Audit Log**: User action logging with filters and pagination
- **Email Configuration**: Multiple SMTP configs with test connection
- **System Parameters**: Key-value configuration store
- **i18n**: Multi-language support (ES, EN, FR) with runtime switching
- **Dark Mode**: Theme toggle with localStorage persistence
- **Color Themes**: 6 color themes (rubi, zafiro, esmeralda, amatista, ambar, grafito)
- **Responsive**: Mobile-first design with sidebar navigation
- **Data Grid**: Reusable grid component with column filters, sorting, pagination
- **Rate Limiting**: Login brute-force protection with Redis
- **Docker**: Production and development Docker configs
- **Swagger**: Auto-generated API documentation at `/apidocs/`

## Quick Start

### Prerequisites

- Python 3.11+
- SQL Server (2008+) with ODBC Driver 18
- Node.js is NOT required (vanilla JS)

### 1. Setup Database

Run the SQL scripts in order against your SQL Server database:

```sql
-- Execute in order:
scripts/sql/01_users.sql
scripts/sql/02_email_config.sql
scripts/sql/03_api_keys.sql
scripts/sql/04_parametros.sql
scripts/sql/05_user_sessions.sql
scripts/sql/06_audit_log.sql
scripts/sql/07_seed_params.sql
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your database credentials
```

### 3. Install Dependencies

```bash
cd backend
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

### 4. Create Admin User

```bash
cd backend
python create_admin.py
```

### 5. Run

```bash
cd backend
python app.py
```

Open http://localhost:5000

### Docker

```bash
# Production
docker-compose up --build

# Development (with hot-reload)
docker-compose -f docker-compose.dev.yml up --build
```

## Project Structure

```
flask-spa-starter/
├── backend/
│   ├── app.py              # Flask main application
│   ├── config/database.py  # SQL Server connection
│   ├── database/users_db.py # User authentication functions
│   ├── models/             # Data models (audit, api_key, email, params, session, user)
│   ├── routes/             # API route blueprints
│   ├── utils/              # Auth decorators, password policy
│   └── data/paises.json    # Country list (ISO 3166-1)
├── frontend/
│   ├── login.html          # Login page
│   ├── register.html       # Registration page
│   ├── index.html          # Home page (after login)
│   ├── usuarios.html       # User management (admin)
│   ├── js/                 # JavaScript modules
│   │   ├── page-common.js  # Shared functionality (theme, auth, menu)
│   │   ├── data-grid.js    # Reusable data grid component
│   │   ├── grid-filters.js # Column filter system
│   │   ├── sidebar.js      # Sidebar navigation
│   │   └── i18n/           # Internationalization (es, en, fr)
│   ├── css/styles.css      # All styles (variables, themes, dark mode)
│   └── assets/             # Logo, favicon
├── scripts/sql/            # Database setup scripts
├── deploy/                 # Linux deployment scripts
├── docker-compose.yml      # Production Docker
└── docker-compose.dev.yml  # Development Docker
```

## API Endpoints

### Public
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/version` | App version |
| GET | `/api/password-policy` | Password requirements |
| POST | `/api/login` | Login |
| POST | `/api/register` | Register new user |
| GET | `/api/registro-habilitado` | Check if registration is enabled |
| GET | `/api/paises` | Country list |

### Authenticated (Session)
| Method | Route | Description |
|--------|-------|-------------|
| POST | `/api/logout` | Logout |
| GET | `/api/current-user` | Current user info |
| GET | `/api/csrf-token` | Get/refresh CSRF token |

### Admin
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/usuarios` | List users |
| POST | `/api/usuarios` | Create user |
| PUT | `/api/usuarios/<id>` | Update user |
| GET/PUT | `/api/parametros` | System parameters |
| GET/POST | `/api/email-config` | SMTP configurations |
| GET | `/api/sesiones` | Active sessions |
| GET | `/api/audit-logs` | Audit logs |

### API Keys
| Method | Route | Description |
|--------|-------|-------------|
| GET | `/api/api-keys` | List user's API keys |
| POST | `/api/api-keys` | Create API key |
| DELETE | `/api/api-keys/<id>` | Delete API key |

## Customization

### Adding a New Page

1. Create `frontend/your-page.html` (copy structure from `usuarios.html`)
2. Add route in `backend/app.py`
3. Add sidebar link in your HTML
4. Add i18n keys in `frontend/js/i18n/*.json`

### Adding a New API Endpoint

1. Create model in `backend/models/`
2. Create route blueprint in `backend/routes/`
3. Register blueprint in `backend/app.py`
4. Add SQL table script in `scripts/sql/`

### Adding a New Language

1. Create `frontend/js/i18n/XX.json` (copy from `es.json`)
2. Add language code to `SUPPORTED_LANGS` in `i18n.js`
3. Add option in language selectors in HTML pages

## Security

- Password hashing with Werkzeug (bcrypt)
- CSRF protection on all mutating endpoints
- Rate limiting on login (5 attempts/minute)
- HttpOnly, Secure, SameSite cookies
- API Key authentication for external integrations
- Role-based access control with decorators

## License

MIT
