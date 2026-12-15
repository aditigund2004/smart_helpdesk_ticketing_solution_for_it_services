import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import ToastContainer from './components/ToastContainer';
import ProtectedRoute from './components/ProtectedRoute';

import LandingPage from './pages/LandingPage';
import FeatureBlockedPage from './pages/FeatureBlockedPage';
import ProfilePage from './pages/ProfilePage';
import LoginPage from './pages/auth/LoginPage';
import RegisterPage from './pages/auth/RegisterPage';
import { ForgotPasswordPage, ResetPasswordPage, VerifyOtpPage } from './pages/auth/ForgotPasswordPages';

import UserDashboardPage from './pages/user/UserDashboardPage';
import CreateTicketPage from './pages/user/CreateTicketPage';
import UserTicketDetailPage from './pages/user/UserTicketDetailPage';
import ChatbotPage from './pages/user/ChatbotPage';
import { KbArticlePage, KbCategoryPage, KnowledgeBaseHomePage } from './pages/user/KnowledgeBasePage';

import TechDashboardPage from './pages/technician/TechDashboardPage';
import TechTicketsPage from './pages/technician/TechTicketsPage';
import TechTicketDetailPage from './pages/technician/TechTicketDetailPage';
import TechReportsPage from './pages/technician/TechReportsPage';
import TechAiInsightsPage from './pages/technician/TechAiInsightsPage';

import AdminDashboardPage from './pages/admin/AdminDashboardPage';
import AdminTicketsPage from './pages/admin/AdminTicketsPage';
import AdminTicketDetailPage from './pages/admin/AdminTicketDetailPage';
import AdminReportsPage from './pages/admin/AdminReportsPage';
import AdminAiInsightsPage from './pages/admin/AdminAiInsightsPage';
import AdminAutomationPage from './pages/admin/AdminAutomationPage';
import AdminCompanyPage from './pages/admin/AdminCompanyPage';
import AdminSettingsPage from './pages/admin/AdminSettingsPage';

