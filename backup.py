import os
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

from psycopg.conninfo import conninfo_to_dict

from catalog import URL


def binary(name):
    path = shutil.which(name)
    if path:
        return path
    folders = Path("C:/Program Files/PostgreSQL").glob("*/bin")
    for folder in sorted(folders, reverse=True):
        candidate = folder / (name + ".exe")
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError(f"Добавьте {name} в PATH")


if __name__ == "__main__":
    options = conninfo_to_dict(URL)
    env = os.environ.copy()
    for key in ("host", "port", "user", "password", "sslmode"):
        if key in options:
            env["PG" + key.upper()] = options[key]
    target = Path("backups") / datetime.now().strftime(
        "catalog-%Y%m%d-%H%M%S-%f.backup"
    )
    target.parent.mkdir(exist_ok=True)
    subprocess.run(
        [binary("pg_dump"), "-Fc", "-f", target, "-d", options["dbname"]],
        env=env,
        check=True,
    )
    subprocess.run(
        [binary("pg_restore"), "--list", target], stdout=subprocess.DEVNULL, check=True
    )
    print(target)
