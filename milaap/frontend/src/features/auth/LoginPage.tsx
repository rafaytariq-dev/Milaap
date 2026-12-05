import { zodResolver } from '@hookform/resolvers/zod';
import {
  AlertCircle,
  ArrowUpRight,
  Clock,
  Eye,
  EyeOff,
  Info,
  Lock,
  LogIn,
  Mail,
  MessageSquare,
  ShieldCheck,
} from 'lucide-react';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router';
import { z } from 'zod';
import { ApiError } from '../../api/client';
import { useAuth } from '../../auth/auth-context';
import { Button, TextField, UrduText } from '../../components/ui';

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

function MilaapMark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 36 36" fill="none" className="size-9 shrink-0">
      <rect width="36" height="36" rx="10" fill="rgba(238, 247, 245, 0.14)" />
      <rect
        x="0.75"
        y="0.75"
        width="34.5"
        height="34.5"
        rx="9.25"
        stroke="rgba(213, 236, 231, 0.28)"
        strokeWidth="1.5"
      />
      <path
        d="M9.5 22.5C9.5 16.5 13.5 12 18 12C22.5 12 26.5 16.5 26.5 22.5"
        stroke="#D5ECE7"
        strokeWidth="2"
        strokeLinecap="round"
      />
      <circle cx="14.5" cy="18.5" r="2.2" fill="#F7F4ED" />
      <circle cx="21.5" cy="18.5" r="2.2" fill="#99F6E4" />
      <path
        d="M12 24.5C13.8 22.7 15.8 22 18 22C20.2 22 22.2 22.7 24 24.5"
        stroke="#99F6E4"
        strokeWidth="1.8"
        strokeLinecap="round"
      />
    </svg>
  );
}

const TRUST_PILLARS = [
  {
    icon: MessageSquare,
    title: 'Plain SMS intake',
    detail:
      'Families report missing loved ones in Roman Urdu, Urdu, or English from any basic phone.',
  },
  {
    icon: Lock,
    title: 'Encrypted private facts',
    detail: 'Verification answers stay encrypted at rest and are never exposed to language models.',
  },
  {
    icon: ShieldCheck,
    title: 'Human-approved reunions',
    detail: 'Camp coordinators review every verified match before a pickup code is sent.',
  },
] as const;

