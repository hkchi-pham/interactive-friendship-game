"""
Make an existing account an admin. Run from the project's main folder:
 
    python -m server.make_admin YOUR_USERNAME
    python -m server.make_admin YOUR_USERNAME --remove
"""
import argparse
 
from server import models
from server.database import Base, SessionLocal, db_engine
 
 
def set_admin(db, username: str, remove: bool = False) -> str:
    username = username.strip().lower()
    user = db.query(models.User).filter_by(username=username).first()
    if not user:
        return ("No account called '%s'. Register it first, and run this from the "
                "folder that holds playtest.db." % username)
    row = db.get(models.Admin, user.id)
    if remove and row:
        db.delete(row)
    elif not remove and not row:
        db.add(models.Admin(user_id=user.id))
    db.commit()
    return "'%s' is %s an admin." % (username, "no longer" if remove else "now")
 
 
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Make an existing account an admin.")
    parser.add_argument("username")
    parser.add_argument("--remove", action="store_true", help="take admin away instead")
    args = parser.parse_args()
    Base.metadata.create_all(bind=db_engine)
    with SessionLocal() as session:
        print(set_admin(session, args.username, args.remove))
 