import { BrowserRouter, Routes, Route, Navigate, useParams } from 'react-router-dom';
import { lazy, Suspense } from 'react';
import type { ComponentType } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ErrorBoundary } from './components/ErrorBoundary';
import { AppLayout } from './components/layout/AppLayout';
import { PageLoadingFallback } from './components/ui/PageLoadingFallback';

// Route-based code splitting: each page is a lazy chunk so heavy dependencies
// (Recharts, TanStack Table) and page code load only when their route is first
// visited. Named exports are adapted to default via the `.then` mapper.
const MarketOverviewPage = lazy(() =>
  import('./pages/MarketOverviewPage').then((m) => ({ default: m.MarketOverviewPage }))
);
const ProductsPage = lazy(() =>
  import('./pages/ProductsPage').then((m) => ({ default: m.ProductsPage }))
);
const ProductDetailPage = lazy(() =>
  import('./pages/ProductDetailPage').then((m) => ({ default: m.ProductDetailPage }))
);
const MarginsPage = lazy(() =>
  import('./pages/MarginsPage').then((m) => ({ default: m.MarginsPage }))
);
const ShipmentsPage = lazy(() =>
  import('./pages/ShipmentsPage').then((m) => ({ default: m.ShipmentsPage }))
);
const ShipmentFormPage = lazy(() =>
  import('./pages/ShipmentFormPage').then((m) => ({ default: m.ShipmentFormPage }))
);
const ShipmentDetailPage = lazy(() =>
  import('./pages/ShipmentDetailPage').then((m) => ({ default: m.ShipmentDetailPage }))
);

// DataProbe is a developer-only diagnostics page. Imported dynamically and
// gated behind import.meta.env.DEV so Vite prunes it from the production
// bundle (dev servers still get /_debug/data; prod builds omit it entirely).
// The lazy fallback branch keeps the type a valid JSX component and is itself
// dead-code eliminated by the `false && ...` route guard below in prod.
const DataProbe = import.meta.env.DEV
  ? lazy(() => import('./pages/_debug/DataProbe').then((m) => ({ default: m.DataProbe })))
  : lazy(() => Promise.resolve({ default: () => null }));

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60 * 60 * 1000,  // 1 hour (data updates every 4 days)
      gcTime: 4 * 60 * 60 * 1000, // 4 hours
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
    },
  },
});

/** A page of its own for each shipment: what was typed, chosen or refused for one never shows for another. */
function PerShipment({ page: Page }: { page: ComponentType }) {
  const { id = 'new' } = useParams<{ id: string }>();
  return <Page key={id} />;
}

export default function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <BrowserRouter>
          {/* Suspense wraps the DEV-only DataProbe route too; the per-page
              fallback for nested routes lives around AppLayout's <Outlet />. */}
          <Suspense fallback={<PageLoadingFallback />}>
            <Routes>
              {import.meta.env.DEV && <Route path="/_debug/data" element={<DataProbe />} />}
              <Route path="/" element={<AppLayout />}>
                <Route index element={<MarketOverviewPage />} />
                <Route path="products" element={<ProductsPage />} />
                <Route path="products/:torobId" element={<ProductDetailPage />} />
                <Route path="margins" element={<MarginsPage />} />
                <Route path="shipments" element={<ShipmentsPage />} />
                <Route path="shipments/new" element={<PerShipment page={ShipmentFormPage} />} />
                <Route path="shipments/:id" element={<PerShipment page={ShipmentDetailPage} />} />
                <Route path="shipments/:id/edit" element={<PerShipment page={ShipmentFormPage} />} />
                <Route path="*" element={<Navigate to="/" replace />} />
              </Route>
            </Routes>
          </Suspense>
        </BrowserRouter>
      </QueryClientProvider>
    </ErrorBoundary>
  );
}