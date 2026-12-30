import { useQuery } from '@tanstack/react-query';
import { shipmentsApi } from '../api/shipments';

const STALE_TIME = 60 * 1000;
const CACHE_TIME = 5 * 60 * 1000;

export function useShipments() {
  return useQuery({
    queryKey: ['shipments'],
    queryFn: () => shipmentsApi.list(),
    staleTime: STALE_TIME,
    gcTime: CACHE_TIME,
  });
}

/** With a manual rate (Toman per USD) a draft is calculated at that rate. Each rate has its own cache entry. */
export function useShipment(id: number | null, manualRate: number | null = null) {
  return useQuery({
    queryKey: ['shipment', id, manualRate],
    queryFn: () => shipmentsApi.get(id as number, manualRate),
    staleTime: STALE_TIME,
    gcTime: CACHE_TIME,
    enabled: id != null && id > 0,
  });
}