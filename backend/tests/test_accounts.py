"""Leaving the company (services/accounts.py): closing your own account, an admin closing or
reopening one, and what a closed account can still do (nothing) and keeps (everything)."""

import asyncio
import sys

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.scripts.make_admin import make_admin
from tests.conftest import TEST_URL
from tests.test_admin import log
from tests.test_chats import add_document, add_employee, user_id
from tests.test_documents import login

PASSWORD = "supersecret123"


def sign_in(client, email: str):
    return client.post("/api/auth/login", json={"email": email, "password": PASSWORD})


def test_leaving_signs_you_out_for_good_and_keeps_your_documents(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    admin = login(client, sql, "admin@example.com", role="admin")
    jane_id = user_id(sql, "jane@example.com")
    document = add_document(sql, add_employee(sql, "Jane"), jane_id)

    assert client.post("/api/users/me/leave", headers=jane).status_code == 204

    # the token she still has stops working, and she can't sign in again
    me = client.get("/api/users/me", headers=jane)
    assert (me.status_code, me.json()["detail"]) == (401, "This account is closed")
    closed = sign_in(client, "jane@example.com")
    assert closed.status_code == 403
    assert "left the company" in closed.json()["detail"]
    # a wrong password gets the usual answer, so nobody learns who left
    wrong = client.post(
        "/api/auth/login", json={"email": "jane@example.com", "password": "wrong-password"}
    )
    assert (wrong.status_code, wrong.json()["detail"]) == (401, "Incorrect email or password")

    # her documents stay, still hers, and the admin page shows her as gone
    assert sql("SELECT uploaded_by FROM documents WHERE id = :d", d=document).scalar_one() == (
        jane_id
    )
    listed = client.get("/api/admin/users?q=jane", headers=admin).json()["items"]
    assert listed[0]["left_at"] is not None
    assert log(client, admin) == [("account.closed", "Jane left the company")]


def test_the_last_admin_cant_leave(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")

    alone = client.post("/api/users/me/leave", headers=admin)
    assert alone.status_code == 409
    assert "only admin" in alone.json()["detail"]

    login(client, sql, "second@example.com", role="admin")
    assert client.post("/api/users/me/leave", headers=admin).status_code == 204


def test_an_admin_closes_and_reopens_an_account(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    login(client, sql, "bob@example.com")
    bob = user_id(sql, "bob@example.com")
    me = user_id(sql, "admin@example.com")

    closed = client.put(f"/api/admin/users/{bob}/account", headers=admin, json={"active": False})
    assert closed.status_code == 200
    assert closed.json()["left_at"] is not None
    assert sign_in(client, "bob@example.com").status_code == 403
    # closing it again changes nothing and logs nothing
    client.put(f"/api/admin/users/{bob}/account", headers=admin, json={"active": False})

    reopened = client.put(f"/api/admin/users/{bob}/account", headers=admin, json={"active": True})
    assert reopened.json()["left_at"] is None
    assert sign_in(client, "bob@example.com").status_code == 200

    # and they can't close the last admin
    last = client.put(f"/api/admin/users/{me}/account", headers=admin, json={"active": False})
    assert last.status_code == 409
    assert log(client, admin) == [
        ("account.closed", "Marked Bob as having left the company"),
        ("account.reopened", "Reopened Bob's account"),
    ]


def test_an_admin_who_left_doesnt_count_as_an_admin(client, sql) -> None:
    admin = login(client, sql, "admin@example.com", role="admin")
    other = login(client, sql, "other@example.com", role="admin")
    me = user_id(sql, "admin@example.com")
    assert client.post("/api/users/me/leave", headers=other).status_code == 204

    # the other admin can't sign in, so this one is the last
    stepped_down = client.put(f"/api/admin/users/{me}/role", headers=admin, json={"role": "user"})
    assert stepped_down.status_code == 409
    assert client.post("/api/users/me/leave", headers=admin).status_code == 409


def test_people_who_left_cant_be_picked_to_share_with(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    bob = login(client, sql, "bob.smith@example.com")
    login(client, sql, "bob.jones@example.com")
    client.post("/api/users/me/leave", headers=bob)

    found = client.get("/api/users/search?q=bob", headers=jane).json()
    assert [u["email"] for u in found] == ["bob.jones@example.com"]


def test_me_says_which_employee_profile_is_yours(client, sql) -> None:
    jane = login(client, sql, "jane@example.com")
    assert client.get("/api/users/me", headers=jane).json()["employee_id"] is None

    employee = add_employee(sql, "Jane")
    sql(
        "UPDATE employees SET user_id = :u WHERE id = :e",
        u=user_id(sql, "jane@example.com"),
        e=employee,
    )
    assert client.get("/api/users/me", headers=jane).json()["employee_id"] == employee


def test_the_command_reopens_an_admin_who_left(client, sql) -> None:
    login(client, sql, "first@example.com", role="admin")
    sql("UPDATE users SET left_at = now()")
    engine = create_async_engine(TEST_URL, poolclass=NullPool)
    sessions = async_sessionmaker(engine, autoflush=False, expire_on_commit=False)
    loop = {"loop_factory": asyncio.SelectorEventLoop} if sys.platform == "win32" else {}

    assert asyncio.run(make_admin("first@example.com", sessions), **loop) == (
        "first@example.com is an admin again"
    )
    assert sign_in(client, "first@example.com").status_code == 200
    assert sql("SELECT actor, action FROM access_log").one() == ("Command line", "account.reopened")
