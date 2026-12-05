import { zodResolver } from '@hookform/resolvers/zod';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router';
import { z } from 'zod';
import { ApiError } from '../../api/client';
import { useAuth } from '../../auth/auth-context';
import { Button, TextField } from '../../components/ui';

const loginSchema = z.object({
  email: z
    .string()
    .trim()
    .min(1, 'Enter your email address.')
    .pipe(z.email('Enter a valid email address.')),
  password: z.string().min(1, 'Enter your password.'),
});

type LoginValues = z.infer<typeof loginSchema>;

/** Only same-site paths: never redirect to another origin after login. */
export function safeNext(next: string | null): string {
  if (!next || !next.startsWith('/') || next.startsWith('//') || next.startsWith('/\\')) return '/';
  return next;
}

export function LoginPage() {
  const { user, login, sessionExpired } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const next = safeNext(searchParams.get('next'));
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: { email: '', password: '' },
  });

  if (user) return <Navigate to={next} replace />;

  const onSubmit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      await login(values.email, values.password);
      void navigate(next, { replace: true });
    } catch (error) {
      setServerError(
        error instanceof ApiError ? error.message : 'Signing in failed. Please try again.',
      );
    }
  });

  return (
    <main className="mx-auto flex min-h-svh max-w-md flex-col justify-center gap-6 px-4 py-12">
      <header>
        <p className="text-xs font-semibold tracking-[0.2em] text-accent-700">MILAAP</p>
        <h1 className="mt-3 text-3xl font-semibold">Sign in</h1>
        <p className="mt-2 text-ink-muted">Staff sign-in for camp desks and coordinators.</p>
      </header>
      {sessionExpired && !serverError && (
        <p role="status" className="rounded-md border border-warn/30 bg-warn/10 p-3 text-sm">
          Your session has expired. Sign in again to continue.
        </p>
      )}
      <form
        noValidate
        onSubmit={(event) => void onSubmit(event)}
        className="flex flex-col gap-4 rounded-lg border border-line bg-surface p-5 shadow-sm sm:p-6"
      >
        {serverError && (
          <p
            role="alert"
            className="rounded-md border border-danger/30 bg-danger/5 p-3 text-sm text-danger"
          >
            {serverError}
          </p>
        )}
        <TextField
          label="Email"
          type="email"
          autoComplete="username"
          required
          error={errors.email?.message}
          {...register('email')}
        />
        <TextField
          label="Password"
          type="password"
          autoComplete="current-password"
          required
          error={errors.password?.message}
          {...register('password')}
        />
        <Button type="submit" loading={isSubmitting} loadingText="Signing in…">
          Sign in
        </Button>
        <p className="text-center text-sm text-ink-muted">
          <Link to="/about" className="text-accent-700 underline">
            How Milaap works &amp; data privacy
          </Link>
        </p>
      </form>
    </main>
  );
}
