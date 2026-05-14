import os

files = [
    "src/core/auth.py",
    "src/api/auth_router.py",
    "src/database/models/auth_db_model.py",
    "init_db.py"
]

for f in files:
    try:
        if os.path.exists(f):
            os.remove(f)
            print(f"Deleted: {f}")
    except Exception as e:
        print(f"Error deleting {f}: {e}")
