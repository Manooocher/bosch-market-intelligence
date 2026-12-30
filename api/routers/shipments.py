"""Shipments router — CRUD + finalize for the landed-cost module (Phase 7).

Units: market prices are Toman (also in the columns named *_price_rial), purchase prices
and costs are USD, rates are Toman per USDT or Toman per USD.
"""
import hashlib
import json
import logging
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from db.base import get_session
from db.models import Shipment, ShipmentItem, ShipmentCalculation, ShipmentCost, LatestPrice
from db.money import UsdtRate

from api.schemas.shipments import (
    ShipmentCreate, ShipmentUpdate, ShipmentDetailOut, ShipmentListRow,
    ShipmentCostOut, ItemResultOut, FinalizeRequest, RateOut, MAX_TOMAN_PER_USD,
)
from api.services import exchange_rate
from api.services.exchange_rate import describe, get_automatic_rate
from api.services.shipment_calculator import (
    calculate_shipment, ShipmentItemCalc, ShipmentCostCalc,
)

logger = logging.getLogger("api.routers.shipments")
router = APIRouter(prefix="/api/shipments", tags=["shipments"])

# Cost-type labels used by frontend (mirror the DB CHECK constraint).
COST_TYPES = ["shipping", "customs", "insurance", "warehouse", "handling", "other"]


METHOD = "landed_cost_allocated_by_value_v1"  # stored with each result: a change of the maths needs a new name


def _from_automatic(rate: UsdtRate) -> RateOut:
    return RateOut(rate_toman_per_usd=rate.toman_per_usdt, rate_toman_per_usdt=rate.toman_per_usdt,
                   rate_source=rate.source, rate_at=rate.fetched_at,
                   conversion_basis="assumed_1_usd_1_usdt", spread_toman_per_usd=0)


def _manual(toman_per_usd: int, entered_by: str | None = None) -> RateOut:
    return RateOut(rate_toman_per_usd=toman_per_usd, rate_source="manual", rate_at=exchange_rate.utc_now(),
                   rate_entered_by=entered_by, conversion_basis="stated_per_usd")


def _refusal(rate: UsdtRate | None, shown_toman_per_usdt: int | None = None) -> tuple[str, str] | None:
    """Why this automatic rate cannot finalize, as code and text, or None."""
    if rate is None:
        return "rate_missing", "There is no automatic exchange rate"
    if rate.is_stale(exchange_rate.utc_now()):
        return "rate_stale", "The automatic exchange rate is older than 24 hours"
    if shown_toman_per_usdt not in (None, rate.toman_per_usdt):
        return "rate_changed", (f"The automatic exchange rate is now {rate.toman_per_usdt}, "
                                f"not {shown_toman_per_usdt} Toman per USDT")


def _not_finalized(code: str, reason: str) -> HTTPException:
    """The page chooses its own text by the code."""
    return HTTPException(status_code=409,
                         detail={"code": code, "message": f"{reason}. The shipment was not finalized."})


async def get_market_prices(session: AsyncSession, skus: list[str]) -> dict:
    """min/median market prices (TOMAN) from latest_prices, matched by SKU, with their listing and fetch time."""
    if not skus:
        return {}
    stmt = select(LatestPrice).where(LatestPrice.sku.in_(skus)).order_by(
        LatestPrice.last_fetched_at.nulls_first(), LatestPrice.nabkade_product_id)
    result = await session.execute(stmt)
    prices: dict[str, dict] = {}
    for lp in result.scalars().all():
        # Of several rows the newest one with a price wins: a newer row without a price is skipped.
        if lp.sku and lp.min_price_rial and lp.median_price_rial:
            # *_price_rial columns store Toman
            prices[lp.sku] = {
                "min_toman": lp.min_price_rial,
                "median_toman": lp.median_price_rial,
                "listing_id": lp.torob_product_id,
                "fetched_at": lp.last_fetched_at,
            }
    return prices


def _item_to_calc(item: ShipmentItem) -> ShipmentItemCalc:
    return ShipmentItemCalc(
        item_id=item.id,
        title=item.title,
        sku=item.sku,
        quantity=item.quantity,
        unit_price_usd=Decimal(str(item.unit_purchase_price_usd)),
    )


