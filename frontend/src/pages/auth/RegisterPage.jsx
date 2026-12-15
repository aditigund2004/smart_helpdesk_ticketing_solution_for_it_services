import React, { useEffect, useState } from 'react';
import { Link, Navigate, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  LifeBuoy,
  Lock,
  Mail,
  Rocket,
  User,
} from 'lucide-react';
import { apiGet, apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { homeRouteForRole } from '../../components/ProtectedRoute';

export default function RegisterPage() {
  const { authenticated, user } = useAuth();
  const navigate = useNavigate();

  const [companies, setCompanies] = useState([]);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [companyId, setCompanyId] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    apiGet('/api/auth/companies')
      .then((res) => setCompanies(res.companies || []))
      .catch(() => setCompanies([]));
  }, []);

  if (authenticated && user) {
    return <Navigate to={homeRouteForRole(user.role)} replace />;
  }

  const selectedCompany = companies.find((c) => String(c.id) === String(companyId));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const data = await apiPost('/api/auth/register', {
        name,
        email,
        password,
        company_id: companyId,
        role: 'user',
      });
      navigate('/login', {
        replace: true,
        state: { message: data.message || 'Account created successfully. Please sign in.' },
      });
    } catch (err) {
      setError(err.message || 'Unable to create account.');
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
            <span className="hero-pill"><Rocket size={14} /> Enterprise IT Onboarding</span>
            <h1>Join Smart Helpdesk</h1>
            <p>Create your account to submit support requests, consult the AI IT Assistant, or track live SLAs.</p>
            <ul className="feature-list">
              <li><CheckCircle2 size={16} /> Real-time ticket tracking &amp; SLA status</li>
              <li><CheckCircle2 size={16} /> Specialist routing across Hardware, Software &amp; Network</li>
              <li><CheckCircle2 size={16} /> Self-service Knowledge Base documentation</li>
            </ul>
          </div>

          <div className="left-footer">© 2026 SmartDesk AI · Enterprise ITSM Platform</div>
        </div>

        <div className="right-panel">
          <div className="card">
            <div className="card-header">
              <h2>Create your account</h2>
              <p>Fill in your details to get started</p>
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

              <div className="field-group">
                <label className="field-label" htmlFor="regEmail">Email Address</label>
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
                    placeholder="Minimum 6 characters"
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

              <div className="field-group">
                <label className="field-label" htmlFor="companyId">Organization</label>
                <div className="input-group">
                  <span className="input-icon"><Building2 size={16} /></span>
                  <select
                    id="companyId"
                    value={companyId}
                    onChange={(e) => setCompanyId(e.target.value)}
                    required
                  >
                    <option value="">Select your organization</option>
                    {companies.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}{c.domain ? ` (@${c.domain})` : ''}
                      </option>
                    ))}
                  </select>
                </div>
                {selectedCompany?.domain && (
                  <small style={{ display: 'block', color: '#64748b', fontSize: 12, marginTop: 5 }}>
                    Sign up using your @{selectedCompany.domain} email address.
                  </small>
                )}
              </div>

              <button type="submit" className="btn-submit" disabled={submitting}>
                <span>{submitting ? 'Creating Account...' : 'Create Account'}</span>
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
