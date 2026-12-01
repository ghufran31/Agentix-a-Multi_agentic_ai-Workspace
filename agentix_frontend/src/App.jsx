
import { Navigate, Route, Routes } from "react-router-dom"
import { LandingPage } from "@/pages/LandingPage"
import { LoginPage } from "@/pages/auth/LoginPage"
import { RegisterPage } from "@/pages/auth/RegisterPage"

import { ManualLayout } from "@/components/layout/ManualLayout"
import { AgentLayout } from "@/components/layout/AgentLayout"
import { ProtectedRoute } from "@/components/auth/ProtectedRoute"

import { DashboardPage } from "@/pages/dashboard/DashboardPage"
import { ManualDashboardPage } from "@/pages/dashboard/ManualDashboardPage"
import { SettingsPage } from "@/pages/settings/SettingsPage"
import { CompanyPage } from "@/pages/company/CompanyPage"
import { DepartmentsPage } from "@/pages/workforce/DepartmentsPage"
import { EmployeesPage } from "@/pages/workforce/EmployeesPage"
import { SkillsPage } from "@/pages/workforce/SkillsPage"
import { EmployeeProfilePage } from "@/pages/workforce/EmployeeProfilePage"
import { ProjectsPage } from "@/pages/projects/ProjectsPage"
import { ProjectDetailPage } from "@/pages/projects/ProjectDetailPage"
import { DocumentsPage } from "@/pages/documents/DocumentsPage"
import { IntegrationsPage } from "@/pages/integrations/IntegrationsPage"
import { ProfilePage } from "@/pages/profile/ProfilePage"
import { RecommendationsPage } from "@/pages/recommendations/RecommendationsPage"
import { AgentManagementPage } from "@/pages/agents/AgentManagementPage"

import { LivingWorkspacePage } from "@/pages/agents/workspace/LivingWorkspacePage"

function Placeholder({ name }) {
  return (
    <div className="p-10 text-center text-cyan-500 font-mono">
      <h1 className="text-xl font-bold uppercase">{name}</h1>
      <p className="text-xs mt-2">Module under construction...</p>
    </div>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<LandingPage />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<ManualLayout />}>
          <Route path="dashboard" element={<ManualDashboardPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="company" element={<CompanyPage />} />
          <Route path="workforce/departments" element={<DepartmentsPage />} />
          <Route path="workforce/employees" element={<EmployeesPage />} />
          <Route path="workforce/employees/:id/profile" element={<EmployeeProfilePage />} />
          <Route path="workforce/skills" element={<SkillsPage />} />
          <Route path="projects" element={<ProjectsPage />} />
          <Route path="projects/:id" element={<ProjectDetailPage />} />
          <Route path="documents" element={<DocumentsPage />} />
          <Route path="integrations" element={<IntegrationsPage />} />
          <Route path="recommendations" element={<RecommendationsPage />} />
          <Route path="ai-agents" element={<AgentManagementPage />} />
          <Route path="profile" element={<ProfilePage />} />
        </Route>

        <Route path="agents" element={<LivingWorkspacePage />} />
        <Route element={<AgentLayout />}>
          <Route path="agents/dashboard" element={<DashboardPage />} />
          <Route path="agents/company" element={<CompanyPage />} />
          <Route path="agents/profile" element={<ProfilePage />} />

          <Route path="agents/logs" element={<Placeholder name="System Logs" />} />
          <Route path="agents/activity" element={<Placeholder name="Activity Monitor" />} />
          <Route path="agents/settings" element={<Placeholder name="Agent Settings" />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}
