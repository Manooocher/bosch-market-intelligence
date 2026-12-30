"""Pydantic schemas for the Shipment module (Phase 7)."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Optional, Union
from pydantic import BaseModel, ConfigDict, Field

MAX_TOMAN_PER_USD = 1_000_000_000  # a typing error above this does not reach the database


class ShipmentItemCreate(BaseModel):
    title: str = Field(min_length=1)
    sku: Optional[str] = None
    quantity: int = Field(ge=1)
    unit_purchase_price_usd: Decimal = Field(ge=0)
    nabkade_product_id: Optional[str] = None
    torob_product_id: Optional[str] = None


class ShipmentCostCreate(BaseModel):
    cost_type: Literal["shipping", "customs", "insurance", "warehouse", "handling", "other"]
    description: Optional[str] = None
    amount_usd: Decimal = Field(ge=0)


class ShipmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    notes: Optional[str] = None
    items: list[ShipmentItemCreate] = Field(min_length=1)
    costs: list[ShipmentCostCreate] = []


class ShipmentUpdate(BaseModel):
    name: Optional[str] = None
    notes: Optional[str] = None
    items: Optional[list[ShipmentItemCreate]] = None
    costs: Optional[list[ShipmentCostCreate]] = None


class FinalizeBase(BaseModel):
    """inputs_fingerprint is the one of the preview that the user saw; other inputs are refused."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    inputs_fingerprint: str = Field(min_length=64, max_length=64)


class FinalizeAutomatic(FinalizeBase):
    """rate_toman_per_usdt is the value that the user saw; another current value is refused."""
    rate_source: Literal["automatic"]
    rate_toman_per_usdt: int = Field(strict=True, gt=0)


class FinalizeManual(FinalizeBase):
    """entered_by is a typed name; nothing verifies it as long as there is no login."""
    rate_source: Literal["manual"]
    rate_toman_per_usd: int = Field(strict=True, gt=0, le=MAX_TOMAN_PER_USD)
    entered_by: str = Field(min_length=1, max_length=100)


FinalizeRequest = Annotated[Union[FinalizeAutomatic, FinalizeManual], Field(discriminator="rate_source")]


class RateOut(BaseModel):
    """The rate of one calculation; the fields are the columns of shipment_calculations."""
    model_config = ConfigDict(from_attributes=True)
    rate_toman_per_usd: int
    rate_toman_per_usdt: Optional[int] = None
    rate_source: Literal["tabdeal", "monitor", "manual"]
    rate_at: datetime
    rate_entered_by: Optional[str] = None
    conversion_basis: Literal["assumed_1_usd_1_usdt", "stated_per_usd"]
    spread_toman_per_usd: Optional[int] = None


class AutomaticRateOut(BaseModel):
    toman_per_usdt: int
    source: Literal["tabdeal", "monitor"]
    fetched_at: datetime
    age_seconds: int
    is_stale: bool


class ItemResultOut(BaseModel):
    id: int
    title: str
    sku: Optional[str]
    nabkade_product_id: Optional[str]
    torob_product_id: Optional[str]
    quantity: int
    unit_purchase_price_usd: Decimal
    total_value_usd: Decimal
    allocated_cost_usd: Optional[Decimal] = None
    allocated_cost_per_unit_usd: Optional[Decimal] = None
    landed_cost_usd: Optional[Decimal] = None
    landed_cost_per_unit_toman: Optional[int] = None
    # Two scenarios: a sale at market minimum and at market median
    market_min_toman: Optional[int] = None
    market_median_toman: Optional[int] = None
    market_fetched_at: Optional[datetime] = None
    margin_vs_min_toman: Optional[int] = None
    gross_margin_at_market_min_pct: Optional[Decimal] = None
    markup_at_market_min_pct: Optional[Decimal] = None
    margin_vs_median_toman: Optional[int] = None
    gross_margin_at_market_median_pct: Optional[Decimal] = None
    markup_at_market_median_pct: Optional[Decimal] = None
    margin_vs_min_pct: Optional[Decimal] = None  # deprecated: markup_at_market_min_pct
    margin_vs_median_pct: Optional[Decimal] = None  # deprecated: markup_at_market_median_pct
    is_profitable: Optional[bool] = None


class ShipmentCostOut(BaseModel):
    id: int
    cost_type: str
    description: Optional[str]
    amount_usd: Decimal


class ShipmentListRow(BaseModel):
    id: int
    name: str
    status: str
    created_at: Optional[datetime]
    finalized_at: Optional[datetime]
    item_count: int = 0
    total_value_usd: Decimal = Decimal("0")
    total_costs_usd: Decimal = Decimal("0")


class ShipmentDetailOut(BaseModel):
    id: int
    name: str
    status: str
    notes: Optional[str]
    result_status: Literal["preview", "stored", "no_stored_result"]
    calculation_revision: Optional[int] = None
    rate: Optional[RateOut] = None
    automatic_rate: Optional[AutomaticRateOut] = None  # drafts only
    inputs_fingerprint: Optional[str] = None  # drafts only: finalizing sends it back
    dollar_rate: Optional[int]  # deprecated: rate.rate_toman_per_usd
    created_at: Optional[datetime]
    finalized_at: Optional[datetime]
    total_value_usd: Decimal
    total_costs_usd: Decimal
    items: list[ItemResultOut]
    costs: list[ShipmentCostOut]
    message: Optional[str] = None
