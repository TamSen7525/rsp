"""
HTTP-контроллер управления договорами аренды и бронированиями (internal/controller/contract_controller.py).
Реализует сценарии второй сущности (Т2): POST создание (201 + Location), GET чтение (200), POST отмена (200).
"""
from typing import List
from fastapi import APIRouter, Depends, Response, status
from internal.service import ContractService
from .dto import ContractCreateRequest, ContractResponse

router = APIRouter(prefix="/contracts", tags=["Contracts"])


def get_contract_service() -> ContractService:
    """Провайдер внедрения зависимости ContractService."""
    from cmd.app.main import app_state
    if app_state.contract_service is None:
        raise RuntimeError("ContractService не инициализирован")
    return app_state.contract_service


@router.post(
    "",
    response_model=ContractResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Оформление договора аренды / бронирование ячейки",
    description="Создает новый договор аренды. Возвращает код 201 и заголовок Location.",
)
async def create_contract(
    req: ContractCreateRequest,
    response: Response,
    service: ContractService = Depends(get_contract_service),
) -> ContractResponse:
    """Оформление договора аренды (Т2, П5)."""
    contract = await service.create(
        tenant_id=req.tenant_id,
        box_id=req.box_id,
        start_date=req.start_date,
        end_date=req.end_date,
    )
    response.status_code = status.HTTP_201_CREATED
    response.headers["Location"] = f"/api/v1/contracts/{contract.id}"
    return ContractResponse.from_domain(contract)


@router.get(
    "/{id}",
    response_model=ContractResponse,
    status_code=status.HTTP_200_OK,
    summary="Получение договора по ID",
    description="Возвращает параметры договора аренды по первичному ключу UUID.",
)
async def get_contract(
    id: str,
    service: ContractService = Depends(get_contract_service),
) -> ContractResponse:
    """Чтение договора по ID (Т2)."""
    contract = await service.get(id)
    return ContractResponse.from_domain(contract)


@router.get(
    "",
    response_model=List[ContractResponse],
    status_code=status.HTTP_200_OK,
    summary="Постраничный список договоров",
    description="Возвращает список договоров с пагинацией limit и offset.",
)
async def list_contracts(
    limit: int = 20,
    offset: int = 0,
    service: ContractService = Depends(get_contract_service),
) -> List[ContractResponse]:
    """Список договоров (Т2)."""
    contracts = await service.list(limit=limit, offset=offset)
    return [ContractResponse.from_domain(c) for c in contracts]


@router.post(
    "/{id}/cancel",
    response_model=ContractResponse,
    status_code=status.HTTP_200_OK,
    summary="Досрочное расторжение / отмена договора",
    description="Изменяет состояние договора на 'cancelled' и освобождает ячейку.",
)
async def cancel_contract(
    id: str,
    service: ContractService = Depends(get_contract_service),
) -> ContractResponse:
    """Операция изменения состояния договора (Т2, П8)."""
    cancelled = await service.cancel(id)
    return ContractResponse.from_domain(cancelled)