def _cost_to_calc(cost: ShipmentCost) -> ShipmentCostCalc:
    return ShipmentCostCalc(
        cost_type=cost.cost_type,
        amount_usd=Decimal(str(cost.amount_usd)),
    )


def _calc_to_item_result(item: ShipmentItem, calc, market: dict | None) -> dict:
    """Merge persisted item fields with calculator outputs for response."""
    return {
        "id": item.id,
        "title": item.title,
        "sku": item.sku,
        "nabkade_product_id": item.nabkade_product_id,
        "torob_product_id": item.torob_product_id,
        "quantity": item.quantity,
        "unit_purchase_price_usd": Decimal(str(item.unit_purchase_price_usd)),
        "total_value_usd": Decimal(str(item.unit_purchase_price_usd)) * item.quantity,
        "allocated_cost_usd": getattr(calc, "allocated_cost_usd", None),
        "allocated_cost_per_unit_usd": getattr(calc, "allocated_cost_per_unit_usd", item.allocated_cost_usd),
        "landed_cost_usd": getattr(calc, "landed_cost_per_unit_usd", item.landed_cost_usd),
        "landed_cost_per_unit_toman": getattr(calc, "landed_cost_per_unit_toman", None),
        "market_min_toman": getattr(calc, "market_min_toman", None),
        "market_median_toman": getattr(calc, "market_median_toman", None),
        "market_fetched_at": market["fetched_at"] if market else None,
        "margin_vs_min_toman": getattr(calc, "margin_vs_min_toman", None),
        "gross_margin_at_market_min_pct": getattr(calc, "gross_margin_at_market_min_pct", None),
        "markup_at_market_min_pct": getattr(calc, "markup_at_market_min_pct", None),
        "margin_vs_min_pct": getattr(calc, "markup_at_market_min_pct", None),
        "margin_vs_median_toman": getattr(calc, "margin_vs_median_toman", None),
        "gross_margin_at_market_median_pct": getattr(calc, "gross_margin_at_market_median_pct", None),
        "markup_at_market_median_pct": getattr(calc, "markup_at_market_median_pct", None),
        "margin_vs_median_pct": getattr(calc, "markup_at_market_median_pct", None),
        "is_profitable": getattr(calc, "is_profitable", None),
    }


async def _lock_draft(session: AsyncSession, shipment_id: int) -> Shipment:
    """The shipment, if it is a draft. The row stays locked until the commit: a request that arrives
    during another edit or finalization waits, and then sees its result."""
    shipment = await session.get(Shipment, shipment_id, with_for_update=True)
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")
    if shipment.status == "finalized":
        raise HTTPException(status_code=400, detail="Shipment is finalized and read-only")
    return shipment


def _money_as_text(value, key=""):
    """For JSONB: Decimal, Toman and times as text, so that every reader gets exactly the stored digits."""
    if isinstance(value, dict):
        return {k: _money_as_text(v, k) for k, v in value.items()}
    if isinstance(value, list):
        return [_money_as_text(v) for v in value]
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")  # str() writes a small amount as 1E-7
    return str(value) if key.endswith("_toman") and value is not None else value


def _fingerprint(inputs: dict) -> str:
    """Differs as soon as an item, a cost, a market price with its time or the method is not the one the user saw."""
    return hashlib.sha256(json.dumps({"method": METHOD, **inputs}, sort_keys=True).encode()).hexdigest()


async def _calculate(session: AsyncSession, shipment_id: int, toman_per_usd: int | None,
                     invoice_only: bool = False) -> tuple[dict, dict]:
    """Inputs and result of a calculation, in the form in which they are stored."""
    items = (await session.scalars(
        select(ShipmentItem).where(ShipmentItem.shipment_id == shipment_id).order_by(ShipmentItem.id))).all()
    costs = (await session.scalars(
        select(ShipmentCost).where(ShipmentCost.shipment_id == shipment_id).order_by(ShipmentCost.id))).all()
    market = {} if invoice_only else await get_market_prices(session, [i.sku for i in items if i.sku])
    calc = calculate_shipment([_item_to_calc(i) for i in items], [_cost_to_calc(c) for c in costs],
                              toman_per_usd, market)
    calc_by_id = {} if invoice_only else {c.item_id: c for c in calc.items}
    inputs = {
        "items": [{"id": i.id, "title": i.title, "sku": i.sku, "quantity": i.quantity,
                   "unit_purchase_price_usd": Decimal(str(i.unit_purchase_price_usd)),
                   "market": market.get(i.sku)} for i in items],
        "costs": [{"id": c.id, "cost_type": c.cost_type, "description": c.description,
                   "amount_usd": Decimal(str(c.amount_usd))} for c in costs],
    }
    result = {
        "total_value_usd": calc.total_value_usd,
        "total_costs_usd": calc.total_costs_usd,
        "items": [_calc_to_item_result(i, calc_by_id.get(i.id), market.get(i.sku)) for i in items],
    }
    return _money_as_text(inputs), _money_as_text(result)


