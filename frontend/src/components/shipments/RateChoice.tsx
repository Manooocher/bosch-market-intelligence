import { useState } from 'react';
import type { ExchangeRate } from '../../api/types';
import { RATE_SOURCE_LABELS } from '../../utils/exchangeRate';
import { formatNumber, formatPercent } from '../../utils/format';
import { Badge } from '../ui/Badge';
import { Card } from '../ui/Card';
import { TimeWithAge } from '../ui/TimeWithAge';

interface RateChoiceProps {
  automatic: ExchangeRate | null;
  isManual: boolean;
  onChoose: (isManual: boolean) => void;
  /** The manual rate to calculate with; null while the typed value was not submitted. */
  onManualRate: (tomanPerUsd: number | null) => void;
  enteredBy: string;
  onEnteredBy: (name: string) => void;
}

const inputCls =
  'mt-1 block w-full px-3 py-2 rounded-lg border border-slate-200 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500';

/** The user chooses the rate of a draft. Nothing here switches from one kind to the other by itself. */
export function RateChoice({ automatic, isManual, onChoose, onManualRate, enteredBy, onEnteredBy }: RateChoiceProps) {
  const [typed, setTyped] = useState('');
  const typedRate = Number(typed);

  return (
    <Card className="mb-6">
      <h2 className="text-lg font-semibold text-slate-800 mb-3">نرخ محاسبه</h2>
      <div className="flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-700">
        <label className="inline-flex items-center gap-2">
          <input type="radio" name="rate-kind" checked={!isManual} onChange={() => onChoose(false)} />
          نرخ خودکار
        </label>
        <label className="inline-flex items-center gap-2">
          <input type="radio" name="rate-kind" checked={isManual} onChange={() => onChoose(true)} />
          نرخ دستی
        </label>
      </div>
      {!automatic ? <p className="mt-3 text-sm text-slate-600">نرخ خودکار موجود نیست.</p> : (
        <p className="mt-3 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-slate-600">
          <span>نرخ خودکار: {formatNumber(automatic.toman_per_usdt)} تومان به ازای هر تتر</span>
          <span>منبع: {RATE_SOURCE_LABELS[automatic.source]}</span>
          <TimeWithAge at={automatic.fetched_at} />
          {automatic.is_stale && <Badge variant="warning">قدیمی‌تر از ۲۴ ساعت</Badge>}
        </p>
      )}
      {isManual && (
        <form
          className="mt-4 flex flex-wrap items-end gap-3"
          onSubmit={(e) => {
            e.preventDefault();
            onManualRate(typedRate);
          }}
        >
          <label className="flex-1 min-w-[12rem] text-sm text-slate-600">
            تومان به ازای هر دلار
            <input
              type="number" required min={1} max={1_000_000_000} step={1}
              dir="ltr"
              value={typed}
              onChange={(e) => {
                setTyped(e.target.value);
                onManualRate(null);
              }}
              className={inputCls}
            />
          </label>
          <label className="flex-1 min-w-[12rem] text-sm text-slate-600">
            نام ثبت‌کننده (تأیید هویت نمی‌شود)
            <input type="text" maxLength={100} value={enteredBy} onChange={(e) => onEnteredBy(e.target.value)} className={inputCls} />
          </label>
          <button
            type="submit"
            className="px-4 py-2 border border-indigo-600 text-indigo-600 hover:bg-indigo-50 rounded-lg text-sm font-medium transition-colors"
          >
            نمایش نتیجه با این نرخ
          </button>
          {typedRate > 0 && (
            <p className="w-full text-sm text-slate-600">
              {formatNumber(typedRate)} تومان
              {automatic && (
                <>
                  ، اختلاف با نرخ خودکار:{' '}
                  <strong dir="ltr">{formatPercent((typedRate / automatic.toman_per_usdt - 1) * 100)}</strong>
                </>
              )}
            </p>
          )}
        </form>
      )}
    </Card>
  );
}
