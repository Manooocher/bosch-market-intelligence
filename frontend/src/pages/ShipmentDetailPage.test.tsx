import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { onlineManager, QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import contract from '../../API_CONTRACT.md?raw';
import App from '../App';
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
  result_status: 'stored', calculation_revision: 1, inputs_fingerprint: null,
  rate: {
    rate_toman_per_usd: 200000, rate_toman_per_usdt: 200000, rate_source: 'tabdeal', rate_at: '2026-01-15T06:00:00Z',
    rate_entered_by: null, conversion_basis: 'assumed_1_usd_1_usdt', spread_toman_per_usd: 0,
  },
  automatic_rate: null, dollar_rate: 200000,
  created_at: '2026-01-15T06:00:00Z', finalized_at: '2026-01-15T07:00:00Z',
  total_value_usd: '100', total_costs_usd: '10',
  items: [{
    id: 1, title: 'Invented washer', sku: 'INVENTED1', nabkade_product_id: null, torob_product_id: 'invented-listing',
    quantity: 1, unit_purchase_price_usd: '100', total_value_usd: '100', allocated_cost_usd: '10.00',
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
const AT_AUTOMATIC = 'a'.repeat(64);
const AT_MANUAL = 'b'.repeat(64);
const draft: Raw<ShipmentDetail> = {
  ...stored, status: 'draft', result_status: 'preview', calculation_revision: null, finalized_at: null,
  inputs_fingerprint: AT_AUTOMATIC, automatic_rate: automatic, message: 'English',
};
const manualRate: Raw<ShipmentDetail>['rate'] = {
  rate_toman_per_usd: 210000, rate_toman_per_usdt: null, rate_source: 'manual', rate_at: '2026-01-15T07:00:00Z',
  rate_entered_by: 'name', conversion_basis: 'stated_per_usd', spread_toman_per_usd: null,
};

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
    return { data: { ...shipment, rate, inputs_fingerprint: AT_MANUAL, items: [{ ...stored.items[0], landed_cost_per_unit_toman: manual * 110 }] } };
  });
});
afterEach(() => {
  onlineManager.setOnline(true);
  vi.useRealTimers();
  vi.restoreAllMocks(); // so each test counts its own requests
});

const finalize = () => screen.findByRole('button', { name: 'نهایی‌سازی' });
const refuse = (status: number, detail: unknown) =>
  vi.spyOn(apiClient, 'post').mockRejectedValue({ response: { status, data: { detail } } });

let queryClient: QueryClient;
function show(path = '/shipments/1') {
  queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const { container } = render(
    <QueryClientProvider client={queryClient}>
      <ToastProvider>
        <MemoryRouter initialEntries={[path]}>
          <Routes>
            <Route path="/" element={<Header onMenuClick={() => {}} />} />
            <Route path="/shipments/new" element={<ShipmentFormPage />} />
            <Route path="/shipments/:id" element={<ShipmentDetailPage />} />
            <Route path="/shipments/:id/edit" element={<ShipmentFormPage />} />
          </Routes>
        </MemoryRouter>
      </ToastProvider>
    </QueryClientProvider>,
  );
  return container;
}

