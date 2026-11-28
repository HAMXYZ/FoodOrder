"""US6.3: sale state only; no interactions or learning writes."""
from uuid import UUID
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
import models

class AvailabilityInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_available: StrictBool

async def set_availability(db, dish_id: UUID, value: bool):
    try:
        dish = await db.scalar(select(models.Dish).where(models.Dish.id == dish_id).with_for_update())
        if dish is None:
            raise HTTPException(404, "Không tìm thấy món ăn.")
        dish.is_available = value
        await db.commit()
        return {"id": str(dish_id), "is_available": value}
    except HTTPException:
        await db.rollback()
        raise
    except SQLAlchemyError:
        await db.rollback()
        raise HTTPException(503, "Chưa xác nhận được trạng thái món. Hãy tải lại danh sách.") from None