@router.post("", response_model=ShipmentDetailOut)
async def create_shipment(payload: ShipmentCreate, session: AsyncSession = Depends(get_session)):
    shipment = Shipment(name=payload.name, notes=payload.notes, status="draft")
    session.add(shipment)
    await session.flush()

    for it in payload.items:
        session.add(ShipmentItem(
            shipment_id=shipment.id,
            nabkade_product_id=it.nabkade_product_id,
            torob_product_id=it.torob_product_id,
            sku=it.sku,
            title=it.title,
            quantity=it.quantity,
            unit_purchase_price_usd=str(it.unit_purchase_price_usd),
        ))
    for c in payload.costs:
        session.add(ShipmentCost(
            shipment_id=shipment.id,
            cost_type=c.cost_type,
            description=c.description,
            amount_usd=str(c.amount_usd),
        ))
    await session.commit()
    await session.refresh(shipment)
    return await _build_detail(session, shipment.id)


@router.get("", response_model=list[ShipmentListRow])
async def list_shipments(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Shipment).order_by(Shipment.id.desc()))
    shipments = result.scalars().all()
    rows = []
    for s in shipments:
        items = await session.execute(
            select(ShipmentItem).where(ShipmentItem.shipment_id == s.id))
        item_list = items.scalars().all()
        total_value = sum((Decimal(str(i.unit_purchase_price_usd)) * i.quantity) for i in item_list)
        costs = await session.execute(
            select(ShipmentCost).where(ShipmentCost.shipment_id == s.id))
        total_costs = sum(Decimal(str(c.amount_usd)) for c in costs.scalars().all())
        rows.append(ShipmentListRow(
            id=s.id, name=s.name, status=s.status,
            created_at=s.created_at, finalized_at=s.finalized_at,
            item_count=len(item_list),
            total_value_usd=total_value,
            total_costs_usd=total_costs,
        ))
    return rows


async def _build_detail(session: AsyncSession, shipment_id: int,
                        manual_rate_toman_per_usd: int | None = None) -> ShipmentDetailOut:
    shipment = await session.get(Shipment, shipment_id)
    if not shipment:
        raise HTTPException(status_code=404, detail="Shipment not found")

    if shipment.status == "finalized":
        # Only what is stored: no rate, market price or catalog row is read here.
        stored = await session.scalar(
            select(ShipmentCalculation).where(ShipmentCalculation.shipment_id == shipment_id)
            .order_by(ShipmentCalculation.revision.desc()).limit(1))
        if stored:
            inputs, result, rate = stored.inputs, stored.result, RateOut.model_validate(stored)
            extra = {"result_status": "stored", "calculation_revision": stored.revision, "message": "finalized"}
        else:
            inputs, result = await _calculate(session, shipment_id, None, invoice_only=True)
            rate = None
            extra = {"result_status": "no_stored_result",
                     "message": "finalized before results were stored: there is no stored result"}
    else:
        automatic = await get_automatic_rate(session)
        message = "not finalized yet: preview at the rate shown"
        if manual_rate_toman_per_usd:
            rate = _manual(manual_rate_toman_per_usd)
        else:
            rate = automatic and _from_automatic(automatic)
            if refusal := _refusal(automatic):
                message = f"{refusal[1]}: finalizing needs a newer one or a manual rate"
        inputs, result = await _calculate(session, shipment_id, rate and rate.rate_toman_per_usd)
        extra = {"result_status": "preview", "automatic_rate": describe(automatic), "message": message,
                 "inputs_fingerprint": _fingerprint(inputs)}

    return ShipmentDetailOut(
        id=shipment.id,
        name=shipment.name,
        status=shipment.status,
        notes=shipment.notes,
        rate=rate,
        dollar_rate=rate.rate_toman_per_usd if rate else shipment.dollar_rate,
        created_at=shipment.created_at,
        finalized_at=shipment.finalized_at,
        costs=inputs["costs"],
        **result,
        **extra,
    )


