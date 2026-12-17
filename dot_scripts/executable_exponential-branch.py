#!/usr/bin/env python3
"""exponential-branch.py <issue link or id> | --signin

Prints the git branch name for an Exponential issue. Takes a link as the browser shows it,
  https://labs.remote.com/lab-apps/exponential/issues?id=25581b98-6b9d-4c95-bd53-9932a4381b66
or the bare id= value (a uuid, or an identifier such as PAY-123 or EXPO-P181), and asks
Exponential's get_issue for the issue.

The name is the issue's gitBranchName, the name Linear gave it. An issue made in Exponential
itself has none, so the name is then built the way Linear builds one: the identifier and the
title, lowercased, with each run of other characters made a hyphen, and cut back to a hyphen
at 70 characters.

Sign-in is the goal-to-mergeable skill's exponential_auth.py (from employ_workspace, or
EXPONENTIAL_AUTH_DIR), so one sign-in serves both. --signin runs its browser sign-in.

Exit codes: 0 a name was printed, 2 the input or the issue was bad, 3 a sign-in is needed
(stderr says why), 1 anything else. Python standard library only.
"""
import os
import re
import sys
import unicodedata
import urllib.parse

AUTH_DIR = os.environ.get("EXPONENTIAL_AUTH_DIR") or os.path.expanduser(
    "~/Projects/remote/employ_workspace/.claude/skills/goal-to-mergeable/scripts")
MAX_LEN = 70
UUID = re.compile(r"^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$")
IDENTIFIER = re.compile(r"^[A-Za-z][A-Za-z0-9]*-[Pp]?[0-9]+$")
SAFE_BRANCH = re.compile(r"^[a-z0-9][a-z0-9._/-]*$")


def fail(message, code):
    print(f"exponential-branch: {message}", file=sys.stderr)
    return code


def load_auth():
    sys.path.insert(0, AUTH_DIR)
    try:
        import exponential_auth
    except ImportError:
        return None
    return exponential_auth


def issue_id(text):
    """The id= of an Exponential link, or the text itself when it is already an id."""
    text = text.strip()
    if "://" in text or text.startswith("labs.remote.com"):
        query = urllib.parse.urlsplit(text if "://" in text else f"https://{text}").query
        text = (urllib.parse.parse_qs(query).get("id") or [""])[0].strip()
    return text if UUID.match(text) or IDENTIFIER.match(text) else None


def slug(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    text = re.sub(r"['’]", "", text)
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def build_name(identifier, title):
    name = "-".join(part for part in (identifier.lower(), slug(title or "")) if part)
    if len(name) > MAX_LEN:
        cut = name[:MAX_LEN]
        name = cut if name[MAX_LEN] == "-" else cut.rsplit("-", 1)[0]
    return name.rstrip("-")


def main(argv):
    if len(argv) != 1:
        return fail("usage: exponential-branch.py <issue link or id> | --signin", 2)
    auth = load_auth()
    if auth is None:
        return fail(f"exponential_auth.py not found in {AUTH_DIR} (set EXPONENTIAL_AUTH_DIR)", 1)
    if argv[0] == "--signin":
        return auth.signin()

    wanted = issue_id(argv[0])
    if not wanted:
        return fail("no Exponential issue id in that input", 2)
    try:
        token = auth.access_token()
    except auth.SignInNeeded as e:
        return fail(f"can't sign in to Exponential: {e}", 3 if e.again else 1)
    try:
        status, answer = auth.post(f"{auth.API}/tools/get_issue", bearer=token,
                                   body={"id": wanted, "fields": ["id", "title", "gitBranchName"]})
    except OSError as e:
        return fail(f"Exponential can't be reached ({type(e).__name__})", 1)

    if status == 401:
        return fail("Exponential refused the sign-in", 3)
    error = answer.get("error") if isinstance(answer.get("error"), str) else ""
    if status == 422 and error.endswith("not found"):
        return fail(f"Exponential has no issue {wanted}", 2)
    issue = answer.get("data")
    if status != 200 or not isinstance(issue, dict) or not isinstance(issue.get("id"), str):
        return fail(f"Exponential's get_issue failed (http {status}{': ' + error[:200] if error else ''})", 1)

    branch = issue.get("gitBranchName")
    if not (isinstance(branch, str) and SAFE_BRANCH.match(branch)):
        branch = build_name(issue["id"], issue.get("title"))
    print(branch)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
