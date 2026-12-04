import type { FeatureRoute } from '../registry';
import { TestPhonePage } from './TestPhonePage';
export const featureRoutes: FeatureRoute[] = [
  {
    path: '/test-phone',
    element: <TestPhonePage />,
    roles: ['admin'],
    nav: { label: 'Test phone', order: 95 },
  },
];