describe('shipment result and rate', () => {
  it('has types that agree with the contract, and turns only decimal strings into numbers', () => {
    const [example, asDraft, asManual] = contract.split('`GET /api/shipments/{id}`')[1].split('```json').slice(1, 4)
      .map((part) => JSON.parse(part.split('```')[0]));
    expect(example).toEqual(stored);
    const sameTimes = { ...automatic, fetched_at: '2026-01-15T06:00:00Z' };
    expect({ ...example, ...asDraft }).toEqual({ ...draft, automatic_rate: sameTimes, message: asDraft.message });
    expect({ ...example, ...asManual }).toEqual({ ...stored, dollar_rate: 210000, rate: manualRate });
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

  it('shows the profit, but no markup, of an item that cost nothing', async () => {
    shipment = { ...stored, items: [{
      ...stored.items[0], landed_cost_usd: '0.00', landed_cost_per_unit_toman: 0, margin_vs_min_toman: 27500000,
      gross_margin_at_market_min_pct: '100.0', markup_at_market_min_pct: null, margin_vs_min_pct: null,
    }] };
    const page = show();
    await screen.findByText('سودآور');
    expect(page).toHaveTextContent(/حاشیه ناخالص \+100\.0%سود روی هزینه تعریف‌نشده/);
    expect(page).not.toHaveTextContent('بدون داده');
  });

  it.each([
    [1000, 'سودآور', 'bg-emerald-100'],
    [0, 'سربه‌سر', 'bg-slate-100'],
    [-1000, 'زیان‌ده', 'bg-red-100'],
  ])('names and colours a profit of %d Toman by the amount, not by the rounded percentage', async (profit, text, colour) => {
    shipment = { ...stored, items: [{
      ...stored.items[0], margin_vs_min_toman: profit, gross_margin_at_market_min_pct: '0.0', markup_at_market_min_pct: '0.0',
      is_profitable: profit > 0,
    }] };
    show();
    expect(await screen.findByText(text)).toHaveClass(colour);
    const measures = screen.getAllByText('0.0%').map((value) => value.parentElement);
    expect(measures).toHaveLength(2);
    for (const badge of measures) expect(badge).toHaveClass(colour);
    expect(screen.getByRole('columnheader', { name: 'در کمینه‌ی بازار' })).toBeInTheDocument();
  });

  it('has the time of the market prices under them and not in a column of its own', async () => {
    shipment = { ...stored, items: [{ ...stored.items[0], market_fetched_at: threeHoursAgo }] };
    show();
    const cell = (await screen.findByText(/۳ ساعت پیش/)).closest('td')!;
    expect(cell).toHaveTextContent(/۲۷٬۵۰۰٬۰۰۰.*۳۳٬۰۰۰٬۰۰۰.*۳ ساعت پیش/);
    const columns = [...cell.parentElement!.children].reduce((sum, td) => sum + (td as HTMLTableCellElement).colSpan, 0);
    expect(screen.getAllByRole('columnheader')).toHaveLength(columns);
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
    expect(post).toHaveBeenCalledWith('/api/shipments/1/finalize', {
      rate_source: 'manual', rate_toman_per_usd: 2100000, entered_by: 'Invented', inputs_fingerprint: AT_MANUAL,
    });
    await waitFor(() => expect(screen.queryByRole('button', { name: 'نهایی‌سازی' })).toBeNull());
  });

  it.each([
    ['rate_changed', /نرخ خودکار تغییر کرده/],
    ['rate_stale', /قدیمی‌تر از ۲۴ ساعت است/],
    ['rate_missing', /موجود نیست؛/],
    ['no_purchase_value', /قیمت خرید ندارد/],
    ['inputs_changed', /اقلام، هزینه‌ها یا قیمت بازار/],
  ])('explains the refusal %s in Persian, loads the rate again and does not switch to a manual one', async (code, text) => {
    const post = refuse(409, { code, message: 'English' });
    const page = show();
    const button = await finalize();
    shipment = { ...draft, rate: { ...stored.rate!, rate_toman_per_usd: 205000, rate_toman_per_usdt: 205000 } };
    await userEvent.click(button);
    expect(await screen.findByRole('alert')).toHaveTextContent(text);
    expect(post).toHaveBeenCalledWith('/api/shipments/1/finalize', {
      rate_source: 'automatic', rate_toman_per_usdt: 200000, inputs_fingerprint: AT_AUTOMATIC,
    });
    expect(page).toHaveTextContent('۲۰۵٬۰۰۰');
    expect(page).not.toHaveTextContent('English');
    expect(screen.getByLabelText('نرخ خودکار')).toBeChecked();
  });

  it('says that another request was faster, and shows the result that it stored', async () => {
    refuse(400, 'English');
    const page = show();
    const button = await finalize();
    shipment = { ...stored, rate: { ...stored.rate!, rate_toman_per_usd: 205000 } };
    await userEvent.click(button);
    expect(await screen.findByText('۲۰۵٬۰۰۰')).toBeInTheDocument();
    expect(screen.getByRole('alert')).toHaveTextContent(/درخواست دیگری.*نتیجه‌ی ذخیره‌شده/);
    expect(page).not.toHaveTextContent('English');
    expect(screen.queryByRole('button', { name: 'نهایی‌سازی' })).toBeNull();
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

  const save = () => screen.queryByRole('button', { name: 'ذخیره پیش‌نویس' });

  /** Goes from the shipment to its form while the cache has a copy that is no longer current. */
  async function editWithOldCopy(before: () => void) {
    shipment = { ...draft, name: 'Old copy' };
    show('/shipments/1');
    const edit = await screen.findByRole('button', { name: 'ویرایش' });
    await queryClient.invalidateQueries({ refetchType: 'none' });
    before();
    await userEvent.click(edit);
  }

  it('waits for a paused request, and fills the form with its answer and not with the old copy', async () => {
    await editWithOldCopy(() => onlineManager.setOnline(false));
    expect(await screen.findByRole('heading', { name: 'ویرایش محموله' })).toBeInTheDocument();
    expect([save(), screen.queryByDisplayValue('Old copy')]).toEqual([null, null]);
    shipment = { ...draft, name: 'Edited again' };
    act(() => onlineManager.setOnline(true));
    expect(await screen.findByDisplayValue('Edited again')).toBeInTheDocument();
    expect(save()).toBeInTheDocument();
  });

  it.each([
    ['without a copy', async (fail: () => void) => { fail(); show('/shipments/1/edit'); }],
    ['with an old copy', editWithOldCopy],
  ])('shows an error and no form when the shipment cannot be loaded, %s', async (_, open) => {
    await open(() => vi.spyOn(apiClient, 'get').mockRejectedValue(new Error('English')));
    const retry = () => screen.queryByRole('button', { name: 'تلاش مجدد' });
    await waitFor(() => expect({ form: save() != null, retry: retry() != null }).toEqual({ form: false, retry: true }));
    vi.spyOn(apiClient, 'get').mockResolvedValue({ data: { ...draft, name: 'Edited again' } });
    await userEvent.click(retry()!);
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

  it('says in the header that the rate could not be loaded, and not that there is none', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValue(new Error('English'));
    const page = show('/');
    await waitFor(() => expect(page).toHaveTextContent('بارگذاری نشد'));
    expect(page).not.toHaveTextContent(/موجود نیست|English/);
  });

  it('loads the rate of the header again every 15 minutes, and keeps the last one when that fails', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const page = show('/');
    await screen.findByText('۲۰۰٬۰۰۰ تومان');
    const get = vi.spyOn(apiClient, 'get').mockRejectedValue(new Error('English'));
    const before = get.mock.calls.length;
    await act(() => vi.advanceTimersByTimeAsync(14 * 60_000));
    expect(get).toHaveBeenCalledTimes(before);
    await act(() => vi.advanceTimersByTimeAsync(60_000));
    expect(get).toHaveBeenCalledTimes(before + 1);
    await waitFor(() => expect(page).toHaveTextContent(/۲۰۰٬۰۰۰ تومان.*بارگذاری دوباره ناموفق/));
  });
});

describe('one page per shipment, in the routes of the app', () => {
  /** A jump in the history: the router gets no other page in between. */
  const goTo = (path: string) => act(() => {
    window.history.pushState(null, '', path);
    window.dispatchEvent(new PopStateEvent('popstate'));
  });
  const open = (path: string) => {
    window.history.pushState(null, '', path);
    render(<App />);
  };

  it('never shows in the form of a shipment what was typed in the form of a new one', async () => {
    shipment = { ...draft, id: 7, name: 'Shipment 7' };
    const name = () => screen.findByLabelText<HTMLInputElement>(/نام محموله/);
    open('/shipments/7/edit');
    await screen.findByDisplayValue('Shipment 7');
    goTo('/shipments/new');
    const newName = (await name()).value;
    await userEvent.clear(await name());
    await userEvent.type(await name(), 'Typed');
    goTo('/shipments/7/edit');
    expect({ new: newName, 7: (await name()).value }).toEqual({ new: '', 7: 'Shipment 7' });
  });

  it('starts with the automatic rate and without the refusal of another shipment', async () => {
    shipment = { ...draft, id: 8, name: 'Shipment 8' };
    refuse(409, { code: 'inputs_changed', message: 'English' });
    open('/shipments/8');
    await userEvent.click(await screen.findByLabelText('نرخ دستی'));
    await userEvent.type(screen.getByLabelText('تومان به ازای هر دلار'), '210000');
    await userEvent.type(screen.getByLabelText(/نام ثبت‌کننده/), 'Invented');
    await userEvent.click(screen.getByRole('button', { name: 'نمایش نتیجه با این نرخ' }));
    await screen.findByText('۲۳٬۱۰۰٬۰۰۰'); // 110 USD * 210,000
    await userEvent.click(await finalize());
    await screen.findByRole('alert');
    shipment = { ...draft, id: 9, name: 'Shipment 9' };
    goTo('/shipments/9');
    await screen.findByRole('heading', { name: 'Shipment 9' });
    const automaticRate = screen.getByLabelText<HTMLInputElement>('نرخ خودکار').checked;
    expect({ automaticRate, refusal: screen.queryByRole('alert')?.textContent }).toEqual({ automaticRate: true, refusal: undefined });
  });
});