import SaasDashboardPage from './pages/saas/SaasDashboardPage';
import SaasCompaniesPage from './pages/saas/SaasCompaniesPage';
import { SaasCompanyEditPage, SaasCompanyNewPage } from './pages/saas/SaasCompanyForms';
import SaasUsersPage from './pages/saas/SaasUsersPage';
import SaasActivityLogsPage from './pages/saas/SaasActivityLogsPage';
import SaasImpersonationPage from './pages/saas/SaasImpersonationPage';
import { SaasFeatureDetailPage, SaasPlatformConfigPage } from './pages/saas/SaasPlatformPages';
import SaasAnnouncementsPage from './pages/saas/SaasAnnouncementsPage';
import { SaasRoleDetailPage, SaasRolesPage } from './pages/saas/SaasRolesPages';
import SaasPlansPage from './pages/saas/SaasPlansPage';
import SaasSubscriptionsPage from './pages/saas/SaasSubscriptionsPage';
import SaasSubscriptionDetailPage from './pages/saas/SaasSubscriptionDetailPage';
import SaasBillingPage from './pages/saas/SaasBillingPage';
import SaasTransactionDetailPage from './pages/saas/SaasTransactionDetailPage';
import SaasInvoicesPage from './pages/saas/SaasInvoicesPage';
import SaasInvoiceDetailPage from './pages/saas/SaasInvoiceDetailPage';
import SaasRevenueReportsPage from './pages/saas/SaasRevenueReportsPage';
import {
  SaasAiMonitoringPage,
  SaasAuditLogsPage,
  SaasNotificationsPage,
  SaasSystemHealthPage,
  SaasTicketDetailPage,
  SaasTicketsPage,
} from './pages/saas/SaasSupportPages';
import {
  SaasBackupsPage,
  SaasEmailSettingsPage,
  SaasHelpSupportPage,
  SaasReportsPage,
  SaasSecuritySettingsPage,
  SaasSettingsPage,
} from './pages/saas/SaasReportsAndAdminPages';

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <ToastContainer />
        <Routes>
          {/* Public & Auth Routes */}
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/auth/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/auth/register" element={<RegisterPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/auth/user-forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/auth/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/auth/technician-forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/verify-otp" element={<VerifyOtpPage />} />
          <Route path="/auth/verify-otp" element={<VerifyOtpPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/auth/reset-password" element={<ResetPasswordPage />} />
          <Route path="/auth/user_reset-password" element={<ResetPasswordPage />} />
          <Route path="/feature-blocked" element={<FeatureBlockedPage />} />
          <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
          <Route path="/auth/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />

          {/* User / Employee Portal */}
          <Route path="/user/dashboard" element={<ProtectedRoute roles={['user']} requiredPerm="tickets.core"><UserDashboardPage /></ProtectedRoute>} />
          <Route path="/ticket/dashboard" element={<ProtectedRoute roles={['user']} requiredPerm="tickets.core"><UserDashboardPage /></ProtectedRoute>} />
          <Route path="/ticket/create" element={<ProtectedRoute roles={['user']} requiredPerm={['tickets.core', 'create']} requiredFeature="ticket_management" featureLabel="Ticket Creation"><CreateTicketPage /></ProtectedRoute>} />
          <Route path="/ticket/detail/:id" element={<ProtectedRoute roles={['user']} requiredPerm="tickets.core"><UserTicketDetailPage /></ProtectedRoute>} />
          <Route path="/chatbot" element={<ProtectedRoute roles={['user', 'technician', 'company_admin', 'admin']} requiredPerm="chatbot.assistant" requiredFeature="chatbot" featureLabel="AI IT Assistant"><ChatbotPage /></ProtectedRoute>} />
          <Route path="/chatbot/chat" element={<ProtectedRoute roles={['user', 'technician', 'company_admin', 'admin']} requiredPerm="chatbot.assistant" requiredFeature="chatbot" featureLabel="AI IT Assistant"><ChatbotPage /></ProtectedRoute>} />
          <Route path="/knowledge-base" element={<ProtectedRoute roles={['user', 'technician', 'company_admin', 'admin']} requiredPerm="kb.articles" requiredFeature="knowledge_base" featureLabel="Knowledge Base"><KnowledgeBaseHomePage /></ProtectedRoute>} />
          <Route path="/knowledge-base/category/:category" element={<ProtectedRoute roles={['user', 'technician', 'company_admin', 'admin']} requiredPerm="kb.articles" requiredFeature="knowledge_base" featureLabel="Knowledge Base"><KbCategoryPage /></ProtectedRoute>} />
          <Route path="/knowledge-base/article/:id" element={<ProtectedRoute roles={['user', 'technician', 'company_admin', 'admin']} requiredPerm="kb.articles" requiredFeature="knowledge_base" featureLabel="Knowledge Base"><KbArticlePage /></ProtectedRoute>} />

          {/* Technician Portal */}
          <Route path="/technician/dashboard" element={<ProtectedRoute roles={['technician']} requiredPerm="tickets.core"><TechDashboardPage /></ProtectedRoute>} />
          <Route path="/technician/ticket-management" element={<ProtectedRoute roles={['technician']} requiredPerm="tickets.core"><TechTicketsPage /></ProtectedRoute>} />
          <Route path="/technician/ticket/:id" element={<ProtectedRoute roles={['technician']} requiredPerm="tickets.core"><TechTicketDetailPage /></ProtectedRoute>} />
          <Route path="/technician/reports" element={<ProtectedRoute roles={['technician']} requiredPerm="reports.analytics" requiredFeature="reports_export" featureLabel="Analytics & Reports"><TechReportsPage /></ProtectedRoute>} />
          <Route path="/technician/ai-insights" element={<ProtectedRoute roles={['technician']} requiredPerm="tickets.ai" requiredFeature="ai_triage" featureLabel="AI Insights"><TechAiInsightsPage /></ProtectedRoute>} />
          <Route path="/technician/knowledge-base" element={<ProtectedRoute roles={['technician']} requiredPerm="kb.articles" requiredFeature="knowledge_base" featureLabel="Knowledge Base"><KnowledgeBaseHomePage portalRole="technician" /></ProtectedRoute>} />

          {/* Company Admin Portal */}
          <Route path="/admin/dashboard" element={<ProtectedRoute roles={['company_admin', 'admin']}><AdminDashboardPage /></ProtectedRoute>} />
          <Route path="/admin/ticket-management" element={<ProtectedRoute roles={['company_admin', 'admin']} requiredPerm="tickets.core" requiredFeature="ticket_management" featureLabel="Ticket Management"><AdminTicketsPage /></ProtectedRoute>} />
          <Route path="/admin/ticket/:id" element={<ProtectedRoute roles={['company_admin', 'admin']} requiredPerm="tickets.core"><AdminTicketDetailPage /></ProtectedRoute>} />
          <Route path="/admin/reports" element={<ProtectedRoute roles={['company_admin', 'admin']} requiredPerm="reports.analytics" requiredFeature="reports_export" featureLabel="Analytics & Reports"><AdminReportsPage /></ProtectedRoute>} />
          <Route path="/admin/ai-insights" element={<ProtectedRoute roles={['company_admin', 'admin']} requiredPerm="tickets.ai" requiredFeature="ai_triage" featureLabel="AI Insights"><AdminAiInsightsPage /></ProtectedRoute>} />
          <Route path="/admin/automation" element={<ProtectedRoute roles={['company_admin', 'admin']} requiredPerm={['automation.workflows', 'manage']} requiredFeature="automation_rules" featureLabel="Workflow Automation"><AdminAutomationPage /></ProtectedRoute>} />
          <Route path="/admin/company" element={<ProtectedRoute roles={['company_admin', 'admin']}><AdminCompanyPage /></ProtectedRoute>} />
          <Route path="/admin/settings" element={<ProtectedRoute roles={['company_admin', 'admin']} requiredPerm="users.directory"><AdminSettingsPage /></ProtectedRoute>} />
          <Route path="/admin/knowledge-base" element={<ProtectedRoute roles={['company_admin', 'admin']} requiredPerm="kb.articles" requiredFeature="knowledge_base" featureLabel="Knowledge Base"><KnowledgeBaseHomePage portalRole="company_admin" /></ProtectedRoute>} />

          {/* SaaS Super Admin Console */}
          <Route path="/saas/dashboard" element={<ProtectedRoute roles={['super_admin']}><SaasDashboardPage /></ProtectedRoute>} />
          <Route path="/saas/companies" element={<ProtectedRoute roles={['super_admin']}><SaasCompaniesPage /></ProtectedRoute>} />
          <Route path="/saas/companies/new" element={<ProtectedRoute roles={['super_admin']}><SaasCompanyNewPage /></ProtectedRoute>} />
          <Route path="/saas/companies/:id/edit" element={<ProtectedRoute roles={['super_admin']}><SaasCompanyEditPage /></ProtectedRoute>} />
          <Route path="/saas/users" element={<ProtectedRoute roles={['super_admin']}><SaasUsersPage /></ProtectedRoute>} />
          <Route path="/saas/impersonation" element={<ProtectedRoute roles={['super_admin']}><SaasImpersonationPage /></ProtectedRoute>} />
          <Route path="/saas/activity-logs" element={<ProtectedRoute roles={['super_admin']}><SaasActivityLogsPage /></ProtectedRoute>} />
          <Route path="/saas/platform-config" element={<ProtectedRoute roles={['super_admin']}><SaasPlatformConfigPage /></ProtectedRoute>} />
          <Route path="/saas/features/:featureKey" element={<ProtectedRoute roles={['super_admin']}><SaasFeatureDetailPage /></ProtectedRoute>} />
          <Route path="/saas/roles" element={<ProtectedRoute roles={['super_admin']}><SaasRolesPage /></ProtectedRoute>} />
          <Route path="/saas/roles/:roleKey" element={<ProtectedRoute roles={['super_admin']}><SaasRoleDetailPage /></ProtectedRoute>} />
          <Route path="/saas/announcements" element={<ProtectedRoute roles={['super_admin']}><SaasAnnouncementsPage /></ProtectedRoute>} />
          <Route path="/saas/plans" element={<ProtectedRoute roles={['super_admin']}><SaasPlansPage /></ProtectedRoute>} />
          <Route path="/saas/subscriptions" element={<ProtectedRoute roles={['super_admin']}><SaasSubscriptionsPage /></ProtectedRoute>} />
          <Route path="/saas/subscriptions/:companyId" element={<ProtectedRoute roles={['super_admin']}><SaasSubscriptionDetailPage /></ProtectedRoute>} />
          <Route path="/saas/billing" element={<ProtectedRoute roles={['super_admin']}><SaasBillingPage /></ProtectedRoute>} />
          <Route path="/saas/billing/transactions/:txnId" element={<ProtectedRoute roles={['super_admin']}><SaasTransactionDetailPage /></ProtectedRoute>} />
          <Route path="/saas/invoices" element={<ProtectedRoute roles={['super_admin']}><SaasInvoicesPage /></ProtectedRoute>} />
          <Route path="/saas/invoices/:id" element={<ProtectedRoute roles={['super_admin']}><SaasInvoiceDetailPage /></ProtectedRoute>} />
          <Route path="/saas/revenue-reports" element={<ProtectedRoute roles={['super_admin']}><SaasRevenueReportsPage /></ProtectedRoute>} />
          <Route path="/saas/tickets" element={<ProtectedRoute roles={['super_admin']}><SaasTicketsPage /></ProtectedRoute>} />
          <Route path="/saas/tickets/:id" element={<ProtectedRoute roles={['super_admin']}><SaasTicketDetailPage /></ProtectedRoute>} />
          <Route path="/saas/system-health" element={<ProtectedRoute roles={['super_admin']}><SaasSystemHealthPage /></ProtectedRoute>} />
          <Route path="/saas/ai-monitoring" element={<ProtectedRoute roles={['super_admin']}><SaasAiMonitoringPage /></ProtectedRoute>} />
          <Route path="/saas/audit-logs" element={<ProtectedRoute roles={['super_admin']}><SaasAuditLogsPage /></ProtectedRoute>} />
          <Route path="/saas/notifications" element={<ProtectedRoute roles={['super_admin']}><SaasNotificationsPage /></ProtectedRoute>} />
          <Route path="/saas/analytics" element={<ProtectedRoute roles={['super_admin']}><SaasReportsPage mode="analytics" /></ProtectedRoute>} />
          <Route path="/saas/org-reports" element={<ProtectedRoute roles={['super_admin']}><SaasReportsPage mode="org-reports" /></ProtectedRoute>} />
          <Route path="/saas/user-reports" element={<ProtectedRoute roles={['super_admin']}><SaasReportsPage mode="user-reports" /></ProtectedRoute>} />
          <Route path="/saas/ticket-reports" element={<ProtectedRoute roles={['super_admin']}><SaasReportsPage mode="ticket-reports" /></ProtectedRoute>} />
          <Route path="/saas/ai-reports" element={<ProtectedRoute roles={['super_admin']}><SaasReportsPage mode="ai-reports" /></ProtectedRoute>} />
          <Route path="/saas/settings" element={<ProtectedRoute roles={['super_admin']}><SaasSettingsPage /></ProtectedRoute>} />
          <Route path="/saas/email-settings" element={<ProtectedRoute roles={['super_admin']}><SaasEmailSettingsPage /></ProtectedRoute>} />
          <Route path="/saas/security-settings" element={<ProtectedRoute roles={['super_admin']}><SaasSecuritySettingsPage /></ProtectedRoute>} />
          <Route path="/saas/backups" element={<ProtectedRoute roles={['super_admin']}><SaasBackupsPage /></ProtectedRoute>} />
          <Route path="/saas/help-support" element={<ProtectedRoute roles={['super_admin']}><SaasHelpSupportPage /></ProtectedRoute>} />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
