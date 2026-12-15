import React, { useState } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  LifeBuoy,
  Lock,
  Mail,
  Sparkles,
} from 'lucide-react';
import { apiPost } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { homeRouteForRole } from '../../components/ProtectedRoute';

export default function LoginPage() {
  const { authenticated, user, applySessionPayload, addToast } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState(location.state?.error || '');
  const [successMsg] = useState(location.state?.message || '');
  const [submitting, setSubmitting] = useState(false);

  if (authenticated && user) {
    return <Navigate to={homeRouteForRole(user.role)} replace />;
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      const data = await apiPost('/api/auth/login', { email, password });
      applySessionPayload(data);
      addToast(`Welcome back, ${data.user?.name || 'User'}!`, 'success');
      navigate(data.redirect_to || homeRouteForRole(data.user?.role), { replace: true });
    } catch (err) {
      setError(err.message || 'Invalid credentials.');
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
            <span className="hero-pill"><Sparkles size={14} /> Enterprise AI Service Desk</span>
            <h1>Resolve IT incidents faster with intelligent triage.</h1>
            <p>Streamline ticket routing, SLA governance, and self-service knowledge in a unified ITSM platform.</p>
            <ul className="feature-list">
              <li><CheckCircle2 size={16} /> ML-powered category &amp; priority classification</li>
              <li><CheckCircle2 size={16} /> Real-time SLA countdowns &amp; breach detection</li>
              <li><CheckCircle2 size={16} /> Workload-balanced agent assignment &amp; AI assistant</li>
            </ul>
          </div>

          <div className="left-footer">© 2026 SmartDesk AI · Enterprise ITSM Platform</div>
        </div>

        <div className="right-panel">
          <div className="card">
            <div className="card-header">
              <h2>Welcome back</h2>
              <p>Sign in to access your IT service desk workspace</p>
            </div>

            {successMsg && (
              <div className="flash flash-success" role="alert">
                <CheckCircle2 size={16} />
                <div>{successMsg}</div>
              </div>
            )}

            {error && (
              <div className="flash" role="alert">
                <AlertCircle size={16} />
                <div>{error}</div>
              </div>
            )}

            <form onSubmit={handleSubmit}>
              <div className="field-group">
                <label className="field-label" htmlFor="emailInput">Email Address</label>
                <div className="input-group">
                  <span className="input-icon"><Mail size={16} /></span>
                  <input
                    type="email"
                    id="emailInput"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="name@company.com"
                    autoComplete="email"
                    required
                  />
                </div>
              </div>

              <div className="field-group">
                <label className="field-label" htmlFor="passwordInput">Password</label>
                <div className="input-group">
                  <span className="input-icon"><Lock size={16} /></span>
                  <input
                    type={showPw ? 'text' : 'password'}
                    id="passwordInput"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                    autoComplete="current-password"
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

              <div className="form-row-link">
                <Link to="/forgot-password">Forgot password?</Link>
              </div>

              <button type="submit" className="btn-submit" disabled={submitting}>
                <span>{submitting ? 'Signing in...' : 'Sign In'}</span>
                <ArrowRight size={16} />
              </button>
            </form>

            <div className="form-footer">
              Don&apos;t have an account? <Link to="/register">Create account</Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
