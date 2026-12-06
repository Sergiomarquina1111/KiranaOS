from fastapi import APIRouter, Depends

from app.core.tenancy import ShopStore, get_shop_store
from app.models import ShopProfileIn

router = APIRouter(prefix="/shop", tags=["shop"])


@router.get("/profile")
def get_profile(store: ShopStore = Depends(get_shop_store)):
    return store.get_profile()


@router.put("/profile")
def update_profile(payload: ShopProfileIn, store: ShopStore = Depends(get_shop_store)):
    return store.update_profile(payload)
