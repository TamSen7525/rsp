"""
HTTP-контроллер управления складскими боксами (internal/controller/box_controller.py).
Реализует полный CRUD (Т1): POST (201 + Location), GET (200), GET список (200), PUT (200), DELETE (204).
"""
from typing import List
from fastapi import APIRouter, Depends, Response, status
from internal.service import BoxService
from .dto import BoxCreateRequest, BoxUpdateRequest, BoxResponse

router = APIRouter(prefix="/boxes", tags=["Storage Boxes"])


def get_box_service() -> BoxService:
    """Провайдер внедрения зависимости BoxService."""
    from cmd.app.main import app_state
    if app_state.box_service is None:
        raise RuntimeError("BoxService не инициализирован")
    return app_state.box_service


@router.post(
    "",
    response_model=BoxResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Создание складского бокса",
    description="Добавляет новый бокс на склад. Возвращает код 201 и заголовок Location.",
)
async def create_box(
    req: BoxCreateRequest,
    response: Response,
    service: BoxService = Depends(get_box_service),
) -> BoxResponse:
    """Создание бокса (Т1, П1)."""
    box = await service.create(
        warehouse_id=req.warehouse_id,
        box_number=req.box_number,
        volume_cbm=req.volume_cbm,
        floor=req.floor,
        monthly_rate=req.monthly_rate,
        status=req.status,
    )
    response.status_code = status.HTTP_201_CREATED
    response.headers["Location"] = f"/api/v1/boxes/{box.id}"
    return BoxResponse.from_domain(box)


@router.get(
    "/{id}",
    response_model=BoxResponse,
    status_code=status.HTTP_200_OK,
    summary="Получение бокса по ID",
    description="Возвращает параметры бокса по первичному ключу UUID.",
)
async def get_box(
    id: str,
    service: BoxService = Depends(get_box_service),
) -> BoxResponse:
    """Чтение бокса по ID (Т1, П4)."""
    box = await service.get(id)
    return BoxResponse.from_domain(box)


@router.get(
    "",
    response_model=List[BoxResponse],
    status_code=status.HTTP_200_OK,
    summary="Постраничный список боксов",
    description="Возвращает список боксов с пагинацией limit и offset.",
)
async def list_boxes(
    limit: int = 20,
    offset: int = 0,
    service: BoxService = Depends(get_box_service),
) -> List[BoxResponse]:
    """Список боксов с пагинацией (Т1, П2)."""
    boxes = await service.list(limit=limit, offset=offset)
    return [BoxResponse.from_domain(b) for b in boxes]


@router.put(
    "/{id}",
    response_model=BoxResponse,
    status_code=status.HTTP_200_OK,
    summary="Полное изменение бокса",
    description="Обновляет параметры существующего бокса (PUT).",
)
async def update_box(
    id: str,
    req: BoxUpdateRequest,
    service: BoxService = Depends(get_box_service),
) -> BoxResponse:
    """Изменение бокса (Т1, П3)."""
    updated = await service.update(
        box_id=id,
        box_number=req.box_number,
        volume_cbm=req.volume_cbm,
        floor=req.floor,
        monthly_rate=req.monthly_rate,
        status=req.status,
    )
    return BoxResponse.from_domain(updated)


@router.delete(
    "/{id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Удаление бокса",
    description="Удаляет бокс по ID. Возвращает статус 204 No Content без тела ответа.",
)
async def delete_box(
    id: str,
    service: BoxService = Depends(get_box_service),
) -> Response:
    """Удаление бокса (Т1, П9)."""
    await service.delete(id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
