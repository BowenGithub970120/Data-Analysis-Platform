"""Application layer"""

from .commands import (
    CreateCategoryCommand,
    CreateContactCommand,
    CreateCustomerCommand,
    DeleteCategoryCommand,
    DeleteContactCommand,
    DeleteCustomerCommand,
    DisableCustomerCommand,
    EnableCustomerCommand,
    SetPrimaryContactCommand,
    UpdateCategoryCommand,
    UpdateContactCommand,
    UpdateCustomerCommand,
)
from .queries import (
    GetCategoryByIdQuery,
    GetContactByIdQuery,
    GetCustomerByIdQuery,
    GetCustomersByCategoryQuery,
    ListCategoriesQuery,
    ListContactsQuery,
    ListCustomersQuery,
)

__all__ = [
    "CreateCustomerCommand",
    "UpdateCustomerCommand",
    "DeleteCustomerCommand",
    "EnableCustomerCommand",
    "DisableCustomerCommand",
    "CreateContactCommand",
    "UpdateContactCommand",
    "DeleteContactCommand",
    "SetPrimaryContactCommand",
    "CreateCategoryCommand",
    "UpdateCategoryCommand",
    "DeleteCategoryCommand",
    "ListCustomersQuery",
    "GetCustomerByIdQuery",
    "GetCustomersByCategoryQuery",
    "ListContactsQuery",
    "GetContactByIdQuery",
    "GetContactsByCustomerQuery",
    "ListCategoriesQuery",
    "GetCategoryByIdQuery",
]
