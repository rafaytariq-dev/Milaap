import { Activity, Building2, Plus, Users } from 'lucide-react';
import { useState } from 'react';
import { ApiError } from '../../api/client';
import {
  Avatar,
  Badge,
  Button,
  Card,
  Dialog,
  EmptyState,
  ErrorState,
  PageHeader,
  Pagination,
  SelectField,
  Skeleton,
  StatusChip,
  Tabs,
  TextArea,
  TextField,
} from '../../components/ui';
import {
  useCamps,
  useCreateCamp,
  useCreateUser,
  useResetPassword,
  useUpdateCamp,
  useUpdateUser,
  useUsers,
} from './api';
import { SystemPanel } from './SystemPanel';
import type { Camp, StaffUser } from './types';

type Tab = 'camps' | 'users' | 'system';

export function AdminPage() {
  const [tab, setTab] = useState<Tab>('camps');
  return (
    <div className="space-y-5">
      <PageHeader
        eyebrow="Operations Console"
        title="Admin"
        description="Manage relief camps, staff access, and operations."
      />
      <Tabs
        label="Admin sections"
        value={tab}
        onChange={setTab}
        options={[
          { value: 'camps', label: 'Camps', icon: <Building2 className="size-4" /> },
          { value: 'users', label: 'Users', icon: <Users className="size-4" /> },
          { value: 'system', label: 'System', icon: <Activity className="size-4" /> },
        ]}
      />
      {tab === 'camps' ? <CampsPanel /> : tab === 'users' ? <UsersPanel /> : <SystemPanel />}
    </div>
  );
}

