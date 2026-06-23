"""CRM 客户管理上下文 - API Schemas"""

from pydantic import BaseModel, Field

# ── 客户 Schemas ──────────────────────────────────────────────────────


class CustomerCreate(BaseModel):
    """创建客户请求"""

    name: str = Field(..., description="客户名称")
    email: str | None = Field(default=None, description="客户邮箱")
    phone: str | None = Field(default=None, description="客户电话")
    company: str | None = Field(default=None, description="公司名称")
    categoryId: int | None = Field(default=None, description="客户分类ID")
    category_id: int | None = Field(default=None, description="客户分类ID（蛇形命名）")
    status: str | None = Field(default="active", description="状态（active/inactive）")
    notes: str | None = Field(default=None, description="备注")


class CustomerUpdate(BaseModel):
    """更新客户请求"""

    name: str | None = Field(default=None, description="客户名称")
    email: str | None = Field(default=None, description="客户邮箱")
    phone: str | None = Field(default=None, description="客户电话")
    company: str | None = Field(default=None, description="公司名称")
    categoryId: int | None = Field(default=None, description="客户分类ID")
    category_id: int | None = Field(default=None, description="客户分类ID（蛇形命名）")
    status: str | None = Field(default=None, description="状态（active/inactive）")
    notes: str | None = Field(default=None, description="备注")


class CustomerResponse(BaseModel):
    """客户响应"""

    id: int
    name: str
    email: str
    phone: str
    company: str
    categoryId: int | None = None
    status: str
    notes: str
    createdAt: str
    updatedAt: str


class CustomerListResponse(BaseModel):
    """客户列表响应"""

    data: list[CustomerResponse]
    total: int
    success: bool = True


# ── 联系人 Schemas ───────────────────────────────────────────────────


class ContactCreate(BaseModel):
    """创建联系人请求"""

    customerId: int = Field(..., description="客户ID")
    customer_id: int | None = Field(default=None, description="客户ID（蛇形命名）")
    name: str = Field(..., description="联系人姓名")
    position: str | None = Field(default=None, description="职位")
    email: str | None = Field(default=None, description="邮箱")
    phone: str | None = Field(default=None, description="电话")
    isPrimary: bool | None = Field(default=False, description="是否主要联系人")
    is_primary: bool | None = Field(default=None, description="是否主要联系人（蛇形命名）")


class ContactUpdate(BaseModel):
    """更新联系人请求"""

    name: str | None = Field(default=None, description="联系人姓名")
    position: str | None = Field(default=None, description="职位")
    email: str | None = Field(default=None, description="邮箱")
    phone: str | None = Field(default=None, description="电话")
    isPrimary: bool | None = Field(default=None, description="是否主要联系人")
    is_primary: bool | None = Field(default=None, description="是否主要联系人（蛇形命名）")


class ContactResponse(BaseModel):
    """联系人响应"""

    id: int
    customerId: int
    name: str
    position: str
    email: str
    phone: str
    isPrimary: bool
    createdAt: str
    updatedAt: str


class ContactListResponse(BaseModel):
    """联系人列表响应"""

    data: list[ContactResponse]
    total: int
    success: bool = True


# ── 客户分类 Schemas ─────────────────────────────────────────────────


class CategoryCreate(BaseModel):
    """创建客户分类请求"""

    name: str = Field(..., description="分类名称")
    description: str | None = Field(default=None, description="分类描述")
    color: str | None = Field(default="#000000", description="分类颜色")


class CategoryUpdate(BaseModel):
    """更新客户分类请求"""

    name: str | None = Field(default=None, description="分类名称")
    description: str | None = Field(default=None, description="分类描述")
    color: str | None = Field(default=None, description="分类颜色")


class CategoryResponse(BaseModel):
    """客户分类响应"""

    id: int
    name: str
    description: str
    color: str
    createdAt: str
    updatedAt: str


class CategoryListResponse(BaseModel):
    """客户分类列表响应"""

    data: list[CategoryResponse]
    total: int
    success: bool = True
