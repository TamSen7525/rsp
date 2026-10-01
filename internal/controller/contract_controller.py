"""
HTTP-контроллер управления договорами аренды и бронированиями (internal/controller/contract_controller.py).
Реализует сценарии второй сущности (Т2) с валидацией пути (UUID) и параметров запроса (B3).
"""
from typing import List
from uuid import UUID
from fastapi import APIRouter, Depends, Path, Query, Response, status
from internal.service import ContractService, JwtClaims
from .dto import ContractCreateRequest, ContractResponse
from .middleware import get_current_user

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
    current_user: JwtClaims = Depends(get_current_user),
) -> ContractResponse:
    """Оформление договора аренды с проверкой DTO, связей дат и прав (Т2, B1, B2, А7, П5)."""
    contract = await service.create(
        tenant_id=str(req.tenant_id),
        box_id=str(req.box_id),
        start_date=req.start_date,
        end_date=req.end_date,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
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
    id: UUID = Path(..., description="UUID идентификатор договора"),
    service: ContractService = Depends(get_contract_service),
    current_user: JwtClaims = Depends(get_current_user),
) -> ContractResponse:
    """Чтение договора по ID с проверкой формата UUID и владения (Т2, B3, А7)."""
    contract = await service.get(
        str(id),
        actor_id=current_user.user_id,
        actor_role=current_user.role,
    )
    return ContractResponse.from_domain(contract)


@router.get(
    "",
    response_model=List[ContractResponse],
    status_code=status.HTTP_200_OK,
    summary="Постраничный список договоров",
    description="Возвращает список договоров с валидируемой пагинацией limit и offset.",
)
async def list_contracts(
    limit: int = Query(default=20, ge=1, le=100, description="Лимит записей (1-100)"),
    offset: int = Query(default=0, ge=0, description="Смещение (>= 0)"),
    service: ContractService = Depends(get_contract_service),
    current_user: JwtClaims = Depends(get_current_user),
) -> List[ContractResponse]:
    """Список договоров с пагинацией и фильтрацией по владельцу (Т2, B3, А7)."""
    contracts = await service.list(
        limit=limit,
        offset=offset,
        actor_id=current_user.user_id,
        actor_role=current_user.role,
    )
    return [ContractResponse.from_domain(c) for c in contracts]


@router.post(
    "/{id}/cancel",
    response_model=ContractResponse,
    status_code=status.HTTP_200_OK,
    summary="Досрочное расторжение / отмена договора",
    description="Изменяет состояние договора на 'cancelled' и освобождает ячейку.",
)
async def cancel_contract(
    id: UUID = Path(..., description="UUID идентификатор договора"),
    service: ContractService = Depends(get_contract_service),
    current_user: JwtClaims = Depends(get_current_user),
) -> ContractResponse:
    """Операция изменения состояния договора с проверкой владения (Т2, А7, П8)."""
    cancelled = await service.cancel(
        str(id),
        actor_id=current_user.user_id,
        actor_role=current_user.role,
    )
    return ContractResponse.from_domain(cancelled)
