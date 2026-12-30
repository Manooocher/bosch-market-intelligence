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
  inputs_changed: 'اقلام، هزینه‌ها یا قیمت بازار تغییر کرده و محموله نهایی نشد. نتیجه‌ی جدید را بررسی کنید.',
};

const ALREADY_FINALIZED = 'درخواست دیگری این محموله را نهایی کرده است. این صفحه نتیجه‌ی ذخیره‌شده‌ی آن را نشان می‌دهد.';

/** Always Persian: the text of the API is English. */
export function finalizeErrorMessage(e: unknown, isFinalized: boolean): string {
  const response = (e as { response?: { status?: number; data?: { detail?: { code?: string } } } } | null)?.response;
  const code = response?.data?.detail?.code ?? '';
  // 400: it was no draft any more. With a code this request wrote nothing, so a finalized shipment is the work of another one.
  if (response?.status === 400 || (isFinalized && code)) return ALREADY_FINALIZED;
  return REFUSALS[code] ?? 'خطا در نهایی‌سازی. وضعیت فعلی محموله را در همین صفحه ببینید.';
}
