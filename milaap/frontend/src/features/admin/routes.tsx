import type { FeatureRoute } from '../registry';
import { AdminPage } from './AdminPage';
export const featureRoutes: FeatureRoute[] = [
  { path: '/admin', element: <AdminPage />, roles: ['admin'], nav: { label: 'Admin', order: 90 } },
];
