import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { Loader2 } from 'lucide-react';
import { useAuth } from '../context/AuthContext';

export function homeRouteForRole(role) {
  const r = (role || '').toLowerCase();
  if (r === 'super_admin') return '/saas/dashboard';
  if (r === 'company_admin' || r === 'admin') return '/admin/dashboard';
  if (r === 'technician') return '/technician/dashboard';
  if (r === 'user') return '/user/dashboard';
  return '/login';
}

export default function ProtectedRoute({
  children,
  roles,
  requiredPerm,
  requiredFeature,
  featureLabel,
}) {
  const { authenticated, user, loading, hasPerm, hasFeature } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="loading-state-box">
        <Loader2 size={20} className="spin-icon" />
        <span>Loading workspace...</span>
      </div>
    );
  }

  if (!authenticated || !user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  const userRole = (user.role || '').toLowerCase();
  if (roles && roles.length > 0) {
    const allowed = roles.map((r) => r.toLowerCase());
    if (!allowed.includes(userRole)) {
      return <Navigate to={homeRouteForRole(userRole)} replace />;
    }
  }

  if (requiredFeature && !hasFeature(requiredFeature)) {
    return (
      <Navigate
        to="/feature-blocked"
        state={{
          featureName: featureLabel || requiredFeature,
          reason: 'This feature is disabled for your organization or outside your current subscription plan.',
        }}
        replace
      />
    );
  }

  if (requiredPerm) {
    const [mod, act = 'view'] = Array.isArray(requiredPerm) ? requiredPerm : [requiredPerm, 'view'];
    if (!hasPerm(mod, act)) {
      return (
        <Navigate
          to="/feature-blocked"
          state={{
            featureName: 'Access Restricted',
            reason: `Your current role does not have permission (${mod}:${act}).`,
          }}
          replace
        />
      );
    }
  }

  return children;
}
