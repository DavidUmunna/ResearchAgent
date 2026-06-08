import React, {
  createContext,
  useCallback,
  useContext,
  useState,
} from 'react';
import { api, API_BASE_URL } from '../apiServices/api';
import type { User, SignUpData } from '../types/index';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<boolean>;
  loginWithGoogle: (credential: string) => Promise<boolean>;
  signUp: (data: SignUpData) => Promise<{ success: boolean; error?: string }>;
  logout: () => Promise<void>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<{
    success: boolean;
    error?: string;
    user?: User;
  }>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

const coerceBoolean = (value: unknown): boolean | undefined => {
  if (value === true || value === false) return value;
  if (value === 'true') return true;
  if (value === 'false') return false;
  return undefined;
};

const normalizeUser = (userData: unknown): User | null => {
  if (!userData || typeof userData !== 'object') return null;
  const d = userData as Record<string, unknown>;
  const isonboarded =
    coerceBoolean(d.isonboarded) ??
    coerceBoolean(d.isOnboarded) ??
    coerceBoolean(d.is_onboarded);
  const avatarUrl =
    (d.avatarUrl ?? d.photoUrl ?? d.profileImageUrl ?? d.imageUrl) as string | undefined;
  return {
    ...(d as unknown as User),
    ...(isonboarded !== undefined ? { isonboarded } : {}),
    ...(avatarUrl ? { avatarUrl } : {}),};
  
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading] = useState(false);

  const updateUser = (nextUser: unknown) => setUser(normalizeUser(nextUser));

  const login = useCallback(async (email: string, password: string): Promise<boolean> => {
    if (!API_BASE_URL) return false;
    try {
      const data = await api.post<{ success?: boolean; token?: string }>('/auth/login', {
        email,
        password,
      });
      if (data?.token) {
        setToken(data.token);
        updateUser({ email });
        return true;
      }
      return false;
    } catch (err) {
      console.error('Login error:', err);
      return false;
    }
  }, []);

  const loginWithGoogle = useCallback(async (credential: string): Promise<boolean> => {
    if (!API_BASE_URL) return false;
    try {
      const data = await api.post<{ success?: boolean; token?: string }>('/auth/google-oauth', {
        id_token: credential,
      });
      if (data?.token) {
        setToken(data.token);
        // Decode email from JWT payload (base64 middle segment)
        try {
          const payload = JSON.parse(atob(data.token.split('.')[1]));
          updateUser({ email: payload.email });
        } catch {
          updateUser({});
        }
        return true;
      }
      return false;
    } catch (err) {
      console.error('Google login error:', err);
      return false;
    }
  }, []);

  const signUp = useCallback(
    async (payload: SignUpData): Promise<{ success: boolean; error?: string }> => {
      if (!API_BASE_URL) return { success: false, error: 'Missing API base URL.' };
      try {
        const data = await api.post<{ success?: boolean; message?: string; user_id?: number; token?: string }>('/auth/signup', payload);
        if (data?.success) {
          if (data.token) {
            setToken(data.token);
            updateUser({ email: payload.email });
          }
          return { success: true };
        }
        return { success: false, error: data?.message ?? 'Sign up failed. Invalid response.' };
      } catch (err) {
        console.error('Sign up error:', err);
        return { success: false, error: 'Sign up failed. Please try again.' };
      }
    },
    []
  );

  const logout = useCallback(async () => {
    try {
      if (API_BASE_URL) await api.post('/auth/logout', {}, token);
    } catch (err) {
      console.error('Logout error:', err);
    } finally {
      setToken(null);
      setUser(null);
    }
  }, [token]);

  const changePassword = useCallback(
    async (
      currentPassword: string,
      newPassword: string
    ): Promise<{ success: boolean; error?: string; user?: User }> => {
      if (!API_BASE_URL) {
        const fallbackUser = user ? { ...user, mustChangePassword: false } : undefined;
        if (fallbackUser) setUser(fallbackUser);
        return { success: true, user: fallbackUser };
      }

      try {
        const res = await api.post<{ user?: User }>(
          '/auth/change-password',
          { currentPassword, newPassword },
          token
        );
        const updated = normalizeUser(res?.user ?? (res as unknown as User));
        if (updated) {
          setUser(updated);
          return { success: true, user: updated };
        }

        return { success: false, error: 'Password updated but user session could not be refreshed.' };
      } catch (err) {
        return {
          success: false,
          error: err instanceof Error ? err.message : 'Unable to update password.',
        };
      }
    },
    [token, user]
  );

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        login,
        loginWithGoogle,
        signUp,
        logout,
        changePassword,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
