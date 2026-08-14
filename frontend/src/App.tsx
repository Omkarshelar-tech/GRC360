import { useState } from 'react';
import { AuthProvider, useAuth } from './context/auth';
import Login from './components/Login';
import Register from './components/Register';
import AppShell from './components/AppShell';

function MainApp() {
  const { accessToken, isLoading } = useAuth();
  const [currentScreen, setCurrentScreen] = useState<'login' | 'register'>('login');

  if (isLoading) {
    return (
      <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', minHeight: '100vh', fontFamily: 'system-ui, sans-serif' }}>
        <h3>Loading GRC360 environment...</h3>
      </div>
    );
  }

  if (accessToken) {
    return <AppShell />;
  }

  if (currentScreen === 'register') {
    return <Register onSwitchToLogin={() => setCurrentScreen('login')} />;
  }

  return <Login onSwitchToRegister={() => setCurrentScreen('register')} />;
}

export default function App() {
  return (
    <AuthProvider>
      <MainApp />
    </AuthProvider>
  );
}
