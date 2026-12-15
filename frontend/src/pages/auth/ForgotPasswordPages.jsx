import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, ArrowRight, KeyRound, Lock, Mail } from 'lucide-react';
import { apiPost } from '../../api/client';

export function ForgotPasswordPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [mode, setMode] = useState('user');
  const [secret, setSecret] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      await apiPost('/api/auth/forgot-password', { email, mode, secret });
      navigate('/verify-otp');
    } catch (err) {
      setError(err.message || 'Unable to initiate password reset.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-scope auth-centered-body">
      <div className="card">
        <div className="card-header">
          <h2>Reset Password</h2>
          <p>Enter your account email to receive a 6-digit verification OTP.</p>
        </div>
        {error && <div className="flash"><AlertCircle size={16} /><div>{error}</div></div>}
        <form onSubmit={handleSubmit}>
          <div className="field-group">
            <label className="field-label" htmlFor="fpEmail">Email Address</label>
            <div className="input-group">
              <span className="input-icon"><Mail size={16} /></span>
              <input id="fpEmail" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="name@company.com" />
            </div>
          </div>
          <div className="field-group">
            <label className="field-label" htmlFor="fpMode">Recovery Type</label>
            <select id="fpMode" value={mode} onChange={(e) => setMode(e.target.value)} className="form-control">
              <option value="user">Employee / Technician</option>
              <option value="admin">Company Admin / Super Admin</option>
            </select>
          </div>
          {mode === 'admin' && (
            <div className="field-group">
              <label className="field-label" htmlFor="fpSecret">Admin Secret Key</label>
              <div className="input-group">
                <span className="input-icon"><KeyRound size={16} /></span>
                <input id="fpSecret" type="password" value={secret} onChange={(e) => setSecret(e.target.value)} required placeholder="Enter admin recovery secret" />
              </div>
            </div>
          )}
          <button type="submit" className="btn-submit" disabled={busy}>
            <span>{busy ? 'Sending OTP...' : 'Send OTP'}</span>
            <ArrowRight size={16} />
          </button>
        </form>
        <div className="form-footer"><Link to="/login">Back to Sign In</Link></div>
      </div>
    </div>
  );
}

export function VerifyOtpPage() {
  const navigate = useNavigate();
  const [otp, setOtp] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      await apiPost('/api/auth/verify-otp', { otp });
      navigate('/reset-password');
    } catch (err) {
      setError(err.message || 'Invalid OTP.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-scope auth-centered-body">
      <div className="card">
        <div className="card-header">
          <h2>Verify OTP</h2>
          <p>Enter the 6-digit verification code sent to your email.</p>
        </div>
        {error && <div className="flash"><AlertCircle size={16} /><div>{error}</div></div>}
        <form onSubmit={handleSubmit}>
          <div className="field-group">
            <label className="field-label" htmlFor="otpInput">Verification Code</label>
            <div className="input-group">
              <span className="input-icon"><KeyRound size={16} /></span>
              <input id="otpInput" type="text" value={otp} onChange={(e) => setOtp(e.target.value)} required placeholder="6-digit OTP" />
            </div>
          </div>
          <button type="submit" className="btn-submit" disabled={busy}>
            <span>{busy ? 'Verifying...' : 'Verify OTP'}</span>
            <ArrowRight size={16} />
          </button>
        </form>
        <div className="form-footer"><Link to="/login">Back to Sign In</Link></div>
      </div>
    </div>
  );
}

export function ResetPasswordPage() {
  const navigate = useNavigate();
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      const res = await apiPost('/api/auth/reset-password', { password });
      navigate('/login', { state: { message: res.message || 'Password updated successfully.' } });
    } catch (err) {
      setError(err.message || 'Could not reset password.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-scope auth-centered-body">
      <div className="card">
        <div className="card-header">
          <h2>Set New Password</h2>
          <p>Choose a strong password for your SmartDesk AI account.</p>
        </div>
        {error && <div className="flash"><AlertCircle size={16} /><div>{error}</div></div>}
        <form onSubmit={handleSubmit}>
          <div className="field-group">
            <label className="field-label" htmlFor="newPw">New Password</label>
            <div className="input-group">
              <span className="input-icon"><Lock size={16} /></span>
              <input id="newPw" type="password" minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} required placeholder="Minimum 6 characters" />
            </div>
          </div>
          <button type="submit" className="btn-submit" disabled={busy}>
            <span>{busy ? 'Updating...' : 'Update Password'}</span>
            <ArrowRight size={16} />
          </button>
        </form>
      </div>
    </div>
  );
}