export function LoginPage() {
  const { user, login, sessionExpired } = useAuth();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const next = safeNext(searchParams.get('next'));
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  useEffect(() => {
    document.title = 'Sign in · Milaap';
  }, []);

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
    <div className="grid min-h-svh bg-paper lg:grid-cols-12">
      {/* Desktop mission & trust panel */}
      <aside className="relative hidden flex-col justify-between overflow-hidden bg-teal-950 p-10 text-paper lg:col-span-5 lg:flex xl:p-12">
        <svg
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 size-full opacity-[0.06]"
          preserveAspectRatio="none"
        >
          <defs>
            <pattern id="relief-grid" width="48" height="48" patternUnits="userSpaceOnUse">
              <path d="M 48 0 L 0 0 0 48" fill="none" stroke="currentColor" strokeWidth="1" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#relief-grid)" />
        </svg>

        <div className="relative z-10 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <MilaapMark />
            <div>
              <span className="block text-sm font-semibold tracking-[0.22em] text-accent-100">
                MILAAP
              </span>
              <span className="block text-xs text-accent-100/75">
                Flood Response &amp; Reunification
              </span>
            </div>
          </div>
          <UrduText className="text-xl text-accent-100/90">ملاپ</UrduText>
        </div>

        <div className="relative z-10 my-10 space-y-8">
          <div className="space-y-3">
            <p className="inline-flex items-center gap-2 rounded-full border border-accent-100/20 bg-teal-900/70 px-3 py-1 text-xs font-medium text-accent-100">
              <span aria-hidden="true" className="size-1.5 rounded-full bg-teal-300" />
              Provincial Camp Desk Operations
            </p>
            <h2 className="text-3xl leading-tight font-semibold tracking-tight text-white xl:text-[34px]">
              Reuniting families separated by floods, with human care at every step.
            </h2>
            <p className="max-w-md text-sm leading-relaxed text-accent-100/80">
              Built for relief camp volunteers and district coordinators working in high-pressure
              displacement shelters.
            </p>
          </div>

          <ul className="space-y-4">
            {TRUST_PILLARS.map((pillar) => {
              const Icon = pillar.icon;
              return (
                <li
                  key={pillar.title}
                  className="flex items-start gap-3.5 rounded-xl border border-accent-100/12 bg-teal-900/45 p-3.5"
                >
                  <span
                    aria-hidden="true"
                    className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-lg bg-accent-600/35 text-accent-100"
                  >
                    <Icon className="size-4" />
                  </span>
                  <div className="space-y-0.5">
                    <p className="text-sm font-semibold text-white">{pillar.title}</p>
                    <p className="text-xs leading-relaxed text-accent-100/80">{pillar.detail}</p>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>

        <div className="relative z-10 flex items-center justify-between border-t border-accent-100/15 pt-5 text-xs text-accent-100/75">
          <span>Verified before anyone is told.</span>
          <Link
            to="/about"
            className="inline-flex items-center gap-1 font-medium text-accent-100 underline underline-offset-4 hover:text-white"
          >
            System overview
            <ArrowUpRight aria-hidden="true" className="size-3.5" />
          </Link>
        </div>
      </aside>

      {/* Sign-in workspace */}
      <main className="flex flex-col items-center justify-center px-4 py-8 sm:px-6 lg:col-span-7 lg:px-12 lg:py-12">
        <div className="w-full max-w-[440px] space-y-5">
          {/* Compact mobile brand banner */}
          <div className="flex items-center justify-between rounded-2xl bg-teal-950 px-4 py-3.5 text-paper shadow-xs lg:hidden">
            <div className="flex items-center gap-3">
              <MilaapMark />
              <div>
                <p className="text-xs font-semibold tracking-[0.2em] text-accent-100">MILAAP</p>
                <p className="text-xs text-accent-100/80">Flood Family Reunification</p>
              </div>
            </div>
            <UrduText className="text-lg text-accent-100">ملاپ</UrduText>
          </div>

          <section
            aria-labelledby="login-heading"
            className="rounded-2xl border border-line bg-surface p-6 shadow-sm sm:p-8"
          >
            <header className="mb-6 space-y-2">
              <p className="inline-flex items-center gap-1.5 rounded-full border border-accent-100 bg-accent-50 px-2.5 py-1 text-xs font-semibold text-accent-700">
                <ShieldCheck aria-hidden="true" className="size-3.5" />
                Authorized Camp Staff
              </p>
              <h1
                id="login-heading"
                className="text-2xl font-semibold tracking-tight text-ink sm:text-[28px]"
              >
                Sign in
              </h1>
              <p className="text-sm text-ink-muted">
                Staff sign-in for camp desks and coordinators.
              </p>
            </header>

            {sessionExpired && !serverError && (
              <div
                role="status"
                className="mb-5 flex items-start gap-2.5 rounded-[10px] border border-warn/30 bg-warn-soft p-3.5 text-sm text-warn"
              >
                <Clock aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
                <span>Your session has expired. Sign in again to continue.</span>
              </div>
            )}

            <form
              noValidate
              onSubmit={(event) => void onSubmit(event)}
              className="flex flex-col gap-4"
            >
              {serverError && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-[10px] border border-danger/30 bg-danger-soft p-3.5 text-sm text-danger"
                >
                  <AlertCircle aria-hidden="true" className="mt-0.5 size-4 shrink-0" />
                  <span>{serverError}</span>
                </div>
              )}

              <TextField
                label="Email"
                type="email"
                autoComplete="username"
                placeholder="coordinator@milaap.pk"
                leading={<Mail className="size-4" />}
                required
                error={errors.email?.message}
                {...register('email')}
              />

              <TextField
                label="Password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                placeholder="Enter your password"
                leading={<Lock className="size-4" />}
                trailing={
                  <button
                    type="button"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    aria-pressed={showPassword}
                    onClick={() => {
                      setShowPassword((prev) => !prev);
                    }}
                    className="inline-flex min-h-11 min-w-11 shrink-0 cursor-pointer items-center justify-center rounded-[10px] border border-line-strong bg-surface text-ink-muted transition-colors duration-150 hover:bg-stone/60 hover:text-ink"
                  >
                    {showPassword ? (
                      <EyeOff aria-hidden="true" className="size-4" />
                    ) : (
                      <Eye aria-hidden="true" className="size-4" />
                    )}
                  </button>
                }
                required
                error={errors.password?.message}
                {...register('password')}
              />

              <Button
                type="submit"
                size="lg"
                className="mt-2 w-full"
                icon={<LogIn className="size-4" />}
                loading={isSubmitting}
                loadingText="Signing in…"
              >
                Sign in
              </Button>
            </form>

            <div className="mt-6 border-t border-line pt-4 text-center">
              <Link
                to="/about"
                className="inline-flex items-center gap-1.5 text-sm font-medium text-accent-700 underline underline-offset-4 hover:text-teal-800"
              >
                How Milaap works &amp; data privacy
                <ArrowUpRight aria-hidden="true" className="size-3.5" />
              </Link>
            </div>
          </section>

          <p className="flex items-start gap-2.5 rounded-[10px] border border-line bg-stone/65 px-4 py-3 text-xs leading-relaxed text-ink-muted">
            <Info aria-hidden="true" className="mt-0.5 size-4 shrink-0 text-accent-700" />
            <span>
              <strong>Synthetic data notice:</strong> All names, phone numbers, and camp records in
              this environment are synthetic test data for flood-response evaluation.
            </span>
          </p>
        </div>
      </main>
    </div>
  );
}
