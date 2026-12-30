import { useNavigate, useParams } from 'react-router-dom';
import { ArrowRight, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useShipment } from '../hooks/useShipments';
import { shipmentsApi } from '../api/shipments';
import { RateChoice } from '../components/shipments/RateChoice';
import { useToast } from '../hooks/useToast';
import { apiErrorMessage } from '../utils/error';
import { Card } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { ErrorState } from '../components/ui/ErrorState';
import { Spinner } from '../components/ui/Loading';
import { ConfirmModal } from '../components/ui';
import { TimeWithAge } from '../components/ui/TimeWithAge';
import { CONVERSION_BASIS_LABELS, RATE_SOURCE_LABELS, REFUSALS, finalizeErrorMessage } from '../utils/exchangeRate';
import { formatNumber, formatDate, formatPercent } from '../utils/format';
import { COST_TYPE_LABELS } from '../utils/shipmentCosts';
import type { FinalizeInput, ShipmentItemResult, ShipmentRate } from '../api/shipments';

/** Both measures of one scenario: gross margin = (P - C) / P, markup = (P - C) / C. */
function Scenario({ grossMargin, markup }: { grossMargin: number | null; markup: number | null }) {
  if (grossMargin == null || markup == null) return <Badge variant="neutral">بدون داده</Badge>;
  const variant = grossMargin > 0 ? 'success' : 'danger';
  return (
    <div className="flex flex-col items-start gap-1">
      <Badge variant={variant}>حاشیه ناخالص <span dir="ltr">{formatPercent(grossMargin)}</span></Badge>
      <Badge variant={variant}>سود روی هزینه <span dir="ltr">{formatPercent(markup)}</span></Badge>
    </div>
  );
}

function RateDetails({ rate }: { rate: ShipmentRate }) {
  const spread = rate.spread_toman_per_usd;
  return (
    <ul className="mt-2 space-y-0.5 text-xs text-slate-500">
      <li>منبع: {RATE_SOURCE_LABELS[rate.rate_source]}</li>
      <li>زمان نرخ: <TimeWithAge at={rate.rate_at} /></li>
      {rate.rate_entered_by && <li>ثبت‌کننده: {rate.rate_entered_by} (هویت تأیید نشده)</li>}
      <li>مبنای تبدیل: {CONVERSION_BASIS_LABELS[rate.conversion_basis]}</li>
      <li>اسپرد: {spread == null ? 'ندارد' : `${formatNumber(spread)} تومان به ازای هر دلار`}</li>
    </ul>
  );
}

function profitBadge(p: boolean | null) {
  if (p == null) return <Badge variant="neutral">بدون داده</Badge>;
  return <Badge variant={p ? 'success' : 'danger'}>{p ? 'سودآور' : 'زیان‌ده'}</Badge>;
}

function ItemRow({ item, onClick }: { item: ShipmentItemResult; onClick: () => void }) {
  return (
    <tr
      onClick={onClick}
      className="border-b border-slate-100 hover:bg-slate-50 cursor-pointer transition-colors"
    >
      <td className="px-4 py-3">
        <div className="font-medium text-slate-800 max-w-xs truncate" title={item.title}>{item.title}</div>
        {item.sku && <div className="text-xs text-slate-400" dir="ltr">{item.sku}</div>}
      </td>
      <td className="px-4 py-3 text-slate-600">{item.quantity}</td>
      <td className="px-4 py-3 text-slate-700" dir="ltr">{formatNumber(item.unit_purchase_price_usd)}</td>
      <td className="px-4 py-3 text-slate-700" dir="ltr">{formatNumber(item.allocated_cost_per_unit_usd)}</td>
      <td className="px-4 py-3 text-slate-700 font-medium" dir="ltr">{formatNumber(item.landed_cost_usd)}</td>
      <td className="px-4 py-3 text-slate-700" dir="ltr">{item.landed_cost_per_unit_toman != null ? formatNumber(item.landed_cost_per_unit_toman) : '—'}</td>
      <td className="px-4 py-3 text-slate-700" dir="ltr">{item.market_min_toman != null ? formatNumber(item.market_min_toman) : '—'}</td>
      <td className="px-4 py-3 text-slate-700" dir="ltr">{item.market_median_toman != null ? formatNumber(item.market_median_toman) : '—'}</td>
      <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap"><TimeWithAge at={item.market_fetched_at} /></td>
      <td className="px-4 py-3"><Scenario grossMargin={item.gross_margin_at_market_min_pct} markup={item.markup_at_market_min_pct} /></td>
      <td className="px-4 py-3"><Scenario grossMargin={item.gross_margin_at_market_median_pct} markup={item.markup_at_market_median_pct} /></td>
      <td className="px-4 py-3">{profitBadge(item.is_profitable)}</td>
    </tr>
  );
}