function CampsPanel() {
  const camps = useCamps();
  const create = useCreateCamp();
  const update = useUpdateCamp();
  const [editing, setEditing] = useState<Camp | null | undefined>();
  const [name, setName] = useState('');
  const [district, setDistrict] = useState('');
  const [address, setAddress] = useState('');
  const [error, setError] = useState<string | null>(null);
  function open(camp: Camp | null) {
    setEditing(camp);
    setName(camp?.name ?? '');
    setDistrict(camp?.district ?? '');
    setAddress(camp?.address_text ?? '');
    setError(null);
  }
  async function save() {
    if (!name.trim() || !district.trim()) {
      setError('Name and district are required.');
      return;
    }
    try {
      if (editing)
        await update.mutateAsync({
          id: editing.id,
          body: { name, district, address_text: address || null },
        });
      else await create.mutateAsync({ name, district, address_text: address || null });
      setEditing(undefined);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not save camp.');
    }
  }
  if (camps.isLoading) return <Skeleton label="Loading camps" lines={4} />;
  if (camps.isError)
    return <ErrorState message="Could not load camps." onRetry={() => void camps.refetch()} />;
  return (
    <Card
      title="Camps"
      subtitle={`${camps.data?.length ?? 0} relief camps configured`}
      actions={
        <Button
          icon={<Plus className="size-4" />}
          onClick={() => {
            open(null);
          }}
        >
          Create camp
        </Button>
      }
    >
      {camps.data?.length ? (
        <ul className="divide-y divide-line">
          {camps.data.map((camp) => (
            <li className="flex flex-wrap items-center justify-between gap-3 py-3.5" key={camp.id}>
              <div>
                <p className="font-semibold text-ink">{camp.name}</p>
                <p className="text-sm text-ink-muted">
                  <Badge tone="neutral" className="mr-2">
                    {camp.district}
                  </Badge>
                  {camp.address_text || 'No address'}
                </p>
              </div>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => {
                  open(camp);
                }}
              >
                Edit
              </Button>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState title="No camps" description="Create the first relief camp." />
      )}
      <Dialog
        open={editing !== undefined}
        title={editing ? 'Edit camp' : 'Create camp'}
        onClose={() => {
          setEditing(undefined);
        }}
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => {
                setEditing(undefined);
              }}
            >
              Cancel
            </Button>
            <Button loading={create.isPending || update.isPending} onClick={() => void save()}>
              Save camp
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <TextField
            label="Camp name"
            value={name}
            onChange={(event) => {
              setName(event.target.value);
            }}
          />
          <TextField
            label="District"
            value={district}
            onChange={(event) => {
              setDistrict(event.target.value);
            }}
          />
          <TextArea
            label="Address"
            value={address}
            onChange={(event) => {
              setAddress(event.target.value);
            }}
          />
          {error && (
            <p role="alert" className="text-danger">
              {error}
            </p>
          )}
        </div>
      </Dialog>
    </Card>
  );
}

function UsersPanel() {
  const camps = useCamps();
  const [page, setPage] = useState(1);
  const [role, setRole] = useState('');
  const [filterCampId, setFilterCampId] = useState('');
  const users = useUsers({
    page,
    page_size: 20,
    role: role ? (role as 'admin' | 'coordinator' | 'volunteer') : undefined,
    camp_id: filterCampId || undefined,
  });
  const create = useCreateUser();
  const update = useUpdateUser();
  const reset = useResetPassword();
  const [creating, setCreating] = useState(false);
  const [resetUser, setResetUser] = useState<StaffUser | null>(null);
  const [email, setEmail] = useState('');
  const [name, setName] = useState('');
  const [newRole, setNewRole] = useState<'admin' | 'coordinator' | 'volunteer'>('volunteer');
  const [campId, setCampId] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [emailError, setEmailError] = useState<string | null>(null);
  function openCreate() {
    setEmail('');
    setName('');
    setNewRole('volunteer');
    setCampId('');
    setPassword('');
    setError(null);
    setEmailError(null);
    setCreating(true);
  }
  async function saveUser() {
    if (!email || !name || password.length < 12) {
      setError('Email, name and a password of at least 12 characters are required.');
      return;
    }
    if (newRole === 'volunteer' && !campId) {
      setError('Choose a camp for a volunteer.');
      return;
    }
    try {
      setEmailError(null);
      await create.mutateAsync({
        email,
        full_name: name,
        role: newRole,
        camp_id: campId || null,
        password,
      });
      setCreating(false);
    } catch (caught) {
      if (caught instanceof ApiError && caught.code === 'email_taken') {
        setEmailError('This email is already in use.');
        setError(null);
      } else {
        setError(caught instanceof Error ? caught.message : 'Could not create user.');
      }
    }
  }
  if (users.isLoading) return <Skeleton label="Loading users" lines={6} />;
  if (users.isError)
    return <ErrorState message="Could not load users." onRetry={() => void users.refetch()} />;
  return (
    <Card
      title="Users"
      subtitle={`${users.data?.meta.total ?? 0} staff accounts`}
      actions={
        <Button icon={<Plus className="size-4" />} onClick={openCreate}>
          Create user
        </Button>
      }
    >
      <div className="mb-4 grid gap-3 sm:grid-cols-2">
        <SelectField
          label="Role filter"
          value={role}
          onChange={(event) => {
            setRole(event.target.value);
            setPage(1);
          }}
          options={[
            { value: 'admin', label: 'Admin' },
            { value: 'coordinator', label: 'Coordinator' },
            { value: 'volunteer', label: 'Volunteer' },
          ]}
          placeholder="All roles"
        />
        <SelectField
          label="Camp filter"
          value={filterCampId}
          onChange={(event) => {
            setFilterCampId(event.target.value);
            setPage(1);
          }}
          options={(camps.data ?? []).map((camp) => ({ value: camp.id, label: camp.name }))}
          placeholder="All camps"
        />
      </div>
      <div className="overflow-x-auto rounded-xl border border-line">
        <table className="w-full text-left text-sm">
          <caption className="sr-only">Staff users</caption>
          <thead className="border-b border-line bg-stone/60 text-xs font-semibold tracking-wide text-ink-muted uppercase">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Role</th>
              <th className="px-4 py-3">Camp</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {users.data?.data.map((person) => (
              <tr className="transition-colors hover:bg-paper/60" key={person.id}>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-2.5">
                    <Avatar name={person.full_name} size="sm" />
                    <div>
                      <span className="font-medium text-ink">{person.full_name}</span>
                      <small className="block text-xs text-ink-muted">{person.email}</small>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 capitalize">
                  <Badge tone={person.role === 'admin' ? 'accent' : 'neutral'}>{person.role}</Badge>
                </td>
                <td className="px-4 py-3 text-ink-muted">{person.camp_name || 'All camps'}</td>
                <td className="px-4 py-3">
                  <StatusChip tone={person.is_active ? 'ok' : 'neutral'}>
                    {person.is_active ? 'Active' : 'Inactive'}
                  </StatusChip>
                </td>
                <td className="space-x-2 px-4 py-3 whitespace-nowrap">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() =>
                      void update.mutateAsync({
                        id: person.id,
                        body: { is_active: !person.is_active },
                      })
                    }
                  >
                    {person.is_active ? 'Deactivate' : 'Activate'}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setPassword('');
                      setError(null);
                      setResetUser(person);
                    }}
                  >
                    Reset password
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {users.data && (
        <div className="mt-4">
          <Pagination
            page={users.data.meta.page}
            pageSize={users.data.meta.page_size}
            total={users.data.meta.total}
            onPageChange={setPage}
          />
        </div>
      )}
      <Dialog
        open={creating}
        title="Create user"
        onClose={() => {
          setCreating(false);
        }}
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => {
                setCreating(false);
              }}
            >
              Cancel
            </Button>
            <Button loading={create.isPending} onClick={() => void saveUser()}>
              Create user
            </Button>
          </>
        }
      >
        <div className="space-y-3">
          <TextField
            label="Email"
            error={emailError ?? undefined}
            value={email}
            onChange={(event) => {
              setEmail(event.target.value);
              setEmailError(null);
            }}
          />
          <TextField
            label="Full name"
            value={name}
            onChange={(event) => {
              setName(event.target.value);
            }}
          />
          <SelectField
            label="Role"
            value={newRole}
            onChange={(event) => {
              setNewRole(event.target.value as typeof newRole);
            }}
            options={[
              { value: 'admin', label: 'Admin' },
              { value: 'coordinator', label: 'Coordinator' },
              { value: 'volunteer', label: 'Volunteer' },
            ]}
          />
          {newRole === 'volunteer' && (
            <SelectField
              label="Camp"
              value={campId}
              onChange={(event) => {
                setCampId(event.target.value);
              }}
              options={(camps.data ?? []).map((camp) => ({ value: camp.id, label: camp.name }))}
              placeholder="Choose camp"
            />
          )}
          <TextField
            label="Temporary password"
            type="password"
            value={password}
            onChange={(event) => {
              setPassword(event.target.value);
            }}
          />
          {error && (
            <p role="alert" className="text-danger">
              {error}
            </p>
          )}
        </div>
      </Dialog>
      <Dialog
        open={Boolean(resetUser)}
        title={`Reset password for ${resetUser?.full_name ?? ''}`}
        onClose={() => {
          setResetUser(null);
        }}
        footer={
          <>
            <Button
              variant="secondary"
              onClick={() => {
                setResetUser(null);
              }}
            >
              Cancel
            </Button>
            <Button
              loading={reset.isPending}
              onClick={() => {
                if (resetUser && password.length >= 12)
                  void reset.mutateAsync({ id: resetUser.id, password }).then(() => {
                    setResetUser(null);
                  });
                else setError('Use at least 12 characters.');
              }}
            >
              Reset password
            </Button>
          </>
        }
      >
        <TextField
          label="New password"
          type="password"
          value={password}
          onChange={(event) => {
            setPassword(event.target.value);
          }}
        />
        {error && (
          <p role="alert" className="text-danger">
            {error}
          </p>
        )}
      </Dialog>
    </Card>
  );
}
