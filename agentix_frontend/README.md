# 🚀 AGENTIX
### AI-Powered Workforce Management Platform


  <strong>Manage Your Workforce. Organize Projects. Experience Intelligent Automation.</strong>


  A modern, responsive frontend application combining workforce management with an AI-powered agent workspace.


---

## 🌟 About The Project

**Agentix** is a modern workforce management platform designed to simplify organizational operations through an intuitive and interactive user interface.

The application provides two dedicated experiences:

- **Manual Management Dashboard:** For managing companies, employees, departments, projects, and organizational resources.
- **AI Agent Workspace:** A dedicated environment featuring an AI-focused dashboard, agent interactions, visual workflows, and activity interfaces.

The frontend is developed using React and modern web technologies, with a focus on usability, responsive design, reusable components, and a professional SaaS experience.

## ✨ Features

### 🏢 1. Manual Management Dashboard

- Interactive dashboard with organizational statistics.
- Company profile management interface.
- Employee management interface.
- Department management interface.
- Project listing and project details.
- Project requirements and team members interfaces.
- Document management interface.
- Integrations interface.
- User profile and account management.

### 🤖 2. AI Agent Workspace

- Dedicated AI Agent dashboard.
- AI Agent control center.
- Chat-based agent interaction interface.
- Visual agent workflow representation.
- Agent activity and logs interfaces.
- Agent settings and profile interfaces.
- AI-inspired design and interactive visual elements.

### 🎨 3. Modern UI/UX

- Professional SaaS dashboard design.
- Dark and Light theme support.
- Responsive layouts.
- Modern navigation and sidebar.
- Reusable UI component system.
- Smooth transitions and animations.
- Interactive cards, tables, and dialogs.
- Custom 3D visual elements.

### 🔐 4. Authentication Interfaces

- Login page.
- Registration page.
- Protected route handling.
- Authentication state management.
- Role-based UI access components.

## 🛠️ Technology Stack

| Technology | Usage |
|---|---|
| React.js | Frontend development |
| Vite | Development server and build tool |
| Tailwind CSS | Styling and responsive layouts |
| React Router DOM | Application routing |
| Zustand | Global state management |
| TanStack React Query | API data fetching and caching |
| Axios | HTTP requests |
| Lucide React | Icons |
| Three.js | 3D graphics |
| React Three Fiber | React-based 3D rendering |
| React Flow | Workflow visualization |
| Sonner | Toast notifications |

## 📁 Project Structure

```text
agentix-frontend/
│
├── public/
│
├── src/
│   ├── api/
│   │   ├── auth.js
│   │   ├── companies.js
│   │   ├── workforce.js
│   │   ├── projects.js
│   │   ├── agents.js
│   │   ├── recommendations.js
│   │   ├── documents.js
│   │   └── integrations.js
│   │
│   ├── components/
│   │   ├── 3d/
│   │   ├── agents/
│   │   ├── auth/
│   │   ├── layout/
│   │   ├── shared/
│   │   └── ui/
│   │
│   ├── lib/
│   ├── pages/
│   │   ├── agents/
│   │   ├── auth/
│   │   ├── company/
│   │   ├── dashboard/
│   │   ├── projects/
│   │   ├── workforce/
│   │   └── LandingPage.jsx
│   │
│   ├── stores/
│   ├── types/
│   ├── App.jsx
│   ├── index.css
│   └── main.jsx
│
├── .env.example
├── .gitignore
├── index.html
├── jsconfig.json
├── package.json
├── postcss.config.js
├── tailwind.config.js
├── vite.config.js
└── README.md
```

## ⚙️ Getting Started

Follow these steps to run the frontend locally.

### Prerequisites

Make sure you have installed:

- Node.js
- npm
- Visual Studio Code (recommended)

### 1. Clone the Repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
```

### 2. Open the Project Folder

```bash
cd agentix_frontend
```

### 3. Install Dependencies

```bash
npm ci
```

### 4. Configure Environment Variables

Copy `.env.example` to `.env` inside `agentix_frontend`. With blank
Vite URL values, the development server proxies `/api` and `/ws` to
`AGENTIX_DEV_API_TARGET`, which defaults to `http://127.0.0.1:8000`.

**Note:** Never upload your actual `.env` file or private credentials to GitHub.

### 5. Start the Development Server

```bash
npm run dev
```

### 6. Open in Browser

```text
http://127.0.0.1:5173
```

For local Google OAuth, use the same frontend origin in the backend's
`AGENTIX_FRONTEND_INTEGRATIONS_URL` and register the exact local backend
callback URL with Google. Use `127.0.0.1` consistently, or use `localhost`
consistently and change both environment settings to match.

### Production image

The multi-stage build runs Vite with Node and serves the resulting app with
non-root Nginx on port `8080`. In Dokploy, use the repository-relative
Dockerfile `agentix_frontend/Dockerfile`, Docker context `agentix_frontend`,
and the public build arguments in `.env.production.example`. The domain
target is port `8080` and the health endpoint is `/healthz`.

## 🖥️ Application Modules

| Module | Description |
|---|---|
| Landing Page | Public introduction to Agentix |
| Authentication | Login and registration interfaces |
| Dashboard | Organizational overview and statistics |
| Company | Company profile interface |
| Workforce | Employee and department management |
| Projects | Project listing and detailed views |
| AI Agents | AI workspace and agent interactions |
| Documents | Document management interface |
| Integrations | Integration management interface |
| Profile | User account information |

## 👨‍💻 My Role & Contribution

**Role: Frontend Developer**

I contributed to the frontend development of Agentix, focusing on creating a modern, responsive, and user-friendly application.

My responsibilities included:

- Developing the React frontend architecture.
- Designing and implementing dashboard interfaces.
- Building the Manual Management Dashboard.
- Developing the AI Agent Workspace interface.
- Creating reusable UI components.
- Implementing responsive layouts using Tailwind CSS.
- Integrating frontend interfaces with application APIs.
- Implementing global state management using Zustand.
- Working with React Query for API data management.
- Implementing Dark and Light theme functionality.
- Developing custom 3D visual components.
- Building interactive navigation and workflow interfaces.

## 🔮 Future Enhancements

- Enhanced AI workspace visualizations.
- More advanced dashboard analytics.
- Improved accessibility and usability.
- Additional interactive features.
- Further frontend performance optimization.

---