export function ShipmentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const shipmentId = id ? Number(id) : null;
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const toast = useToast();

  const [deleteOpen, setDeleteOpen] = useState(false);

  const [manualChosen, setManualChosen] = useState(false);
  const [manualRate, setManualRate] = useState<number | null>(null);
  const [enteredBy, setEnteredBy] = useState('');

  const automaticQuery = useShipment(shipmentId);
  const { data: shipment, isLoading, error, refetch } = automaticQuery;
  const isDraft = shipment?.status === 'draft';
  const isManual = isDraft && manualChosen;
  const manualQuery = useShipment(isManual && manualRate ? shipmentId : null, manualRate);
  // What the page shows, always at the chosen rate; finalizing sends the rate of this result.
  const shown = isManual ? manualQuery : automaticQuery;
  const result = shown.data;

  const finalizeMutation = useMutation({
    mutationFn: (body: FinalizeInput) => shipmentsApi.finalize(shipmentId as number, body),
    onSuccess: (finalized) => {
      toast.success('محموله با موفقیت نهایی شد');
      queryClient.setQueryData(['shipment', shipmentId, null], finalized);
      queryClient.invalidateQueries({ queryKey: ['shipments'] });
    },
    onError: () => queryClient.invalidateQueries({ queryKey: ['shipment', shipmentId] }),
  });

  const deleteMutation = useMutation({
    mutationFn: (shipId: number) => shipmentsApi.delete(shipId),
    onSuccess: () => {
      toast.success('محموله با موفقیت حذف شد');
      queryClient.invalidateQueries({ queryKey: ['shipments'] });
      navigate('/shipments');
    },
    onError: (err: unknown) => {
      toast.error(apiErrorMessage(err, 'خطا در حذف محموله'));
    },
  });

  const handleDelete = () => {
    if (!shipment || shipment.status !== 'draft') return;
    setDeleteOpen(true);
  };

  const handleFinalize = () => {
    const rate = result?.rate;
    const inputs_fingerprint = result?.inputs_fingerprint;
    if (!rate || !inputs_fingerprint) return;
    if (rate.rate_source === 'manual') {
      finalizeMutation.mutate({
        rate_source: 'manual', rate_toman_per_usd: rate.rate_toman_per_usd, entered_by: enteredBy.trim(), inputs_fingerprint,
      });
    } else if (rate.rate_toman_per_usdt) {
      finalizeMutation.mutate({ rate_source: 'automatic', rate_toman_per_usdt: rate.rate_toman_per_usdt, inputs_fingerprint });
    }
  };

  const handleDeleteConfirm = () => {
    if (!shipment) return;
    deleteMutation.mutate(shipment.id);
    setDeleteOpen(false);
  };

  const handleDeleteCancel = () => setDeleteOpen(false);

  if (isLoading) {
    return <Spinner size="lg" />;
  }

  if (error || !shipment) {
    return (
      <div>
        <h1 className="text-2xl font-bold text-slate-800 mb-6">جزئیات محموله</h1>
        <ErrorState message={`خطا در دریافت محموله: ${String(error)}`} onRetry={() => refetch()} />
      </div>
    );
  }

  let blocked: string | null = null;
  if (invoice.total_value_usd === 0) blocked = REFUSALS.no_purchase_value;
  else if (isManual && !result) blocked = 'برای نهایی‌سازی، ابتدا نتیجه را با نرخ دستی ببینید.';
  else if (isManual && !enteredBy.trim()) blocked = 'برای نهایی‌سازی، نام ثبت‌کننده را وارد کنید.';
  else if (!isManual && !shipment.automatic_rate) blocked = REFUSALS.rate_missing;
  else if (!isManual && shipment.automatic_rate?.is_stale) blocked = REFUSALS.rate_stale;
  const refusal = finalizeMutation.isError ? finalizeErrorMessage(finalizeMutation.error, !isDraft) : null;

  return (
    <div>
      <button
        onClick={() => navigate('/shipments')}
        className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-indigo-600 mb-4"
      >
        <ArrowRight className="w-4 h-4" /> بازگشت به محموله‌ها
  const invoice = result ?? shipment; // the totals and costs that belong to the shown result
      </button>

      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-800">{shipment.name}</h1>
          <div className="flex flex-wrap items-center gap-3 mt-2 text-sm text-slate-500">
            <Badge variant={isDraft ? 'warning' : 'success'}>
              {isDraft ? 'پیش‌نویس' : 'نهایی شده'}
            </Badge>
            <span>تاریخ ایجاد: {formatDate(shipment.created_at)}</span>
            {shipment.finalized_at && <span>نهایی: {formatDate(shipment.finalized_at)}</span>}
          </div>
        </div>

        {isDraft && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => navigate(`/shipments/${shipment.id}/edit`)}
              className="px-4 py-2 border border-indigo-600 text-indigo-600 hover:bg-indigo-50 rounded-lg text-sm font-medium transition-colors"
            >
              ویرایش
            </button>
            <button
              onClick={handleFinalize}
              disabled={finalizeMutation.isPending || shown.isFetching || blocked != null}
              className="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white rounded-lg text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {finalizeMutation.isPending ? 'در حال نهایی‌سازی...' : 'نهایی‌سازی'}
            </button>
            <button
              onClick={handleDelete}
              disabled={deleteMutation.isPending}
              className="inline-flex items-center gap-1.5 px-4 py-2 bg-red-50 text-red-600 hover:bg-red-100 rounded-lg text-sm font-medium transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <Trash2 className="w-4 h-4" /> {deleteMutation.isPending ? 'در حال حذف...' : 'حذف'}
            </button>
          </div>
        )}
      </div>

      {isDraft && (
        <>
          {blocked && blocked !== refusal && <p className="mb-4 text-sm text-amber-700">{blocked}</p>}
          <RateChoice
            automatic={shipment.automatic_rate}
            isManual={isManual}
            onChoose={(manual) => {
              setManualChosen(manual);
              setManualRate(null);
              finalizeMutation.reset();
            }}
            onManualRate={setManualRate}
      {refusal && (
        <p role="alert" className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-sm text-red-700">{refusal}</p>
      )}
            enteredBy={enteredBy}
            onEnteredBy={setEnteredBy}
          />
        </>
      )}
      {shipment.result_status === 'no_stored_result' && (
        <p className="mb-4 p-3 rounded-lg bg-amber-50 border border-amber-200 text-sm text-amber-800">
          این محموله پیش از ذخیره‌شدن نتیجه‌ها نهایی شده است و نتیجه‌ی ذخیره‌شده ندارد. فقط فاکتور و هزینه‌های دلاری آن نمایش داده می‌شود.
        </p>
      )}

      {/* Summary cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <Card>
          <p className="text-sm text-slate-500">ارزش کل محموله</p>
          <p className="text-2xl font-bold text-slate-800" dir="ltr">${formatNumber(invoice.total_value_usd)}</p>
        </Card>
        <Card>
          <p className="text-sm text-slate-500">جمع هزینه‌ها</p>
          <p className="text-2xl font-bold text-slate-800" dir="ltr">${formatNumber(invoice.total_costs_usd)}</p>
        </Card>
        <Card>
          <p className="text-sm text-slate-500">نرخ این نتیجه (تومان به ازای هر دلار)</p>
          <p className="text-2xl font-bold text-slate-800" dir="ltr">{formatNumber(result?.rate?.rate_toman_per_usd)}</p>
          {result?.rate && <RateDetails rate={result.rate} />}
        </Card>
        <Card>
          <p className="text-sm text-slate-500">تعداد اقلام</p>
          <p className="text-2xl font-bold text-slate-800">{invoice.items.length}</p>
        </Card>
      </div>

      {/* Results table */}
      <Card className="mb-6" padding="sm">
        <h2 className="text-lg font-semibold text-slate-800 px-4 pt-4 mb-2">نتایج محاسبه</h2>
        {!result && (
          <div className="px-4 pb-4 text-sm text-slate-500">
            {shown.error ? <ErrorState message="خطا در محاسبه با نرخ دستی" onRetry={() => shown.refetch()} />
              : manualRate ? <Spinner /> : 'برای دیدن نتیجه، نرخ دستی را وارد کنید.'}
          </div>
        )}
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50">
              <tr className="border-b border-slate-200">
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">محصول</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">تعداد</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">خرید ($)</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">تسهیم ($)</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">تمام‌شده ($)</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">تمام‌شده (تومان)</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">کمینه بازار (تومان)</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">میانه بازار (تومان)</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">زمان قیمت بازار</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">فروش به کمینه بازار</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">فروش به میانه بازار</th>
                <th className="px-4 py-3 text-right text-xs font-semibold text-slate-500">وضعیت</th>
              </tr>
            </thead>
            <tbody>
              {result?.items.map((item) => (
                <ItemRow
                  key={item.id}
                  item={item}
                  onClick={() => item.torob_product_id && navigate(`/products/${item.torob_product_id}`)}
                />
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Cost breakdown */}
      <Card className="mb-6">
        <h2 className="text-lg font-semibold text-slate-800 mb-4">جزئیات هزینه‌ها</h2>
        {invoice.costs.length === 0 ? (
          <p className="text-sm text-slate-400">هزینه‌ای ثبت نشده است.</p>
        ) : (
          <div className="space-y-2">
            {invoice.costs.map((c) => {
              const pct = invoice.total_costs_usd > 0
                ? ((c.amount_usd / invoice.total_costs_usd) * 100).toFixed(1)
                : '0.0';
              return (
                <div key={c.id} className="flex items-center justify-between bg-slate-50 rounded-lg px-4 py-2">
                  <div>
                    <span className="font-medium text-slate-700">{COST_TYPE_LABELS[c.cost_type] ?? c.cost_type}</span>
                    {c.description && <span className="text-sm text-slate-500 mx-2">— {c.description}</span>}
                  </div>
                  <div className="text-sm text-slate-600">
                    <span className="text-slate-400 ml-2">{pct}٪</span>
                    <span className="font-medium" dir="ltr">${formatNumber(c.amount_usd)}</span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <ConfirmModal
        isOpen={deleteOpen && shipment.status === 'draft'}
        title="حذف محموله"
        message="آیا از حذف این محموله مطمئن هستید؟ این عملیات غیرقابل بازگشت است."
        confirmLabel="حذف"
        cancelLabel="انصراف"
        variant="danger"
        isLoading={deleteMutation.isPending}
        onConfirm={handleDeleteConfirm}
        onCancel={handleDeleteCancel}
      />
    </div>
  );
}