import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { useState, type ReactNode } from 'react';
import { createBrowserRouter, RouterProvider, type RouteObject } from 'react-router';
import { AuthProvider } from './auth/AuthProvider';
import { RequireAuth } from './auth/RequireAuth';
import { RequireRole } from './auth/RequireRole';
import { LoginPage } from './features/auth/LoginPage';
import { featureRoutes, type FeatureRoute } from './features/registry';
import { AppShell } from './layout/AppShell';
import { NotFoundPage } from './pages/NotFoundPage';

/** `/login` is public; every feature route sits inside RequireAuth and the AppShell. */
export function buildRoutes(features: readonly FeatureRoute[] = featureRoutes): RouteObject[] {
  return [
    { path: '/login', element: <LoginPage /> },
    {
      element: (
        <RequireAuth>
          <AppShell routes={features} />
        </RequireAuth>
      ),
      children: [
        ...features.map((route) => ({
          path: route.path,
          element: route.roles ? (
            <RequireRole roles={route.roles}>{route.element}</RequireRole>
          ) : (
            route.element
          ),
        })),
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