@router.get("/{shipment_id}", response_model=ShipmentDetailOut)
async def get_shipment(
    shipment_id: int,
    manual_rate_toman_per_usd: int | None = Query(None, gt=0, le=MAX_TOMAN_PER_USD),
    session: AsyncSession = Depends(get_session),
):
    """A draft can be previewed at a manual rate; nothing is stored. A finalized shipment ignores it."""
    return await _build_detail(session, shipment_id, manual_rate_toman_per_usd)


@router.put("/{shipment_id}", response_model=ShipmentDetailOut)
async def update_shipment(shipment_id: int, payload: ShipmentUpdate, session: AsyncSession = Depends(get_session)):
    shipment = await _lock_draft(session, shipment_id)

    if payload.name is not None:
        shipment.name = payload.name
    if payload.notes is not None:
        shipment.notes = payload.notes

    if payload.items is not None:
        await session.execute(
            ShipmentItem.__table__.delete().where(ShipmentItem.shipment_id == shipment_id))
        for it in payload.items:
            session.add(ShipmentItem(
                shipment_id=shipment_id,
                nabkade_product_id=it.nabkade_product_id,
                torob_product_id=it.torob_product_id,
                sku=it.sku,
                title=it.title,
                quantity=it.quantity,
                unit_purchase_price_usd=str(it.unit_purchase_price_usd),
            ))
    if payload.costs is not None:
        await session.execute(
            ShipmentCost.__table__.delete().where(ShipmentCost.shipment_id == shipment_id))
        for c in payload.costs:
            session.add(ShipmentCost(
                shipment_id=shipment_id,
                cost_type=c.cost_type,
                description=c.description,
                amount_usd=str(c.amount_usd),
            ))

    await session.commit()
    return await _build_detail(session, shipment_id)


@router.delete("/{shipment_id}")
async def delete_shipment(shipment_id: int, session: AsyncSession = Depends(get_session)):
    shipment = await _lock_draft(session, shipment_id)
    await session.delete(shipment)
    await session.commit()
    return {"status": "deleted", "id": shipment_id}


@router.post("/{shipment_id}/finalize", response_model=ShipmentDetailOut)
async def finalize_shipment(shipment_id: int, body: FinalizeRequest, session: AsyncSession = Depends(get_session)):
    """Stores the result that the user saw, at the rate that the user chose, or refuses. The other kind of rate
    never replaces it."""
    if body.rate_source == "manual":
        shipment = await _lock_draft(session, shipment_id)
        rate = _manual(body.rate_toman_per_usd, body.entered_by)
    else:
        automatic = await get_automatic_rate(session)  # before the lock: this can wait for Tabdeal
        shipment = await _lock_draft(session, shipment_id)
        if refusal := _refusal(automatic, body.rate_toman_per_usdt):
            raise _not_finalized(*refusal)
        rate = _from_automatic(automatic)

    now = exchange_rate.utc_now()
    inputs, result = await _calculate(session, shipment_id, rate.rate_toman_per_usd)
    if _fingerprint(inputs) != body.inputs_fingerprint:
        raise _not_finalized("inputs_changed", "The items, costs or market prices are not the ones that were shown")
    if not Decimal(result["total_value_usd"]):  # costs are allocated by value: here they would be lost for good
        raise _not_finalized("no_purchase_value", "The shipment has no item with a purchase price")
    session.add(ShipmentCalculation(
        shipment_id=shipment_id, revision=1, method=METHOD, reason="finalized", **rate.model_dump(),
        inputs=inputs, result=result, calculated_at=now))
    for row in result["items"]:
        item = await session.get(ShipmentItem, row["id"])
        item.allocated_cost_usd = Decimal(row["allocated_cost_per_unit_usd"])
        item.landed_cost_usd = Decimal(row["landed_cost_usd"])
    shipment.status = "finalized"
    shipment.finalized_at = now
    shipment.dollar_rate = rate.rate_toman_per_usd
    await session.commit()
    return await _build_detail(session, shipment_id)
