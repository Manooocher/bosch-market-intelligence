import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import contract from '../../API_CONTRACT.md?raw';
import { apiClient } from '../api/client';
import { fromRaw } from '../api/shipments';
import type { Raw, ShipmentDetail } from '../api/shipments';
import type { ExchangeRate } from '../api/types';
import { Header } from '../components/layout/Header';
import { ToastProvider } from '../components/ui/ToastProvider';
import { ShipmentDetailPage } from './ShipmentDetailPage';
import { ShipmentFormPage } from './ShipmentFormPage';

const stored: Raw<ShipmentDetail> = {
  id: 1, name: 'Invented shipment', status: 'finalized', notes: 'invented',
  result_status: 'stored', calculation_revision: 1,
  rate: {
    rate_toman_per_usd: 200000, rate_toman_per_usdt: 200000, rate_source: 'tabdeal', rate_at: '2026-01-15T06:00:00Z',
    rate_entered_by: null, conversion_basis: 'assumed_1_usd_1_usdt', spread_toman_per_usd: 0,
  },
  automatic_rate: null, dollar_rate: 200000,
  created_at: '2026-01-15T06:00:00Z', finalized_at: '2026-01-15T07:00:00Z',
  total_value_usd: '100', total_costs_usd: '10',
  items: [{
    id: 1, title: 'Invented washer', sku: 'INVENTED1', nabkade_product_id: null, torob_product_id: 'invented-listing',
    quantity: 1, unit_purchase_price_usd: '100', total_value_usd: '100', allocated_cost_usd: '10',
    allocated_cost_per_unit_usd: '10.00', landed_cost_usd: '110.00', landed_cost_per_unit_toman: 22000000,
    market_min_toman: 27500000, market_median_toman: 33000000, market_fetched_at: '2026-01-14T06:00:00Z',
    margin_vs_min_toman: 5500000, gross_margin_at_market_min_pct: '20.0', markup_at_market_min_pct: '25.0',
    margin_vs_median_toman: 11000000, gross_margin_at_market_median_pct: '33.3', markup_at_market_median_pct: '50.0',
    margin_vs_min_pct: '25.0', margin_vs_median_pct: '50.0', is_profitable: true,
  }],
  costs: [{ id: 1, cost_type: 'shipping', description: 'invented', amount_usd: '10' }],
  message: 'finalized',
};
const threeHoursAgo = new Date(Date.now() - 3.5 * 3600_000).toISOString();
const automatic: ExchangeRate = { toman_per_usdt: 200000, source: 'tabdeal', fetched_at: threeHoursAgo, age_seconds: 12600, is_stale: false };
const draft = { ...stored, status: 'draft' as const, result_status: 'preview' as const, automatic_rate: automatic, message: 'English' };

let shipment: Raw<ShipmentDetail>;
beforeEach(() => {
  shipment = draft;
  vi.spyOn(console, 'error').mockImplementation(() => {});
  // The invented server: at a manual rate it returns that rate, and 1 Toman more for each Toman of the rate.
  vi.spyOn(apiClient, 'get').mockImplementation(async (url, config) => {
    const { manual_rate_toman_per_usd: manual } = (config?.params ?? {}) as Record<string, number | null>;
    if (url.endsWith('/overview')) return { data: { exchange_rate: automatic } };
    if (!manual) return { data: shipment };
    const rate = { ...stored.rate, rate_toman_per_usd: manual, rate_toman_per_usdt: null, rate_source: 'manual' };
    return { data: { ...shipment, rate, items: [{ ...stored.items[0], landed_cost_per_unit_toman: manual * 110 }] } };
  });
});

const finalize = () => screen.findByRole('button', { name: 'نهایی‌سازی' });
const refuse = (code: string) =>
  vi.spyOn(apiClient, 'post').mockRejectedValue({ response: { status: 409, data: { detail: { code, message: 'English' } } } });

