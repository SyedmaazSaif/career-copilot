"""GCC job-portal directory endpoint."""
from fastapi import APIRouter

from ..portals import portal_list

router = APIRouter(prefix="/api/portals", tags=["portals"])


@router.get("")
def get_portals() -> list[dict]:
    return portal_list()
