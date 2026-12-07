"""The three roles (users.role) and what each one adds. Every role check goes through the
functions here, so changing what a role may do is an edit in this file.

- user: a regular engineer. Chats with the team (sector) personas, their own persona and the
  ones shared with them by name. Their uploads stay private unless an admin makes them public.
- executive: also sees every persona shared with everyone and makes
  the documents they uploaded public or private.
- admin: sees and changes everything, including roles and who can open which documents
  (routes/admin.py). Every change of access is written to the access log (access_log.py).

The database only allows these three (users_role_check), and new accounts are users.
"""

from typing import Literal

from app.models import Document, User

Role = Literal["admin", "executive", "user"]
ADMIN, EXECUTIVE, USER = "admin", "executive", "user"


def is_admin(user: User) -> bool:
    return user.role == ADMIN


# executives and admins see every persona shared with everyone, regular users only the team ones
def sees_every_shared_persona(user: User) -> bool:
    return user.role in (ADMIN, EXECUTIVE)


def can_create_personas(user: User) -> bool:
    # Other accounts build their single personal persona through their interviews.
    return is_admin(user)


# making a document public or private: admins for any document, executives for the ones they
# uploaded
def can_set_privacy(user: User, doc: Document) -> bool:
    return is_admin(user) or (user.role == EXECUTIVE and doc.uploaded_by == user.user_id)
