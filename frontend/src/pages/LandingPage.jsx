import React, { useState } from 'react';
import { Link, Navigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  BrainCircuit,
  CheckCircle2,
  Clock,
  CopyCheck,
  Cpu,
  Database,
  Eye,
  Gauge,
  GitBranch,
  LayoutDashboard,
  LifeBuoy,
  Menu,
  ShieldCheck,
  Smile,
  Sparkles,
  Tags,
  Ticket,
  TrendingUp,
  UserCheck,
  Workflow,
  Zap,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { homeRouteForRole } from '../components/ProtectedRoute';

const MODAL_COPY = {
  contact: {
    title: 'Contact SmartDesk AI Support',
    body: 'Need assistance with onboarding or enterprise deployment? Sign in to submit a support request directly to the IT Helpdesk team, or create a new account to get started.',
  },
  privacy: {
    title: 'Privacy Policy',
    body: 'SmartDesk AI processes ticket titles, descriptions, and account metadata strictly to provide IT service management, automated routing, and SLA tracking within your organization.',
  },
  terms: {
    title: 'Terms & Conditions',
    body: "Use of the SmartDesk AI Helpdesk portal is governed by your organization's IT Service Management and acceptable use policies. Access is role-restricted across End Users, Technicians, and Administrators.",
  },
};

export default function LandingPage() {
  const { authenticated, user, loading } = useAuth();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [modalKey, setModalKey] = useState(null);

  if (!loading && authenticated && user) {
    return <Navigate to={homeRouteForRole(user.role)} replace />;
  }

  const activeModal = modalKey ? MODAL_COPY[modalKey] : null;

  return (
    <div className="landing-scope">
      <header className="landing-nav">
        <div className="container nav-inner">
          <a href="#home" className="brand">
            <span className="brand-mark"><LifeBuoy size={18} /></span>
            <span>SmartDesk AI</span>
          </a>

          <ul className="nav-links">
            <li><a href="#home">Home</a></li>
            <li><a href="#features">Features</a></li>
            <li><a href="#ai-capabilities">AI Capabilities</a></li>
            <li><a href="#how-it-works">How It Works</a></li>
            <li><a href="#about">About Us</a></li>
          </ul>

          <div className="nav-actions">
            <Link to="/login" className="btn btn-ghost">Sign In</Link>
            <Link to="/register" className="btn btn-primary">Sign Up</Link>
          </div>

          <button
            type="button"
            className="mobile-toggle"
            aria-label="Toggle navigation"
            aria-expanded={mobileOpen}
            onClick={() => setMobileOpen((v) => !v)}
          >
            <Menu size={20} />
          </button>
        </div>
      </header>

      <div className={`mobile-drawer ${mobileOpen ? 'open' : ''}`}>
        <a href="#home" className="mobile-nav-link" onClick={() => setMobileOpen(false)}>Home</a>
        <a href="#features" className="mobile-nav-link" onClick={() => setMobileOpen(false)}>Features</a>
        <a href="#ai-capabilities" className="mobile-nav-link" onClick={() => setMobileOpen(false)}>AI Capabilities</a>
        <a href="#how-it-works" className="mobile-nav-link" onClick={() => setMobileOpen(false)}>How It Works</a>
        <a href="#about" className="mobile-nav-link" onClick={() => setMobileOpen(false)}>About Us</a>
        <div className="mobile-drawer-actions">
          <Link to="/login" className="btn btn-outline" style={{ flex: 1 }}>Sign In</Link>
          <Link to="/register" className="btn btn-primary" style={{ flex: 1 }}>Sign Up</Link>
        </div>
      </div>

      {/* HERO SECTION */}
      <section className="hero-section" id="home">
        <div className="container hero-grid">
          <div className="hero-copy">
            <span className="eyebrow"><Sparkles size={14} /> AI-Powered IT Service Management</span>
            <h1>Transform IT Support with Intelligent AI.</h1>
            <p>
              Manage IT service requests smarter with AI-powered ticket classification, intelligent assignment, automated recommendations, and real-time analytics.
            </p>
            <div className="hero-cta-row">
              <Link to="/register" className="btn btn-primary btn-lg">
                <span>Get Started Free</span>
                <ArrowRight size={17} />
              </Link>
              <a href="#features" className="btn btn-outline btn-lg">Explore Features</a>
            </div>
            <div className="hero-meta-row">
              <span><CheckCircle2 size={15} /> ML Ticket Classification</span>
              <span><CheckCircle2 size={15} /> Automated SLA Monitoring</span>
              <span><CheckCircle2 size={15} /> Role-Based ITSM Portals</span>
            </div>
          </div>

          <div className="preview-window" aria-label="SmartDesk AI Operations Dashboard Preview">
            <div className="preview-topbar">
              <div className="preview-dots"><span /><span /><span /></div>
              <div className="preview-url">smartdesk-ai / admin / dashboard</div>
              <span className="mini-pill green">Live Sync</span>
            </div>

            <div className="preview-shell">
              <div className="preview-rail" aria-hidden="true">
                <span className="rail-dot active"><LayoutDashboard size={15} /></span>
                <span className="rail-dot"><Ticket size={15} /></span>
                <span className="rail-dot"><Sparkles size={15} /></span>
                <span className="rail-dot"><BookOpen size={15} /></span>
                <span className="rail-dot"><BarChart3 size={15} /></span>
              </div>

              <div className="preview-body">
                <div className="preview-kpi-row">
                  <div className="preview-kpi">
                    <small>Open Tickets</small>
                    <strong>24</strong>
                    <span className="kpi-sub" style={{ color: 'var(--warning)' }}>4 awaiting triage</span>
                  </div>
                  <div className="preview-kpi">
                    <small>Resolved Tickets</small>
                    <strong>186</strong>
                    <span className="kpi-sub">94.2% SLA met</span>
                  </div>
                  <div className="preview-kpi">
                    <small>AI Auto-Routed</small>
                    <strong>92%</strong>
                    <span className="kpi-sub">Active ML models</span>
                  </div>
                </div>

                <div className="preview-mid-grid">
                  <div className="preview-card">
                    <div className="preview-card-title">
                      <span>AI Ticket Classification</span>
                      <span className="mini-pill blue">ML Active</span>
                    </div>

                    <div className="preview-ticket-row">
                      <div>
                        <span className="mono-tag">TCK-8412</span>
                        <span style={{ fontWeight: 600, marginLeft: 4 }}>VPN Auth Failure</span>
                      </div>
                      <span className="mini-pill red">High</span>
                    </div>

                    <div className="preview-ticket-row">
                      <div>
                        <span className="mono-tag">TCK-8411</span>
                        <span style={{ fontWeight: 600, marginLeft: 4 }}>Outlook Sync Error</span>
                      </div>
                      <span className="mini-pill amber">Medium</span>
                    </div>

                    <div className="preview-ticket-row">
                      <div>
                        <span className="mono-tag">TCK-8409</span>
                        <span style={{ fontWeight: 600, marginLeft: 4 }}>Monitor Display Port</span>
                      </div>
                      <span className="mini-pill green">Low</span>
                    </div>
                  </div>

                  <div className="preview-card">
                    <div className="preview-card-title">
                      <span>Priority Distribution</span>
                    </div>

                    {[
                      { label: 'Critical', pct: '12%', color: '#dc2626' },
                      { label: 'High', pct: '28%', color: '#ea580c' },
                      { label: 'Medium', pct: '42%', color: '#d97706' },
                      { label: 'Low', pct: '18%', color: '#16a34a' },
                    ].map((row) => (
                      <div className="bar-row" key={row.label}>
                        <div className="bar-label"><span>{row.label}</span><span>{row.pct}</span></div>
                        <div className="bar-track">
                          <div className="bar-fill" style={{ width: row.pct, background: row.color }} />
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="preview-sla-strip">
                  <div style={{ display: 'flex', alignItems: 'center', gap: 7, fontWeight: 600 }}>
                    <ShieldCheck size={15} color="var(--success)" />
                    <span>SLA Monitoring</span>
                  </div>
                  <span style={{ color: 'var(--text-secondary)' }}>First Response: 30m &bull; Resolution Target: 2h–8h</span>
                  <span className="mini-pill green">On Track</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* FEATURES */}
      <section className="section" id="features">
        <div className="container">
          <div className="section-head">
            <h2>Built for Modern IT Service Teams</h2>
            <p>Everything your organization needs to capture, classify, route, and resolve IT support tickets with precision.</p>
          </div>

          <div className="features-grid">
            <div className="feature-card">
              <span className="feature-icon"><Ticket size={20} /></span>
              <h3>Smart Ticket Management</h3>
              <p>Centralize user requests, internal notes, attachments, and public replies in structured enterprise queues.</p>
            </div>
            <div className="feature-card">
              <span className="feature-icon"><Cpu size={20} /></span>
              <h3>AI Ticket Classification</h3>
              <p>Automatically categorize incoming issues across Hardware, Software, Network, and Access using trained ML models.</p>
            </div>
            <div className="feature-card">
              <span className="feature-icon"><GitBranch size={20} /></span>
              <h3>Intelligent Ticket Assignment</h3>
              <p>Route tickets to the best specialist team balanced by active agent workload and team skill alignment.</p>
            </div>
            <div className="feature-card">
              <span className="feature-icon"><Sparkles size={20} /></span>
              <h3>AI Solution Recommendations</h3>
              <p>Equip support agents and end users with instant ML troubleshooting steps and Knowledge Base guidance.</p>
            </div>
            <div className="feature-card">
              <span className="feature-icon"><Clock size={20} /></span>
              <h3>SLA Monitoring</h3>
              <p>Track first-response and resolution due times with live countdowns, breach alerts, and auto-escalation.</p>
            </div>
            <div className="feature-card">
              <span className="feature-icon"><BarChart3 size={20} /></span>
              <h3>Advanced Analytics</h3>
              <p>Monitor ticket volume trends, priority distribution, category load, and technician resolution performance.</p>
            </div>
          </div>
        </div>
      </section>

      {/* AI CAPABILITIES */}
      <section className="section section-muted" id="ai-capabilities">
        <div className="container ai-grid">
          <div>
            <span className="eyebrow"><BrainCircuit size={14} /> Machine Learning &amp; AI Engine</span>
            <h2 style={{ fontSize: 32, fontWeight: 700, letterSpacing: '-0.025em', marginBottom: 12 }}>
              Operational AI Embedded in Every Ticket
            </h2>
            <p style={{ fontSize: 15.5, color: 'var(--text-secondary)' }}>
              SmartDesk AI removes manual triage bottlenecks by analyzing ticket text at submission and surfacing actionable intelligence to your support team.
            </p>

            <div className="ai-list">
              <div className="ai-item">
                <span className="ai-item-icon"><Tags size={17} /></span>
                <div><h4>Automatic Categorization</h4><p>Identifies incident domains directly from user descriptions.</p></div>
              </div>
              <div className="ai-item">
                <span className="ai-item-icon"><Gauge size={17} /></span>
                <div><h4>Priority Prediction</h4><p>Predicts urgency levels so critical incidents never wait.</p></div>
              </div>
              <div className="ai-item">
                <span className="ai-item-icon"><Activity size={17} /></span>
                <div><h4>Sentiment Analysis</h4><p>Highlights urgent or frustrated requests needing fast attention.</p></div>
              </div>
              <div className="ai-item">
                <span className="ai-item-icon"><UserCheck size={17} /></span>
                <div><h4>Smart Agent Recommendations</h4><p>Matches tickets with available specialists by team and capacity.</p></div>
              </div>
              <div className="ai-item">
                <span className="ai-item-icon"><CopyCheck size={17} /></span>
                <div><h4>Similar Ticket Detection</h4><p>Identifies recurring incident patterns across IT categories.</p></div>
              </div>
              <div className="ai-item">
                <span className="ai-item-icon"><BookOpen size={17} /></span>
                <div><h4>Knowledge Recommendations</h4><p>Suggests relevant troubleshooting steps and self-help guides.</p></div>
              </div>
            </div>
          </div>

          <div className="ai-panel-mockup" aria-label="AI Ticket Analysis Preview">
            <div className="ai-mock-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontWeight: 600, fontSize: 14 }}>
                <Sparkles size={16} color="var(--blue-600)" />
                <span>AI Triage &amp; Intelligence Engine</span>
              </div>
              <span className="mini-pill green">Model Online</span>
            </div>

            <div className="ai-mock-box">
              <div style={{ fontSize: 11.5, color: 'var(--text-secondary)', marginBottom: 4 }}>Incoming Ticket Description</div>
              <div style={{ fontSize: 13, fontWeight: 500, color: 'var(--text-primary)' }}>
                &quot;Unable to authenticate corporate VPN client after password update; blocking remote access.&quot;
              </div>
            </div>

            <div className="ai-metrics-pair">
              <div className="ai-mock-box">
                <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Predicted Category</div>
                <div style={{ fontSize: 15, fontWeight: 700, marginTop: 2 }}>Network / VPN</div>
                <span className="mini-pill blue" style={{ marginTop: 6, display: 'inline-block' }}>ML Classifier</span>
              </div>
              <div className="ai-mock-box">
                <div style={{ fontSize: 11, color: 'var(--text-secondary)' }}>Predicted Priority</div>
                <div style={{ fontSize: 15, fontWeight: 700, marginTop: 2, color: 'var(--danger)' }}>High</div>
                <span className="mini-pill amber" style={{ marginTop: 6, display: 'inline-block' }}>SLA: 2 Hours</span>
              </div>
            </div>

            <div className="ai-mock-box">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                <strong style={{ fontSize: 12.5 }}>Recommended Agent &amp; Next Steps</strong>
                <span className="mini-pill green">Lowest Workload</span>
              </div>
              <div style={{ fontSize: 12.5, color: 'var(--text-secondary)' }}>
                1. Reconnect VPN client &bull; 2. Verify network credentials &bull; 3. Route to Networking Team
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section className="section" id="how-it-works">
        <div className="container">
          <div className="section-head">
            <h2>How SmartDesk AI Works</h2>
            <p>A streamlined four-step lifecycle from ticket submission to verified resolution.</p>
          </div>

          <div className="steps-grid">
            <div className="step-card">
              <span className="step-num">STEP 01</span>
              <h3>Submit a Ticket</h3>
              <p>Employees submit issues via the self-service portal or consult the AI IT Assistant for instant answers.</p>
            </div>
            <div className="step-card">
              <span className="step-num">STEP 02</span>
              <h3>AI Analyzes the Issue</h3>
              <p>Machine learning models classify the category, predict priority, and attach troubleshooting suggestions.</p>
            </div>
            <div className="step-card">
              <span className="step-num">STEP 03</span>
              <h3>Intelligent Assignment</h3>
              <p>The platform assigns the ticket to the right specialist team balanced by active queue capacity and SLA targets.</p>
            </div>
            <div className="step-card">
              <span className="step-num">STEP 04</span>
              <h3>Faster Resolution</h3>
              <p>Technicians collaborate with internal notes, apply AI-suggested fixes, and resolve issues before SLA breach.</p>
            </div>
          </div>
        </div>
      </section>

      {/* WHY CHOOSE SMARTDESK AI */}
      <section className="section section-muted" id="about">
        <div className="container">
          <div className="section-head">
            <h2>Why Choose SmartDesk AI?</h2>
            <p>Designed to give IT organizations measurable speed, operational visibility, and higher employee satisfaction.</p>
          </div>

          <div className="benefits-grid">
            <div className="benefit-card">
              <span className="benefit-icon"><Zap size={18} /></span>
              <div><h3>Reduced Resolution Time</h3><p>Eliminate manual ticket sorting so technicians start troubleshooting immediately.</p></div>
            </div>
            <div className="benefit-card">
              <span className="benefit-icon"><TrendingUp size={18} /></span>
              <div><h3>Improved Team Productivity</h3><p>AI-suggested steps and balanced workload routing prevent agent burnout.</p></div>
            </div>
            <div className="benefit-card">
              <span className="benefit-icon"><Workflow size={18} /></span>
              <div><h3>Intelligent Automation</h3><p>Automate category routing, SLA deadline tracking, and escalation alerts.</p></div>
            </div>
            <div className="benefit-card">
              <span className="benefit-icon"><Eye size={18} /></span>
              <div><h3>Better Service Visibility</h3><p>Track every open, overdue, and resolved ticket across teams in one console.</p></div>
            </div>
            <div className="benefit-card">
              <span className="benefit-icon"><Smile size={18} /></span>
              <div><h3>Improved Employee Experience</h3><p>24/7 AI IT Assistant and Knowledge Base empower fast self-service help.</p></div>
            </div>
            <div className="benefit-card">
              <span className="benefit-icon"><Database size={18} /></span>
              <div><h3>Data-Driven IT Decisions</h3><p>Spot recurring incident patterns, category spikes, and team performance trends.</p></div>
            </div>
          </div>
        </div>
      </section>

      {/* FINAL CTA */}
      <section className="cta-section">
        <div className="container cta-box">
          <h2>Experience the Future of IT Support.</h2>
          <p>Bring your IT support operations together with intelligent ticket management and AI-powered assistance.</p>
          <div className="cta-actions">
            <Link to="/register" className="btn btn-white btn-lg">Create Your Account</Link>
            <Link to="/login" className="btn btn-navy-outline btn-lg">Sign In</Link>
          </div>
        </div>
      </section>

      {/* FOOTER */}
      <footer className="landing-footer">
        <div className="container">
          <div className="footer-grid">
            <div className="footer-brand">
              <a href="#home" className="brand">
                <span className="brand-mark"><LifeBuoy size={18} /></span>
                <span>SmartDesk AI</span>
              </a>
              <p>Enterprise AI Helpdesk Ticketing Solution for IT Services. Built for fast triage, transparent SLAs, and reliable service delivery.</p>
            </div>

            <div className="footer-col">
              <h4>Product</h4>
              <ul>
                <li><a href="#features">Features</a></li>
                <li><a href="#ai-capabilities">AI Capabilities</a></li>
                <li><a href="#how-it-works">How It Works</a></li>
                <li><Link to="/login">Sign In</Link></li>
                <li><Link to="/register">Create Account</Link></li>
              </ul>
            </div>

            <div className="footer-col">
              <h4>Company</h4>
              <ul>
                <li><a href="#about">About Us</a></li>
                <li><button type="button" onClick={() => setModalKey('contact')}>Contact Us</button></li>
              </ul>
            </div>

            <div className="footer-col">
              <h4>Legal</h4>
              <ul>
                <li><button type="button" onClick={() => setModalKey('privacy')}>Privacy Policy</button></li>
                <li><button type="button" onClick={() => setModalKey('terms')}>Terms &amp; Conditions</button></li>
              </ul>
            </div>
          </div>

          <div className="footer-bottom">
            <span>© 2026 SmartDesk AI · Enterprise ITSM Platform</span>
          </div>
        </div>
      </footer>

      {activeModal && (
        <div
          className="info-modal-backdrop open"
          role="dialog"
          aria-modal="true"
          onClick={(e) => {
            if (e.target === e.currentTarget) setModalKey(null);
          }}
        >
          <div className="info-modal">
            <h3>{activeModal.title}</h3>
            <p>{activeModal.body}</p>
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <button type="button" className="btn btn-primary" onClick={() => setModalKey(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
