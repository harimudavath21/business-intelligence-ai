from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from database.models import Business, BusinessEvent, SupplierOrder, User


router = APIRouter(prefix="/events", tags=["Business Events"])


class EventCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    event_type: str = Field(default="General", max_length=50)
    start_date: datetime
    end_date: datetime
    expected_impact: float = Field(default=0, ge=-100, le=500)
    description: str | None = Field(default=None, max_length=2000)


class EventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    business_id: int
    title: str
    event_type: str
    start_date: datetime
    end_date: datetime
    expected_impact: float
    description: str | None
    created_at: datetime


class SupplierOrderRequest(BaseModel):
    product_id: str = Field(min_length=1, max_length=100)
    quantity: float = Field(gt=0)
    order_date: datetime
    expected_arrival: datetime
    status: str = Field(default="Ordered", max_length=30)


def verify_business(
    business_id: int,
    current_user: User,
    db: Session,
) -> Business:
    business = db.query(Business).filter(
        Business.id == business_id,
        Business.owner_id == current_user.id,
    ).first()

    if not business:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Business not found or access denied.",
        )
    return business


@router.post("", response_model=EventResponse, status_code=status.HTTP_201_CREATED)
def create_event(
    request: EventCreateRequest,
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business(business_id, current_user, db)

    if request.end_date < request.start_date:
        raise HTTPException(
            status_code=400,
            detail="Event end date cannot be before start date.",
        )

    event = BusinessEvent(
        business_id=business_id,
        title=request.title.strip(),
        event_type=request.event_type.strip(),
        start_date=request.start_date,
        end_date=request.end_date,
        expected_impact=request.expected_impact,
        description=request.description.strip() if request.description else None,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event


@router.get("", response_model=list[EventResponse])
def list_events(
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business(business_id, current_user, db)
    return db.query(BusinessEvent).filter(
        BusinessEvent.business_id == business_id
    ).order_by(BusinessEvent.start_date).all()


@router.delete("/{event_id}")
def delete_event(
    event_id: int,
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business(business_id, current_user, db)
    event = db.query(BusinessEvent).filter(
        BusinessEvent.id == event_id,
        BusinessEvent.business_id == business_id,
    ).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found.")
    db.delete(event)
    db.commit()
    return {"message": "Event deleted.", "event_id": event_id}


@router.post("/orders")
def create_supplier_order(
    request: SupplierOrderRequest,
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business(business_id, current_user, db)
    if request.expected_arrival < request.order_date:
        raise HTTPException(
            status_code=400,
            detail="Expected arrival cannot be before order date.",
        )
    order = SupplierOrder(
        business_id=business_id,
        product_id=request.product_id.strip(),
        quantity=request.quantity,
        order_date=request.order_date,
        expected_arrival=request.expected_arrival,
        status=request.status.strip(),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return {
        "id": order.id,
        "business_id": order.business_id,
        "product_id": order.product_id,
        "quantity": order.quantity,
        "order_date": order.order_date,
        "expected_arrival": order.expected_arrival,
        "status": order.status,
    }


@router.get("/orders")
def list_supplier_orders(
    business_id: int = Query(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    verify_business(business_id, current_user, db)
    orders = db.query(SupplierOrder).filter(
        SupplierOrder.business_id == business_id,
        SupplierOrder.status != "Received",
    ).order_by(SupplierOrder.expected_arrival).all()
    return [
        {
            "id": order.id,
            "product_id": order.product_id,
            "quantity": order.quantity,
            "order_date": order.order_date,
            "expected_arrival": order.expected_arrival,
            "status": order.status,
        }
        for order in orders
    ]
