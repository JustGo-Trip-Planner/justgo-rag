from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator

class FamilyInput(BaseModel):
    adult: int = 0
    kid: int = 0
    elderly: int = 0

class GeneratePlanRequest(BaseModel):
    province: str
    start_date: str
    end_date: str
    group_type: Optional[str] = None
    friend_count: Optional[int] = None
    family: Optional[FamilyInput] = None
    interests: List[str] = Field(default_factory=list)
    activities: List[str] = Field(default_factory=list)
    budget_type: Optional[str] = None
    budget_amount: Optional[float] = None
    num_plans: int = 1
    plan_name: Optional[str] = None

    @field_validator("province")
    @classmethod
    def validate_province(cls, v: str) -> str:
        v = (v or "").strip()
        if not v:
            raise ValueError("province is required")
        return v

    @field_validator("num_plans")
    @classmethod
    def clamp_num_plans(cls, v: int) -> int:
        if v is None:
            return 1
        return max(1, min(3, int(v)))

    def to_user_input(self, start_date_obj, end_date_obj) -> Dict[str, Any]:
        return {
            "start_date": start_date_obj,
            "end_date": end_date_obj,
            "group_type": self.group_type,
            "friend_count": self.friend_count,
            "family": self.family.model_dump() if self.family else None,
            "interests": self.interests,
            "activities": self.activities,
            "budget_type": self.budget_type,
            "budget_amount": self.budget_amount,
            "num_plans": self.num_plans,
            "plan_name": self.plan_name,
            "preferred_province": self.province,
        }