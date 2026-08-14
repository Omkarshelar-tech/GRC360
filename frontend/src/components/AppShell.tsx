import { useState, useEffect } from 'react';
import { useAuth } from '../context/auth';

export default function AppShell() {
  const {
    user,
    organizations,
    selectedOrg,
    setSelectedOrg,
    logout,
    fetchOrganizations,
    createOrganization,
    addMember,
    error,
    clearError,
  } = useAuth();

  const [orgName, setOrgName] = useState('');
  const [orgSlug, setOrgSlug] = useState('');
  const [memberUserId, setMemberUserId] = useState('');
  const [memberRole, setMemberRole] = useState('VIEWER');
  
  const [orgFormError, setOrgFormError] = useState<string | null>(null);
  const [memberFormError, setMemberFormError] = useState<string | null>(null);
  const [memberSuccess, setMemberSuccess] = useState(false);

  useEffect(() => {
    fetchOrganizations();
  }, []);

  const handleCreateOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    setOrgFormError(null);
    clearError();
    if (!orgName || !orgSlug) {
      setOrgFormError('Name and Slug are required');
      return;
    }
    
    const slugRegex = /^[a-z0-9-]+$/;
    if (!slugRegex.test(orgSlug)) {
      setOrgFormError('Slug must contain only lowercase letters, numbers, and hyphens');
      return;
    }

    try {
      await createOrganization(orgName, orgSlug);
      setOrgName('');
      setOrgSlug('');
    } catch (err) {
      setOrgFormError((err as Error).message || 'Failed to create organization');
    }
  };

  const handleAddMember = async (e: React.FormEvent) => {
    e.preventDefault();
    setMemberFormError(null);
    setMemberSuccess(false);
    clearError();

    if (!selectedOrg) return;
    if (!memberUserId) {
      setMemberFormError('User ID is required');
      return;
    }

    try {
      await addMember(selectedOrg.id, memberUserId, memberRole);
      setMemberUserId('');
      setMemberSuccess(true);
    } catch (err) {
      setMemberFormError((err as Error).message || 'Failed to add member');
    }
  };

  return (
    <div style={{ fontFamily: 'system-ui, sans-serif', minHeight: '100vh', backgroundColor: '#f5f7fa', display: 'flex', flexDirection: 'column' }}>
      {/* Header */}
      <header
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          backgroundColor: '#1a202c',
          color: '#fff',
          padding: '1rem 2rem',
          boxShadow: '0 2px 4px rgba(0,0,0,0.1)',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '2rem' }}>
          <h1 style={{ margin: 0, fontSize: '1.5rem', fontWeight: 'bold', color: '#63b3ed' }}>GRC360 Portal</h1>
          {organizations.length > 0 && (
            <div>
              <label style={{ marginRight: '0.5rem', fontSize: '0.9rem', color: '#cbd5e0' }}>Active Organization:</label>
              <select
                value={selectedOrg?.id || ''}
                onChange={(e) => {
                  const org = organizations.find((o) => o.id === e.target.value);
                  setSelectedOrg(org || null);
                  setMemberSuccess(false);
                  setMemberFormError(null);
                }}
                style={{
                  padding: '0.4rem 0.8rem',
                  borderRadius: '4px',
                  border: '1px solid #4a5568',
                  backgroundColor: '#2d3748',
                  color: '#fff',
                  cursor: 'pointer',
                }}
              >
                {organizations.map((org) => (
                  <option key={org.id} value={org.id}>
                    {org.name} ({org.slug})
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
        <div style={{ display: 'flex', alignItems: 'center', gap: '1.5rem' }}>
          <div style={{ textAlign: 'right', fontSize: '0.85rem', color: '#e2e8f0' }}>
            <div>Signed in as: <strong>{user?.full_name}</strong></div>
            <div style={{ fontSize: '0.75rem', color: '#a0aec0' }}>User ID: {user?.id}</div>
          </div>
          <button
            onClick={logout}
            style={{
              padding: '0.5rem 1rem',
              backgroundColor: '#e53e3e',
              color: '#fff',
              border: 'none',
              borderRadius: '4px',
              cursor: 'pointer',
              fontWeight: 'bold',
            }}
          >
            Sign Out
          </button>
        </div>
      </header>

      {/* Main Workspace */}
      <main style={{ flex: 1, padding: '2rem', maxWidth: '1200px', margin: '0 auto', width: '100%', boxSizing: 'border-box' }}>
        {error && (
          <div style={{ padding: '1rem', backgroundColor: '#fff5f5', color: '#c53030', border: '1px solid #feb2b2', borderRadius: '6px', marginBottom: '1.5rem' }}>
            <strong>System Error:</strong> {error}
            <button onClick={clearError} style={{ float: 'right', background: 'none', border: 'none', color: '#c53030', cursor: 'pointer', fontWeight: 'bold' }}>✕</button>
          </div>
        )}

        <div style={{ display: 'grid', gridTemplateColumns: organizations.length > 0 ? '2fr 1fr' : '1fr', gap: '2rem' }}>
          {/* Active Tenant View */}
          {selectedOrg ? (
            <div style={{ backgroundColor: '#fff', padding: '2rem', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.05)' }}>
              <h2 style={{ margin: '0 0 1rem 0', color: '#2d3748' }}>{selectedOrg.name} Dashboard</h2>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem', marginBottom: '2rem', backgroundColor: '#edf2f7', padding: '1rem', borderRadius: '6px' }}>
                <div>
                  <span style={{ display: 'block', fontSize: '0.85rem', color: '#718096', fontWeight: 'bold' }}>slug</span>
                  <span style={{ fontSize: '1rem', color: '#2d3748' }}>{selectedOrg.slug}</span>
                </div>
                <div>
                  <span style={{ display: 'block', fontSize: '0.85rem', color: '#718096', fontWeight: 'bold' }}>tenant identifier</span>
                  <span style={{ fontSize: '0.85rem', color: '#2d3748', fontFamily: 'monospace' }}>{selectedOrg.id}</span>
                </div>
              </div>

              {/* Membership management */}
              <div style={{ borderTop: '1px solid #e2e8f0', paddingTop: '1.5rem' }}>
                <h3 style={{ margin: '0 0 1rem 0', color: '#4a5568' }}>Invite Team Members</h3>
                {memberSuccess && (
                  <div style={{ padding: '0.75rem', backgroundColor: '#f0fff4', color: '#38a169', border: '1px solid #c6f6d5', borderRadius: '4px', marginBottom: '1rem', fontSize: '0.9rem' }}>
                    Member added successfully!
                  </div>
                )}
                {memberFormError && (
                  <div style={{ padding: '0.75rem', backgroundColor: '#fff5f5', color: '#e53e3e', border: '1px solid #fed7d7', borderRadius: '4px', marginBottom: '1rem', fontSize: '0.9rem' }}>
                    {memberFormError}
                  </div>
                )}
                <form onSubmit={handleAddMember} style={{ display: 'flex', gap: '1rem', alignItems: 'flex-end', flexWrap: 'wrap' }}>
                  <div style={{ flex: 1, minWidth: '200px' }}>
                    <label style={{ display: 'block', marginBottom: '0.4rem', fontSize: '0.85rem', fontWeight: 'bold', color: '#4a5568' }}>User UUID Identifier</label>
                    <input
                      type="text"
                      placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000"
                      value={memberUserId}
                      onChange={(e) => setMemberUserId(e.target.value)}
                      style={{ width: '100%', padding: '0.5rem', border: '1px solid #cbd5e0', borderRadius: '4px', boxSizing: 'border-box' }}
                    />
                  </div>
                  <div>
                    <label style={{ display: 'block', marginBottom: '0.4rem', fontSize: '0.85rem', fontWeight: 'bold', color: '#4a5568' }}>Assign Role</label>
                    <select
                      value={memberRole}
                      onChange={(e) => setMemberRole(e.target.value)}
                      style={{ padding: '0.5rem', border: '1px solid #cbd5e0', borderRadius: '4px', backgroundColor: '#fff', cursor: 'pointer' }}
                    >
                      <option value="VIEWER">VIEWER</option>
                      <option value="ANALYST">ANALYST</option>
                      <option value="AUDITOR">AUDITOR</option>
                      <option value="ADMIN">ADMIN</option>
                      <option value="OWNER">OWNER</option>
                    </select>
                  </div>
                  <button
                    type="submit"
                    style={{
                      padding: '0.55rem 1.5rem',
                      backgroundColor: '#3182ce',
                      color: '#fff',
                      border: 'none',
                      borderRadius: '4px',
                      fontWeight: 'bold',
                      cursor: 'pointer',
                    }}
                  >
                    Add Member
                  </button>
                </form>
              </div>
            </div>
          ) : (
            <div style={{ backgroundColor: '#fff', padding: '2rem', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.05)', textAlign: 'center' }}>
              <h3 style={{ color: '#4a5568' }}>You do not belong to any organizations yet.</h3>
              <p style={{ color: '#718096', fontSize: '0.9rem' }}>Create one below to get started.</p>
            </div>
          )}

          {/* Create Organization View */}
          <div style={{ backgroundColor: '#fff', padding: '2rem', borderRadius: '8px', boxShadow: '0 2px 4px rgba(0,0,0,0.05)', alignSelf: 'start' }}>
            <h3 style={{ margin: '0 0 1rem 0', color: '#2d3748' }}>Create Organization</h3>
            {orgFormError && (
              <div style={{ padding: '0.75rem', backgroundColor: '#fff5f5', color: '#e53e3e', border: '1px solid #fed7d7', borderRadius: '4px', marginBottom: '1rem', fontSize: '0.9rem' }}>
                {orgFormError}
              </div>
            )}
            <form onSubmit={handleCreateOrg}>
              <div style={{ marginBottom: '1rem' }}>
                <label style={{ display: 'block', marginBottom: '0.4rem', fontSize: '0.85rem', fontWeight: 'bold', color: '#4a5568' }}>Organization Name</label>
                <input
                  type="text"
                  placeholder="Acme Corp"
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  style={{ width: '100%', padding: '0.5rem', border: '1px solid #cbd5e0', borderRadius: '4px', boxSizing: 'border-box' }}
                />
              </div>
              <div style={{ marginBottom: '1.5rem' }}>
                <label style={{ display: 'block', marginBottom: '0.4rem', fontSize: '0.85rem', fontWeight: 'bold', color: '#4a5568' }}>Slug (URL path)</label>
                <input
                  type="text"
                  placeholder="acme-corp"
                  value={orgSlug}
                  onChange={(e) => setOrgSlug(e.target.value)}
                  style={{ width: '100%', padding: '0.5rem', border: '1px solid #cbd5e0', borderRadius: '4px', boxSizing: 'border-box' }}
                />
              </div>
              <button
                type="submit"
                style={{
                  width: '100%',
                  padding: '0.75rem',
                  backgroundColor: '#48bb78',
                  color: '#fff',
                  border: 'none',
                  borderRadius: '4px',
                  fontWeight: 'bold',
                  cursor: 'pointer',
                }}
              >
                Create
              </button>
            </form>
          </div>
        </div>
      </main>
    </div>
  );
}
