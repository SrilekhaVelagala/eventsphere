from pydantic import BaseModel
from typing import Optional, List, Any


# --- VENUE SCHEMAS ---
class VenueBase(BaseModel):
    name: str
    location: str
    capacity: int
    cost_per_day: Optional[float] = None
    availability: str = "Available"
    description: Optional[str] = None


class VenueCreate(VenueBase):
    pass


class VenueUpdate(VenueBase):
    pass


class VenueResponse(VenueBase):
    id: int

    class Config:
        from_attributes = True


# --- RESOURCE SCHEMAS ---
class ResourceBase(BaseModel):
    name: str
    type: str
    total_quantity: int
    available_quantity: int
    status: str = "Available"
    description: Optional[str] = None


class ResourceCreate(BaseModel):
    name: str
    type: str
    total_quantity: int
    description: Optional[str] = None


class ResourceUpdate(BaseModel):
    name: str
    type: str
    total_quantity: int
    available_quantity: int
    status: str
    description: Optional[str] = None


class ResourceResponse(ResourceBase):
    id: int

    class Config:
        from_attributes = True


# --- ALLOCATION SCHEMAS ---
class AllocationCreate(BaseModel):
    event_id: int
    resource_id: int
    quantity: int


class ResourceCheckRequest(BaseModel):
    event_id: int
    resource_id: int
    quantity: int


class AllocationResponse(BaseModel):
    id: int
    event_id: int
    resource_id: int
    quantity_allocated: int
    event_name: Optional[str] = None
    resource_name: Optional[str] = None

    class Config:
        from_attributes = True


# --- EVENT SCHEMAS ---
class EventBase(BaseModel):
    name: str
    type: str
    date: str
    start_time: str = "09:00"
    end_time: str = "17:00"
    expected_attendees: int
    budget: Optional[float] = None
    status: str = "Planned"
    description: Optional[str] = None
    venue_id: Optional[int] = None


class EventCreate(EventBase):
    pass


class EventUpdate(EventBase):
    pass


class EventResponse(EventBase):
    id: int
    venue: Optional[VenueResponse] = None

    class Config:
        from_attributes = True


class ConflictCheckRequest(BaseModel):
    venue_id: int
    date: str
    start_time: str
    end_time: str
    exclude_event_id: Optional[int] = None


# --- USER & AUTH SCHEMAS ---
class LoginRequest(BaseModel):
    username: str
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class UserCreate(BaseModel):
    name: str
    username: str
    email: Optional[str] = None
    role: str
    password: Optional[str] = None
    vendor_id: Optional[int] = None


class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    role: Optional[str] = None
    vendor_id: Optional[int] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None


class UserRegister(BaseModel):
    name: str
    email: str
    username: str
    password: str
    role: Optional[str] = None


class UserResponse(BaseModel):
    id: int
    username: str
    name: str
    role: str
    email: Optional[str] = None
    vendor_id: Optional[int] = None
    vendor_name: Optional[str] = None
    is_active: bool = True
    must_change_password: bool = False
    created_at: Optional[str] = None
    token: Optional[str] = None

    class Config:
        from_attributes = True


# --- ATTENDEE & REGISTRATION SCHEMAS ---
class AttendeeRegister(BaseModel):
    full_name: str
    email: str
    phone: str
    category: str = "General"
    event_id: int


class AttendeeUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    category: Optional[str] = None
    event_id: Optional[int] = None


class AttendeeResponse(BaseModel):
    id: int
    full_name: str
    email: str
    phone: str
    category: str
    event_id: int
    ticket_id: str
    status: str
    registered_at: str
    cancelled_at: Optional[str] = None
    event_name: Optional[str] = None
    event_date: Optional[str] = None
    event_time: Optional[str] = None
    event_venue: Optional[str] = None
    is_checked_in: Optional[bool] = False
    checked_in_at: Optional[str] = None
    attendance_status: Optional[str] = None
    check_in: Optional[Any] = None

    class Config:
        from_attributes = True


# --- CHECK-IN SCHEMAS ---
class CheckInRequest(BaseModel):
    ticket_id: str


# --- VENDOR SCHEMAS ---
class VendorCreate(BaseModel):
    company_name: str
    contact_person: str
    email: str
    phone: str
    service_category: str
    address: Optional[str] = None
    status: str = "Pending"
    contract_id: Optional[str] = None
    contract_status: str = "None"
    contract_start: Optional[str] = None
    contract_end: Optional[str] = None
    payment_terms: Optional[str] = None
    contract_terms: Optional[str] = None
    renewal_terms: Optional[str] = None


class VendorUpdate(BaseModel):
    company_name: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    service_category: Optional[str] = None
    address: Optional[str] = None
    status: Optional[str] = None
    contract_id: Optional[str] = None
    contract_status: Optional[str] = None
    contract_start: Optional[str] = None
    contract_end: Optional[str] = None
    payment_terms: Optional[str] = None
    contract_terms: Optional[str] = None
    renewal_terms: Optional[str] = None


class VendorResponse(BaseModel):
    id: int
    company_name: str
    contact_person: str
    email: str
    phone: str
    service_category: str
    address: Optional[str] = None
    status: str
    contract_id: Optional[str] = None
    contract_status: str
    contract_start: Optional[str] = None
    contract_end: Optional[str] = None
    payment_terms: Optional[str] = None
    contract_terms: Optional[str] = None
    renewal_terms: Optional[str] = None
    expiring_soon: Optional[bool] = False
    assignments_count: Optional[int] = 0

    class Config:
        from_attributes = True


class VendorAssignRequest(BaseModel):
    event_id: int
    vendor_id: int
    notes: Optional[str] = None


class AssignmentStatusUpdate(BaseModel):
    service_status: str


class AssignmentResponse(BaseModel):
    id: int
    event_id: int
    vendor_id: int
    assigned_date: str
    service_status: str
    notes: Optional[str] = None
    event_name: Optional[str] = None
    company_name: Optional[str] = None
    vendor_name: Optional[str] = None
    date: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    venue: Optional[str] = None

    class Config:
        from_attributes = True


# --- NOTIFICATION SCHEMAS ---
class NotificationResponse(BaseModel):
    id: int
    vendor_id: Optional[int] = None
    event_id: Optional[int] = None
    type: str
    message: str
    created_at: str
    is_read: bool

    class Config:
        from_attributes = True


# --- MILESTONE 3: BUDGET, EXPENSE & SPONSOR SCHEMAS ---

class BudgetUpdateRequest(BaseModel):
    total_budget: Any
    notes: Optional[str] = None


class ExpenseCreateRequest(BaseModel):
    event_id: int
    category: str
    description: str
    amount: Any
    expense_date: Optional[str] = None
    vendor_id: Optional[int] = None


class ExpenseUpdateRequest(BaseModel):
    category: Optional[str] = None
    description: Optional[str] = None
    amount: Optional[Any] = None
    expense_date: Optional[str] = None


class ExpenseApproveRequest(BaseModel):
    note: Optional[str] = None
    decision_note: Optional[str] = None


class ExpenseRejectRequest(BaseModel):
    reason: Optional[str] = None
    decision_note: Optional[str] = None


class SponsorCreateRequest(BaseModel):
    event_id: int
    name: str
    amount: Any
    category: str
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    payment_status: Optional[str] = "Pledged"


class SponsorUpdateRequest(BaseModel):
    name: Optional[str] = None
    amount: Optional[Any] = None
    category: Optional[str] = None
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    payment_status: Optional[str] = None
