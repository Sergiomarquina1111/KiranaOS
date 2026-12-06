from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.tenancy import ShopStore, get_shop_store
from app.services.voice.router import route_voice_parse

router = APIRouter(prefix="/voice", tags=["voice"])


class VoiceParseIn(BaseModel):
    utterance: str = Field(min_length=1)
    mode: Literal["cascade", "tier1_only", "llm_only"] = "cascade"
    threshold: float | None = Field(default=None, ge=0.0, le=1.0)


@router.post("/parse")
def parse_voice(payload: VoiceParseIn, store: ShopStore = Depends(get_shop_store)):
    products = store.list_products()
    customers = store.list_customers()
    return route_voice_parse(
        utterance=payload.utterance,
        products=products,
        customers=customers,
        mode=payload.mode,
        threshold=payload.threshold,
    )
