import { Menu, Clock, DollarSign } from 'lucide-react';
import { useExchangeRate } from '../../hooks/useMarket';
import { formatPrice } from '../../utils/format';
import { RATE_SOURCE_LABELS } from '../../utils/exchangeRate';
import { Badge } from '../ui/Badge';
import { TimeWithAge } from '../ui/TimeWithAge';

interface HeaderProps {
  /** Opens the mobile sidebar drawer (hamburger menu). */
  onMenuClick: () => void;
}

/** Top bar — hamburger menu on mobile plus the exchange-rate chip. */
export function Header({ onMenuClick }: HeaderProps) {
  const { data: rate, isLoading, isError } = useExchangeRate();

  return (
    <header className="bg-white border-b border-slate-200 px-4 py-4 md:px-6">
      <div className="flex items-center justify-between gap-3">
        {/* ── FIRST child → RIGHT in RTL — hamburger, mobile only ── */}
        <button
          onClick={onMenuClick}
          className="md:hidden p-2 -ml-2 text-slate-600 hover:text-slate-900 hover:bg-slate-100 rounded-lg transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500"
          aria-label="باز کردن منو"
        >
          <Menu className="w-6 h-6" />
        </button>

        {/* ── LAST child → LEFT in RTL ──────────────────────────────── */}
        <div className="flex flex-col gap-1 min-w-0">
          {/* Exchange rate with source, time and age (always visible) */}
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <DollarSign className="w-4 h-4 text-emerald-600 shrink-0" />
            <span className="text-slate-600">نرخ تتر:</span>
            {isLoading ? (
              <span className="h-4 w-16 bg-slate-200 rounded animate-pulse" />
            ) : (
              <span className="font-semibold text-slate-800">
                {rate ? `${formatPrice(rate.toman_per_usdt)} تومان` : isError ? 'بارگذاری نشد' : 'موجود نیست'}
              </span>
            )}
            {rate?.is_stale && <Badge variant="warning">قدیمی‌تر از ۲۴ ساعت</Badge>}
            {rate && isError && <Badge variant="warning">بارگذاری دوباره ناموفق بود</Badge>}
          </div>
          {rate && (
            <div className="flex flex-wrap items-center gap-x-2 text-xs text-slate-500">
              <Clock className="w-3.5 h-3.5" />
              <span>منبع: {RATE_SOURCE_LABELS[rate.source]}</span>
              <TimeWithAge at={rate.fetched_at} />
            </div>
          )}
        </div>
      </div>
    </header>
  );
}