function show(path = '/shipments/1') {
  const { container } = render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks(); // so each test counts its own requests
});
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/" element={<Header onMenuClick={() => {}} />} />
            <Route path="/shipments/new" element={<ShipmentFormPage />} />
            <Route path="/shipments/:id" element={<ShipmentDetailPage />} />
let queryClient: QueryClient;
          </Routes>
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
  return container;
}

describe('shipment result and rate', () => {
            <Route path="/shipments/:id/edit" element={<ShipmentFormPage />} />
  it('has types that agree with the contract, and turns only decimal strings into numbers', () => {
    const example = contract.split('`GET /api/shipments/{id}`')[1].split('```json')[1].split('```')[0];
    expect(JSON.parse(example)).toEqual(stored);
    const { items, rate, total_value_usd } = fromRaw<ShipmentDetail>(stored);
    expect([items[0].gross_margin_at_market_min_pct, items[0].landed_cost_usd, total_value_usd]).toEqual([20, 110, 100]);
    expect([items[0].landed_cost_per_unit_toman, rate]).toEqual([22000000, stored.rate]);
  });

  it('shows a stored result with rate, source, basis, spread, both measures and the market time', async () => {
    shipment = { ...stored, items: [{ ...stored.items[0], market_fetched_at: threeHoursAgo }] };
    const page = show();
    await screen.findByText('۲۲٬۰۰۰٬۰۰۰');
    for (const text of ['تمام‌شده (تومان)', '۲۰۰٬۰۰۰', 'منبع: تبدیل', '۱ دلار برابر ۱ تتر', 'اسپرد: ۰ تومان', '+20.0%', '+25.0%', '+33.3%', '+50.0%', '(۳ ساعت پیش)'])
      expect(page).toHaveTextContent(text);
    expect(page).not.toHaveTextContent(/ریال|English|finalized/);
    expect(screen.queryByRole('button', { name: 'نهایی‌سازی' })).toBeNull();
  });

  it('shows no figure in Toman without a stored result', async () => {
    const missing = Object.fromEntries(Object.entries(stored.items[0]).map(([k, v]) => [k, /_(toman|pct|at)$|profitable/.test(k) ? null : v]));
    shipment = { ...stored, result_status: 'no_stored_result', rate: null, items: [missing as Raw<ShipmentDetail>['items'][0]] };
    const page = show();
    await screen.findByText(/نتیجه‌ی ذخیره‌شده ندارد/);
    expect(page).toHaveTextContent('۱۱۰'); // the stored USD cost
    expect(page).not.toHaveTextContent(/[۰-۹]{3}٬[۰-۹]{3}|[۰-۹] تومان|%|سودآور|زیان/);
  });

  it.each([
    [{ ...automatic, is_stale: true }, /قدیمی‌تر از ۲۴ ساعت است/],
    [null, /موجود نیست؛/],
  ])('does not finalize with a stale or missing automatic rate', async (rate, reason) => {
    shipment = { ...draft, automatic_rate: rate };
    show();
    expect(await finalize()).toBeDisabled();
    expect(screen.getByText(reason)).toBeInTheDocument();
    expect(screen.getByLabelText('نرخ خودکار')).toBeChecked();
  });

  it('previews and finalizes with exactly the manual rate that was entered', async () => {
    const post = vi.spyOn(apiClient, 'post').mockResolvedValue({ data: stored });
    const user = userEvent.setup();
    const page = show();
    await user.click(await screen.findByLabelText('نرخ دستی'));
    expect(page).not.toHaveTextContent('۲۲٬۰۰۰٬۰۰۰'); // not the result at the automatic rate
    await user.type(screen.getByLabelText('تومان به ازای هر دلار'), '2100000');
    expect(page).toHaveTextContent('+950.0%'); // 2,100,000 / 200,000 - 1: a value in Rial is noticed
    await user.type(screen.getByLabelText(/نام ثبت‌کننده/), ' Invented ');
    expect(await finalize()).toBeDisabled();
    await user.click(screen.getByRole('button', { name: 'نمایش نتیجه با این نرخ' }));
    await screen.findByText('۲۳۱٬۰۰۰٬۰۰۰'); // 110 USD * 2,100,000
    await user.click(await finalize());
    expect(post).toHaveBeenCalledWith('/api/shipments/1/finalize', { rate_source: 'manual', rate_toman_per_usd: 2100000, entered_by: 'Invented' });
    await waitFor(() => expect(screen.queryByRole('button', { name: 'نهایی‌سازی' })).toBeNull());
  });

  it.each([
    ['rate_changed', /نرخ خودکار تغییر کرده/],
    ['rate_stale', /قدیمی‌تر از ۲۴ ساعت است/],
    ['rate_missing', /موجود نیست؛/],
    ['no_purchase_value', /قیمت خرید ندارد/],
  ])('explains the refusal %s in Persian, loads the rate again and does not switch to a manual one', async (code, text) => {
    const post = refuse(code);
    const page = show();
    const button = await finalize();
    shipment = { ...draft, rate: { ...stored.rate!, rate_toman_per_usd: 205000, rate_toman_per_usdt: 205000 } };
    await userEvent.click(button);
    expect(await screen.findByRole('alert')).toHaveTextContent(text);
    expect(post).toHaveBeenCalledWith('/api/shipments/1/finalize', { rate_source: 'automatic', rate_toman_per_usdt: 200000 });
    expect(page).toHaveTextContent('۲۰۵٬۰۰۰');
    expect(page).not.toHaveTextContent('English');
    expect(screen.getByLabelText('نرخ خودکار')).toBeChecked();
  });

  it('keeps what the user typed when the shipment is loaded again', async () => {
    show('/shipments/1/edit');
    const price = await screen.findByDisplayValue('100');
    await userEvent.clear(price);
    await userEvent.type(price, '540');
    shipment = { ...draft, automatic_rate: { ...automatic, age_seconds: 12660 } };
    await act(async () => {
      await queryClient.refetchQueries();
      await new Promise((resolve) => setTimeout(resolve, 50)); // the query tells the page in a later timer
    });
    expect(apiClient.get).toHaveBeenCalledTimes(2);
    expect(screen.getByDisplayValue('540')).toBe(price);
  });

  it('fills the form with the present shipment, not with an outdated copy', async () => {
    shipment = { ...draft, name: 'Edited shipment' };
    show('/shipments/1');
    await screen.findByText('Edited shipment');
    shipment = { ...draft, name: 'Edited again' };
    await queryClient.invalidateQueries({ refetchType: 'none' });
    await userEvent.click(screen.getByRole('button', { name: 'ویرایش' }));
    expect(await screen.findByDisplayValue('Edited again')).toBeInTheDocument();
  });

  it('has no label in Rial and none that says live, on any page', () => {
    const files = import.meta.glob<string>('../**/*.tsx', { query: '?raw', import: 'default', eager: true });
    expect(Object.keys(files).filter((f) => !f.endsWith('.test.tsx') && /ریال|لحظه‌ای|هر ۴ روز/.test(files[f]))).toEqual([]);
    expect(files['../components/sellers/SellerTable.tsx']).toContain('قیمت (تومان)');
  });

  it('cannot finalize from the form', async () => {
    show('/shipments/new');
    expect(screen.getByRole('button', { name: 'ذخیره پیش‌نویس' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /نهایی/ })).toBeNull();
  });

  it('has a header with the rate in Toman, its source, time and age, and no promise about updates', async () => {
    const page = show('/');
    await screen.findByText('۲۰۰٬۰۰۰ تومان');
    expect(page).toHaveTextContent(/منبع: تبدیل.*\(۳ ساعت پیش\)/);
    expect(page).not.toHaveTextContent(/ریال|لحظه|هر ۴ روز/);
  });
});
