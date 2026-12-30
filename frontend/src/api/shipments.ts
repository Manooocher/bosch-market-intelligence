import { apiClient } from './client';
import type { ExchangeRate } from './types';

/** What the API sends: USD amounts and percentages are decimal strings, Toman amounts and rates integers. */
export type Raw<T> = T extends object ? { [K in keyof T]: RawField<K, T[K]> } : T;
type RawField<K, V> = K extends `${string}_per_usd` ? V
  : K extends `${string}_usd` | `${string}_pct` ? string | Extract<V, null>
  : Raw<V>;

/** The only place that turns the decimal strings into numbers. Components only format them. */
export function fromRaw<T>(raw: Raw<T>): T {
  return JSON.parse(JSON.stringify(raw), (key, value: unknown) =>
    typeof value === 'string' && /_(usd|pct)$/.test(key) ? Number(value) : value,
  ) as T;
}

// ── Input types (matching backend ShipmentCreate / ShipmentItemCreate / ShipmentCostCreate) ──
export type CostType = 'shipping' | 'customs' | 'insurance' | 'warehouse' | 'handling' | 'other';

export interface ShipmentItemInput {
  title: string;
  sku?: string | null;
  quantity: number;
  unit_purchase_price_usd: number;
  nabkade_product_id?: string | null;
  torob_product_id?: string | null;
}

export interface ShipmentCostInput {
  cost_type: CostType;
  description?: string | null;
  amount_usd: number;
}

export interface ShipmentCreateInput {
  name: string;
  notes?: string | null;
  items: ShipmentItemInput[];
  costs: ShipmentCostInput[];
}

export interface ShipmentUpdateInput {
  name?: string;
  notes?: string | null;
  items?: ShipmentItemInput[];
  costs?: ShipmentCostInput[];
}

// ── Output types (matching ItemResultOut / ShipmentCostOut / ShipmentListRow / ShipmentDetailOut) ──
export interface ShipmentListItem {
  id: number;
  name: string;
  status: 'draft' | 'finalized';
  created_at: string | null;
  finalized_at: string | null;
  item_count: number;
  total_value_usd: number;
  total_costs_usd: number;
}

export interface ShipmentItemResult {
  id: number;
  title: string;
  sku: string | null;
  nabkade_product_id: string | null;
  torob_product_id: string | null;
  quantity: number;
  unit_purchase_price_usd: number;
  total_value_usd: number;
  allocated_cost_usd: number | null;
  allocated_cost_per_unit_usd: number | null;
  landed_cost_usd: number | null;
  landed_cost_per_unit_toman: number | null;
  market_min_toman: number | null;
  market_median_toman: number | null;
  market_fetched_at: string | null;
  // Two scenarios: a sale at market minimum and at market median.
  margin_vs_min_toman: number | null;
  gross_margin_at_market_min_pct: number | null;
  markup_at_market_min_pct: number | null;
  margin_vs_median_toman: number | null;
  gross_margin_at_market_median_pct: number | null;
  markup_at_market_median_pct: number | null;
  margin_vs_min_pct: number | null; // deprecated: markup_at_market_min_pct
  margin_vs_median_pct: number | null; // deprecated: markup_at_market_median_pct
  is_profitable: boolean | null;
}

export interface ShipmentCostResult {
  id: number;
  cost_type: CostType;
  description: string | null;
  amount_usd: number;
}

export interface ShipmentRate {
  rate_toman_per_usd: number;
  rate_toman_per_usdt: number | null; // null for a manual rate, like the spread
  rate_source: ExchangeRate['source'] | 'manual';
  rate_at: string;
  rate_entered_by: string | null; // a typed name, not verified
  conversion_basis: 'assumed_1_usd_1_usdt' | 'stated_per_usd';
  spread_toman_per_usd: number | null;
}

/** The rate and the fingerprint of the result that the user saw. */
export type FinalizeInput = { inputs_fingerprint: string } & (
  | { rate_source: 'automatic'; rate_toman_per_usdt: number }
  | { rate_source: 'manual'; rate_toman_per_usd: number; entered_by: string }
);

export interface ShipmentDetail {
  id: number;
  name: string;
  status: 'draft' | 'finalized';
  notes: string | null;
  result_status: 'preview' | 'stored' | 'no_stored_result';
  calculation_revision: number | null;
  rate: ShipmentRate | null;
  automatic_rate: ExchangeRate | null; // drafts only
  inputs_fingerprint: string | null; // drafts only: finalizing sends it back
  dollar_rate: number | null; // deprecated: rate.rate_toman_per_usd
  created_at: string | null;
  finalized_at: string | null;
  total_value_usd: number;
  total_costs_usd: number;
  items: ShipmentItemResult[];
  costs: ShipmentCostResult[];
  message?: string | null;
}

export const shipmentsApi = {
  list: async (): Promise<ShipmentListItem[]> => {
    const res = await apiClient.get<Raw<ShipmentListItem[]>>('/api/shipments');
    return fromRaw<ShipmentListItem[]>(res.data);
  },

  /** A draft is calculated at the manual rate when there is one, else at the automatic rate. */
  get: async (id: number, manualRate: number | null = null): Promise<ShipmentDetail> => {
    const params = { manual_rate_toman_per_usd: manualRate };
    const res = await apiClient.get<Raw<ShipmentDetail>>(`/api/shipments/${id}`, { params });
    return fromRaw<ShipmentDetail>(res.data);
  },

  create: async (payload: ShipmentCreateInput): Promise<ShipmentDetail> => {
    const res = await apiClient.post<Raw<ShipmentDetail>>('/api/shipments', payload);
    return fromRaw<ShipmentDetail>(res.data);
  },

  update: async (id: number, payload: ShipmentUpdateInput): Promise<ShipmentDetail> => {
    const res = await apiClient.put<Raw<ShipmentDetail>>(`/api/shipments/${id}`, payload);
    return fromRaw<ShipmentDetail>(res.data);
  },

  delete: async (id: number): Promise<{ status: string; id: number }> => {
    const res = await apiClient.delete<{ status: string; id: number }>(`/api/shipments/${id}`);
    return res.data;
  },

  finalize: async (id: number, body: FinalizeInput): Promise<ShipmentDetail> => {
    const res = await apiClient.post<Raw<ShipmentDetail>>(`/api/shipments/${id}/finalize`, body);
    return fromRaw<ShipmentDetail>(res.data);
  },
};