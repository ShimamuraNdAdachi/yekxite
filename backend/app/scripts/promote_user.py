import sys

from sqlmodel import Session

from app.db.database import get_db_engine
from app.entity.persistent.user import Role
from app.service.user_service import UserService


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python -m app.scripts.promote_user <user_name> [role]")
        return 1

    user_name = sys.argv[1]
    role_str = sys.argv[2] if len(sys.argv) > 2 else Role.ADMIN.value

    try:
        role = Role(role_str)
    except ValueError:
        print(f"invalid role: {role_str!r}, available: {[r.value for r in Role]}")
        return 1

    engine = get_db_engine()
    with Session(engine) as session:
        user = UserService(session).get_user_by_user_name(user_name)
        if user is None:
            print(f"user not found: {user_name!r}")
            return 1
        UserService(session).update_user_role(user.id, role)
        print(f"promoted user {user_name!r} (id={user.id}) to role {role.value!r}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
