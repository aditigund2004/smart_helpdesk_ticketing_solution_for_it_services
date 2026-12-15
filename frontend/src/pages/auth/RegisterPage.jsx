import React, { useEffect, useState } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  LifeBuoy,
  Lock,
  Mail,
  Phone,
  Rocket,
  Tag,
  User,
  Users,
} from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { homeRouteForRole } from '../../components/ProtectedRoute';

const ORG_TYPES = [
  'IT Services',
  'Software & SaaS',
  'Enterprise / Corporate',
  'Healthcare',
  'Finance & Banking',
  'Education',
  'Retail & E-Commerce',
  'Manufacturing',
  'Other',
];

export default function RegisterPage() {
  const { authenticated, user, applySessionPayload, addToast } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const initialInvite = searchParams.get('invite') || '';

  // Default to creating an organization first (no mandatory org dropdown on initial screen)
  const [mode, setMode] = useState(initialInvite ? 'join_org' : 'create_org');

  // Shared user account fields
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);

  // Create Organization fields
  const [orgName, setOrgName] = useState('');
  const [orgEmail, setOrgEmail] = useState('');
  const [contactNumber, setContactNumber] = useState('');
  const [orgType, setOrgType] = useState('IT Services');

  // Join Existing Organization fields
  const [companies, setCompanies] = useState([]);
  const [companiesError, setCompaniesError] = useState('');
  const [companyId, setCompanyId] = useState('');
  const [inviteToken, setInviteToken] = useState(initialInvite);
  const [inviteInfo, setInviteInfo] = useState(null);
  const [inviteChecking, setInviteChecking] = useState(false);

  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiGet('/api/auth/companies')
      .then((res) => {
        setCompanies(res.companies || []);
        setCompaniesError('');
      })
      .catch(() => {
        setCompanies([]);
        setCompaniesError('Unable to load existing organizations right now.');
      });
  }, []);

  useEffect(() => {
    const clean = initialInvite.trim();
    if (!clean) return;
    setInviteChecking(true);
    apiGet(`/api/auth/invitations/${encodeURIComponent(clean)}`)
      .then((res) => {
        if (res.invitation) {
          setInviteInfo(res.invitation);
          setCompanyId(String(res.invitation.company_id));
          if (res.invitation.email) setEmail(res.invitation.email);
        }
      })
      .catch((err) => {
        setInviteInfo(null);
        setError(err.message || 'Invalid or expired invitation link.');
      })
      .finally(() => setInviteChecking(false));
  }, [initialInvite]);

  if (authenticated && user) {
    return <Navigate to={homeRouteForRole(user.role)} replace />;
  }

  const selectedCompany = companies.find((c) => String(c.id) === String(companyId));

  const verifyInviteCode = async () => {
    const clean = inviteToken.trim();
    if (!clean) {
      setInviteInfo(null);
      return;
    }
    setError('');
    setInviteChecking(true);
    try {
      const res = await apiGet(`/api/auth/invitations/${encodeURIComponent(clean)}`);
      setInviteInfo(res.invitation);
      setCompanyId(String(res.invitation.company_id));
      if (res.invitation.email && !email) {
        setEmail(res.invitation.email);
      }
    } catch (err) {
      setInviteInfo(null);
      setError(err.message || 'Invalid or expired invitation code.');
    } finally {
      setInviteChecking(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      if (mode === 'create_org') {
        const data = await apiPost('/api/auth/register-organization', {
          name,
          email,
          password,
          org_name: orgName,
          org_email: orgEmail,
          contact_number: contactNumber,
          org_type: orgType,
        });
        applySessionPayload(data);
        addToast(data.message || 'Organization created! Welcome to your Admin Dashboard.', 'success');
        navigate(data.redirect_to || '/admin/dashboard', { replace: true });
        return;
      }

      if (!inviteToken.trim() && !companyId) {
        setError('Please select an existing organization or enter a valid invitation code.');
        setSubmitting(false);
        return;
      }

      const data = await apiPost('/api/auth/register', {
        name,
        email,
        password,
        company_id: companyId || null,
        invite_token: inviteToken.trim() || null,
        role: 'user',
      });
      navigate('/login', {
        replace: true,
        state: { message: data.message || 'Account created successfully.' },
      });
    } catch (err) {
      setError(err.message || 'Unable to complete registration.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-scope">
      <div className="auth-split">
        <div className="left-panel">
          <Link to="/" className="brand-lockup" style={{ color: '#ffffff', textDecoration: 'none' }}>
            <span className="brand-lockup-icon"><LifeBuoy size={18} /></span>
            <span>SmartDesk AI</span>
          </Link>

          <div className="hero-copy">
            <span className="hero-pill"><Rocket size={14} /> Multi-Tenant IT Service Desk</span>
            <h1>{mode === 'create_org' ? 'Launch Your Organization' : 'Join Your Workspace'}</h1>
            <p>
              {mode === 'create_org'
                ? 'Set up an isolated organization workspace with dedicated users, departments, tickets, SLAs, and analytics.'
                : 'Register with an organization invitation or request access to an existing workspace for admin approval.'}
            </p>
            <ul className="feature-list">
              <li><CheckCircle2 size={16} /> Complete tenant isolation across tickets, users &amp; reports</li>
              <li><CheckCircle2 size={16} /> Instant Organization Admin workspace provisioning</li>
              <li><CheckCircle2 size={16} /> Role-based access, invitations &amp; admin approval workflow</li>
            </ul>
          </div>

          <div className="left-footer">© 2026 SmartDesk AI · Multi-Tenant ITSM Platform</div>
        </div>

        <div className="right-panel">
          <div className="card">
            <div className="card-header">
              <h2>{mode === 'create_org' ? 'Create your organization' : 'Join an organization'}</h2>
              <p>
                {mode === 'create_org'
                  ? 'Register your organization and become its Organization Admin'
                  : 'Use an organization invitation or select an existing organization'}
              </p>
            </div>

            <div className="auth-tabs" role="tablist" aria-label="Registration mode">
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'create_org'}
                className={`auth-tab ${mode === 'create_org' ? 'active' : ''}`}
                onClick={() => { setMode('create_org'); setError(''); }}
              >
                <Building2 size={14} /> Create Organization
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === 'join_org'}
                className={`auth-tab ${mode === 'join_org' ? 'active' : ''}`}
                onClick={() => { setMode('join_org'); setError(''); }}
              >
                <Users size={14} /> Join Organization
              </button>
            </div>

            {error && (
              <div className="flash" role="alert">
                <AlertCircle size={16} />
                <div>{error}</div>
              </div>
            )}

            <form onSubmit={handleSubmit}>
              <div className="field-group">
                <label className="field-label" htmlFor="nameInput">Full Name</label>
                <div className="input-group">
                  <span className="input-icon"><User size={16} /></span>
                  <input
                    type="text"
                    id="nameInput"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Jane Doe"
                    autoComplete="name"
                    required
                  />
                </div>
              </div>

              <div className="auth-grid-2">
                <div className="field-group">
                  <label className="field-label" htmlFor="regEmail">
                    {mode === 'create_org' ? 'Admin Email' : 'Email Address'}
                  </label>
                  <div className="input-group">
                    <span className="input-icon"><Mail size={16} /></span>
                    <input
                      type="email"
                      id="regEmail"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="jane@company.com"
                      autoComplete="email"
                      required
                    />
                  </div>
                </div>

                <div className="field-group">
                  <label className="field-label" htmlFor="regPassword">Password</label>
                  <div className="input-group">
                    <span className="input-icon"><Lock size={16} /></span>
                    <input
                      type={showPw ? 'text' : 'password'}
                      id="regPassword"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Min 6 characters"
                      minLength={6}
                      autoComplete="new-password"
                      required
                    />
                    <button
                      type="button"
                      className="toggle-password"
                      aria-label={showPw ? 'Hide password' : 'Show password'}
                      onClick={() => setShowPw((v) => !v)}
                    >
                      {showPw ? <EyeOff size={16} /> : <Eye size={16} />}
                    </button>
                  </div>
                </div>
              </div>

              {mode === 'create_org' ? (
                <>
                  <div className="auth-section-title">Organization Details</div>

                  <div className="field-group">
                    <label className="field-label" htmlFor="orgName">Organization Name</label>
                    <div className="input-group">
                      <span className="input-icon"><Building2 size={16} /></span>
                      <input
                        type="text"
                        id="orgName"
                        value={orgName}
                        onChange={(e) => setOrgName(e.target.value)}
                        placeholder="Acme IT Services Pvt Ltd"
                        required
                      />
                    </div>
                  </div>

                  <div className="field-group">
                    <label className="field-label" htmlFor="orgEmail">Organization Email</label>
                    <div className="input-group">
                      <span className="input-icon"><Mail size={16} /></span>
                      <input
                        type="email"
                        id="orgEmail"
                        value={orgEmail}
                        onChange={(e) => setOrgEmail(e.target.value)}
                        placeholder="support@acmeit.com"
                        required
                      />
                    </div>
                  </div>

                  <div className="auth-grid-2">
                    <div className="field-group">
                      <label className="field-label" htmlFor="contactNumber">Contact Number</label>
                      <div className="input-group">
                        <span className="input-icon"><Phone size={16} /></span>
                        <input
                          type="tel"
                          id="contactNumber"
                          value={contactNumber}
                          onChange={(e) => setContactNumber(e.target.value)}
                          placeholder="+91 98765 43210"
                          required
                        />
                      </div>
                    </div>

                    <div className="field-group">
                      <label className="field-label" htmlFor="orgType">Organization Type</label>
                      <div className="input-group">
                        <span className="input-icon"><Tag size={16} /></span>
                        <select
                          id="orgType"
                          value={orgType}
                          onChange={(e) => setOrgType(e.target.value)}
                          required
                        >
                          {ORG_TYPES.map((t) => (
                            <option key={t} value={t}>{t}</option>
                          ))}
                        </select>
                      </div>
                    </div>
                  </div>
                </>
              ) : (
                <>
                  <div className="auth-section-title">Organization Access</div>

                  {inviteInfo && (
                    <div className="auth-invite-box">
                      Invited to <strong>{inviteInfo.company_name}</strong> as <strong>{inviteInfo.role}</strong>.
                      Your account will be activated immediately upon registration.
                    </div>
                  )}

                  <div className="field-group">
                    <label className="field-label" htmlFor="inviteToken">Invitation Code (Optional)</label>
                    <div style={{ display: 'flex', gap: 8 }}>
                      <div className="input-group" style={{ flex: 1 }}>
                        <span className="input-icon"><KeyRound size={16} /></span>
                        <input
                          type="text"
                          id="inviteToken"
                          value={inviteToken}
                          onChange={(e) => { setInviteToken(e.target.value); setInviteInfo(null); }}
                          placeholder="Paste invitation token"
                        />
                      </div>
                      <button
                        type="button"
                        onClick={verifyInviteCode}
                        disabled={!inviteToken.trim() || inviteChecking}
                        style={{
                          padding: '0 12px',
                          borderRadius: 8,
                          border: '1px solid #cbd5e1',
                          background: '#f8fafc',
                          fontSize: 12.5,
                          fontWeight: 600,
                          cursor: 'pointer',
                        }}
                      >
                        {inviteChecking ? '...' : 'Verify'}
                      </button>
                    </div>
                  </div>

                  {!inviteInfo && (
                    <div className="field-group">
                      <label className="field-label" htmlFor="companyId">Or Select Existing Organization</label>
                      <div className="input-group">
                        <span className="input-icon"><Building2 size={16} /></span>
                        <select
                          id="companyId"
                          value={companyId}
                          onChange={(e) => setCompanyId(e.target.value)}
                        >
                          <option value="">
                            {companies.length > 0 ? 'Select an organization' : 'No organizations available'}
                          </option>
                          {companies.map((c) => (
                            <option key={c.id} value={c.id}>
                              {c.name}{c.org_type ? ` (${c.org_type})` : ''}{c.domain ? ` · @${c.domain}` : ''}
                            </option>
                          ))}
                        </select>
                      </div>
                      {companiesError && (
                        <small style={{ display: 'block', color: '#dc2626', fontSize: 12, marginTop: 5 }}>
                          {companiesError}
                        </small>
                      )}
                      {selectedCompany?.domain && (
                        <small style={{ display: 'block', color: '#64748b', fontSize: 12, marginTop: 5 }}>
                          Use your @{selectedCompany.domain} email address. Account requires Admin Approval.
                        </small>
                      )}
                      {!selectedCompany?.domain && companyId && (
                        <small style={{ display: 'block', color: '#64748b', fontSize: 12, marginTop: 5 }}>
                          Your request will be reviewed by the Organization Admin before sign-in.
                        </small>
                      )}
                    </div>
                  )}
                </>
              )}

              <button type="submit" className="btn-submit" disabled={submitting}>
                <span>
                  {submitting
                    ? (mode === 'create_org' ? 'Creating Organization...' : 'Submitting...')
                    : (mode === 'create_org' ? 'Create Organization & Go to Dashboard' : 'Register & Request Access')}
                </span>
                <ArrowRight size={16} />
              </button>
            </form>

            <div className="form-footer">
              Already have an account? <Link to="/login">Sign in</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
