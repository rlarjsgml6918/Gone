"""폰 등 다른 기기에서 이 앱에 들어올 때 쓰는 비밀번호를 설정한다.

실행:  venv\\Scripts\\python set_password.py      (또는 '비밀번호 설정.bat'을 더블클릭)

- 비밀번호는 입력할 때 화면에 보이지 않고, .env에는 되돌릴 수 없는 해시 값만 저장한다.
- 다시 실행하면 비밀번호가 바뀌고, 이미 로그인해 둔 모든 기기는 로그아웃된다.
- 이 PC에서 직접 쓸 때는 비밀번호 없이 지금처럼 쓴다.
"""
import getpass
import os
import sys

import security

ENV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")


def upsert_env(text: str, values: dict, newline: str = "\n") -> str:
    """.env 내용에서 지정한 키만 바꾸고(없으면 맨 아래에 추가), 다른 줄은 그대로 둔다"""
    lines = text.split(newline) if text else []
    for key, value in values.items():
        line = f"{key}={value}"
        for i, existing in enumerate(lines):
            if existing.split("=", 1)[0].strip() == key:
                lines[i] = line
                break
        else:
            if lines and lines[-1] == "":
                lines.insert(len(lines) - 1, line)
            else:
                lines.append(line)
    out = newline.join(lines)
    return out if out.endswith(newline) else out + newline


def main() -> int:
    print("다른 기기(폰 등)에서 접속할 때 쓸 비밀번호를 정해요. (입력해도 화면에 보이지 않아요)")
    pw = getpass.getpass("새 비밀번호 (8자 이상): ")
    problem = security.password_problem(pw)
    if problem:
        print(f"❌ {problem}")
        return 1
    if pw != getpass.getpass("한 번 더 입력: "):
        print("❌ 두 번 입력한 비밀번호가 달라요. 다시 실행해 주세요.")
        return 1

    raw = open(ENV_PATH, "rb").read().decode("utf-8") if os.path.exists(ENV_PATH) else ""
    newline = "\r\n" if "\r\n" in raw else "\n"
    new = upsert_env(raw, {"APP_PASSWORD_HASH": security.hash_password(pw), "APP_SESSION_SECRET": security.new_secret()}, newline)
    with open(ENV_PATH, "wb") as f:
        f.write(new.encode("utf-8"))
    print("✅ 비밀번호를 저장했어요. 서버가 켜져 있으면 곧바로 적용되고, 이미 로그인한 기기는 모두 로그아웃돼요.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
