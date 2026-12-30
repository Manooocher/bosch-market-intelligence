import type { ShipmentRate } from '../api/shipments';

export const RATE_SOURCE_LABELS: Record<ShipmentRate['rate_source'], string> = {
  tabdeal: 'تبدیل',
  monitor: 'تبدیل، از آخرین پایش',
  manual: 'دستی',
};

export const CONVERSION_BASIS_LABELS: Record<ShipmentRate['conversion_basis'], string> = {
  assumed_1_usd_1_usdt: 'با این فرض که ۱ دلار برابر ۱ تتر است',
  stated_per_usd: 'نرخ مستقیم هر دلار',
};

/** Why a shipment cannot be finalized, by the code of the 409 answer. */
export const REFUSALS: Record<string, string> = {
  rate_missing: 'نرخ خودکار موجود نیست؛ با آن نمی‌توان نهایی کرد.',
  rate_stale: 'نرخ خودکار قدیمی‌تر از ۲۴ ساعت است؛ با آن نمی‌توان نهایی کرد.',
  rate_changed: 'نرخ خودکار تغییر کرده و محموله نهایی نشد. نتیجه با نرخ جدید را بررسی کنید.',
  no_purchase_value: 'محموله‌ای که هیچ قلمی با قیمت خرید ندارد نهایی نمی‌شود.',
};

/** Always Persian: the text of the API is English. */
export function finalizeErrorMessage(e: unknown): string {
  const detail = (e as { response?: { data?: { detail?: { code?: string } } } } | null)?.response?.data?.detail;
  return REFUSALS[detail?.code ?? ''] ?? 'خطا در نهایی‌سازی. وضعیت فعلی محموله را در همین صفحه ببینید.';
}
