import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { lazy, Suspense, useState, type ReactNode } from 'react';
import { createBrowserRouter, RouterProvider, type RouteObject } from 'react-router';
import { AuthProvider } from './auth/AuthProvider';
import { RequireAuth } from './auth/RequireAuth';
import { RequireRole } from './auth/RequireRole';
import { Skeleton } from './components/ui';
import { LoginPage } from './features/auth/LoginPage';
import { featureRoutes, type FeatureRoute } from './features/registry';
import { AppShell } from './layout/AppShell';
import { NotFoundPage } from './pages/NotFoundPage';

const AboutPage = lazy(() => import('./pages/AboutPage').then((m) => ({ default: m.AboutPage })));

/** `/login` and `/about` are public; every feature route sits inside RequireAuth and AppShell. */
export function buildRoutes(features: readonly FeatureRoute[] = featureRoutes): RouteObject[] {
  return [
    { path: '/login', element: <LoginPage /> },
    {
      path: '/about',
      element: (
        <Suspense fallback={<Skeleton label="Loading page" lines={6} />}>
          <AboutPage />
        </Suspense>
      ),
    },
    {
      element: (
        <RequireAuth>
          <AppShell routes={features} />
        </RequireAuth>
      ),
      children: [
        ...features.map((route) => {
          const content = (
            <Suspense fallback={<Skeleton label="Loading page" lines={6} />}>
              {route.element}
            </Suspense>
          );
          return {
            path: route.path,
            element: route.roles ? (
              <RequireRole roles={route.roles}>{content}</RequireRole>
            ) : (
              content
            ),
          };
        }),
        { path: '*', element: <NotFoundPage /> },
      ],
    },
  ];
}

export const routes = buildRoutes();

export function AppProviders({ children }: { children: ReactNode }) {
  const [queryClient] = useState(() => new QueryClient());
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>{children}</AuthProvider>
    </QueryClientProvider>
  );
}

export function App() {
  const [router] = useState(() => createBrowserRouter(routes));
  return (
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>
  );
}
