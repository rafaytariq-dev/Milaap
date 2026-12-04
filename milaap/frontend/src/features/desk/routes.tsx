import type { FeatureRoute } from '../registry';
import { DeskPage } from './DeskPage';
export const featureRoutes: FeatureRoute[] = [
  { path: '/', element: <DeskPage />, nav: { label: 'Desk', order: 10 } },
];
