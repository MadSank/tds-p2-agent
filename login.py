"""Run once on your laptop. Logs in to Telegram and stores everything as GitHub secrets.
Nothing is printed or written to disk, and you should never paste a login code into any chat."""
import asyncio
import getpass
import shutil
import subprocess
import sys

from telethon import TelegramClient
from telethon.sessions import StringSession


def secret(name, value):
    subprocess.run(["gh", "secret", "set", name], input=value.encode(), check=True, stdout=subprocess.DEVNULL)
    print("  saved", name)


async def main():
    if not shutil.which("gh"):
        sys.exit("GitHub CLI (gh) not found.")
    if subprocess.run(["gh", "repo", "view"], stdout=subprocess.DEVNULL).returncode:
        sys.exit("Create the GitHub repo first (README step 2), then run this from its folder.")
    api_id = input("api_id from my.telegram.org: ").strip()
    api_hash = getpass.getpass("api_hash (hidden while you paste): ").strip()
    client = TelegramClient(StringSession(), int(api_id), api_hash, device_model="TDS P2 agent")
    await client.start(phone=lambda: input("Phone with +91: ").strip(),
                       password=lambda: getpass.getpass("Two-step password (hidden): "))
    groups = [d for d in await client.get_dialogs() if d.is_group]
    groups.sort(key=lambda d: "tds" not in d.name.lower())
    print("\nWhich one is your P2 group?")
    for i, d in enumerate(groups[:30], 1):
        print(f"  {i}. {d.name}")
    n = input("Number (Enter = none): ").strip()
    session = client.session.save()
    await client.disconnect()                      # before GitHub connects with the same login
    print()
    secret("TG_API_ID", api_id)
    secret("TG_API_HASH", api_hash)
    secret("TG_SESSION", session)
    if n:
        secret("TG_GROUP", str(groups[int(n) - 1].id))
    print("\nDone. Next: README step 4.")


asyncio.run(main())
