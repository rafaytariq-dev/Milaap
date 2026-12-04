import type { FeatureRoute } from '../registry';
import { WelcomePage } from './WelcomePage';

// `/login` is public and wired in App.tsx; this is the temporary signed-in start page.
export const featureRoutes: FeatureRoute[] = [
  { path: '/', element: <WelcomePage />, nav: { label: 'Home', order: 0 } },
];
