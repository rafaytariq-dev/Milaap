import { lazy } from 'react';
import type { FeatureRoute } from '../registry';

const TestPhonePage = lazy(() =>
  import('./TestPhonePage').then((m) => ({ default: m.TestPhonePage })),
);

export const featureRoutes: FeatureRoute[] = [
  {
    path: '/test-phone',
    element: <TestPhonePage />,
    roles: ['admin'],
    nav: { label: 'Test phone', order: 95 },
  },
];
