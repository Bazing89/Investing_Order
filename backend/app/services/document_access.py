"""Fail-closed document access; employee/project query filters never grant access."""

from sqlalchemy import ColumnElement, exists, or_, select, true

from app.models import Document, DocumentAccess, Employee, User
from app.services.roles import is_admin


# who can read a document, used by the documents and chat routes and by search
# admins see everything, everyone else sees public files, files on their own employee profile,
# files they uploaded, and files someone granted them
def visible_to(user: User) -> ColumnElement[bool]:
    if is_admin(user):
        return true()
    own_profile = select(Employee.id).where(Employee.user_id == user.user_id)
    granted = exists().where(
        DocumentAccess.document_id == Document.id, DocumentAccess.user_id == user.user_id
    )
    return or_(
        Document.confidentiality == "public",
        Document.uploaded_by == user.user_id,
        Document.employee_id.in_(own_profile),
        granted,
    )
