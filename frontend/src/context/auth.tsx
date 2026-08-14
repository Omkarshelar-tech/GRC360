import { createContext, useContext, useState, useEffect, ReactNode } from 'react';
import { User, Organization } from '../types';

export const API_BASE_URL = 'http://localhost:8000';

interface AuthContextType {
  accessToken: string | null;
  user: User | null;
  organizations: Organization[];
  selectedOrg: Organization | null;
  setSelectedOrg: (org: Organization | null) => void;
  isLoading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
  fetchOrganizations: () => Promise<void>;
  createOrganization: (name: string, slug: string) => Promise<Organization>;
  addMember: (orgId: string, userId: string, role: string) => Promise<void>;
  clearError: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [user, setUser] = useState<User | null>(null);
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [selectedOrg, setSelectedOrg] = useState<Organization | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const clearError = () => setError(null);

  // Helper to fetch user profile
  const fetchUserProfile = async (token: string) => {
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/auth/me`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const profile = await res.json();
        setUser(profile);
      } else {
        throw new Error('Failed to retrieve user profile');
      }
    } catch {
      logoutState();
    }
  };

  // Helper to clear frontend auth state
  const logoutState = () => {
    setAccessToken(null);
    setUser(null);
    setOrganizations([]);
    setSelectedOrg(null);
  };

  // Run silent refresh on mount
  useEffect(() => {
    const silentRefresh = async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
          method: 'POST',
          credentials: 'include', // essential to send/receive HttpOnly cookies
        });
        if (res.ok) {
          const data = await res.json();
          setAccessToken(data.access_token);
          await fetchUserProfile(data.access_token);
        }
      } catch {
        // silent refresh failed, user is not logged in
      } finally {
        setIsLoading(false);
      }
    };
    silentRefresh();
  }, []);

  const login = async (email: string, password: string) => {
    setError(null);
    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Authentication failed');
      }
      const data = await res.json();
      setAccessToken(data.access_token);
      await fetchUserProfile(data.access_token);
    } catch (err) {
      setError((err as Error).message || 'Login failed');
      throw err;
    } finally {
      setIsLoading(false);
    }
  };

  const register = async (email: string, password: string, fullName: string) => {
    setError(null);
    setIsLoading(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password, full_name: fullName }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Registration failed');
      }
    } catch (err) {
      setError((err as Error).message || 'Registration failed');
      throw err;
    } finally {
      setIsLoading(false);
    }
  };

  const logout = async () => {
    setIsLoading(true);
    try {
      await fetch(`${API_BASE_URL}/api/v1/auth/logout`, {
        method: 'POST',
        credentials: 'include',
      });
    } catch {
      // ignore network errors on logout
    } finally {
      logoutState();
      setIsLoading(false);
    }
  };

  const fetchOrganizations = async () => {
    if (!accessToken) return;
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/organizations/`, {
        headers: { Authorization: `Bearer ${accessToken}` },
      });
      if (res.ok) {
        const data = await res.json();
        setOrganizations(data);
        if (data.length > 0 && !selectedOrg) {
          setSelectedOrg(data[0]);
        }
      }
    } catch {
      // ignore listing errors
    }
  };

  const createOrganization = async (name: string, slug: string): Promise<Organization> => {
    if (!accessToken) throw new Error('Not authenticated');
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/organizations/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${accessToken}`,
        },
        body: JSON.stringify({ name, slug }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Failed to create organization');
      }
      const newOrg = await res.json();
      setOrganizations((prev) => [...prev, newOrg]);
      setSelectedOrg(newOrg);
      return newOrg;
    } catch (err) {
      setError((err as Error).message || 'Failed to create organization');
      throw err;
    }
  };

  const addMember = async (orgId: string, userId: string, role: string) => {
    if (!accessToken) throw new Error('Not authenticated');
    setError(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/organizations/${orgId}/memberships`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${accessToken}`,
        },
        body: JSON.stringify({ user_id: userId, role }),
      });
      if (!res.ok) {
        const errData = await res.json();
        throw new Error(errData.detail || 'Failed to add member');
      }
    } catch (err) {
      setError((err as Error).message || 'Failed to add member');
      throw err;
    }
  };

  return (
    <AuthContext.Provider
      value={{
        accessToken,
        user,
        organizations,
        selectedOrg,
        setSelectedOrg,
        isLoading,
        error,
        login,
        register,
        logout,
        fetchOrganizations,
        createOrganization,
        addMember,
        clearError,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used inside an AuthProvider');
  }
  return context;
}
