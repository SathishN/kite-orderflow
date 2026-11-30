"""
update_token.py - Kite Connect Token Generator & Updater

Obtains a daily Kite access token and saves it as KITE_ACCESS_TOKEN in .env.
Supported ways:
  1. Pass an existing access token: `--access-token XXXX`, or `--access-token` alone for a hidden prompt
     (verified with kite.profile() first; needs only KITE_API_KEY)
  2. Automated headless login (KITE_USER_ID, KITE_PASSWORD, KITE_TOTP_SECRET in .env)
  3. Interactive menu: browser login (paste redirect URL / request_token) or paste an access token
"""

import os
import sys
import argparse
import getpass
import json
import re
import urllib.parse
from datetime import datetime

try:
    import requests
    from kiteconnect import KiteConnect
except ImportError:
    print("Please install requirements: pip install kiteconnect requests pyotp")
    sys.exit(1)

import config

ENV_FILE = os.path.join(config.BASE_DIR, ".env")

def automated_login():
    """Attempts headless automated login using user credentials and TOTP."""
    if not (config.KITE_USER_ID and config.KITE_PASSWORD and config.KITE_TOTP_SECRET):
        return None

    try:
        import pyotp
    except ImportError:
        print("[!] pyotp not installed. Install with: pip install pyotp")
        return None

    print("[*] Attempting automated headless Kite login via TOTP...")
    http_session = requests.Session()

    try:
        # Step 1: Initial login page request
        login_url = f"https://kite.trade/connect/login?v=3&api_key={config.KITE_API_KEY}"
        init_res = http_session.get(login_url, timeout=10)
        auth_url = init_res.url

        # Step 2: Submit User ID & Password
        login_res = http_session.post(
            "https://kite.zerodha.com/api/login",
            data={"user_id": config.KITE_USER_ID, "password": config.KITE_PASSWORD},
            timeout=10
        )
        login_data = json.loads(login_res.content)
        if "data" not in login_data or "request_id" not in login_data["data"]:
            print(f"[-] Login credentials rejected: {login_data.get('message', login_data)}")
            return None

        request_id = login_data["data"]["request_id"]

        # Step 3: Submit 2FA TOTP
        totp_code = pyotp.TOTP(config.KITE_TOTP_SECRET).now()
        twofa_res = http_session.post(
            "https://kite.zerodha.com/api/twofa",
            data={
                "user_id": config.KITE_USER_ID,
                "request_id": request_id,
                "twofa_value": totp_code
            },
            timeout=10
        )
        twofa_data = json.loads(twofa_res.content)
        if twofa_data.get("status") != "success":
            print(f"[-] 2FA failed: {twofa_data.get('message', twofa_data)}")
            return None

        # Step 4: Final authorization redirect
        final_redirect_url = auth_url + "&skip_session=true"
        redirect_res = http_session.get(final_redirect_url, allow_redirects=True, timeout=10)
        parsed = urllib.parse.parse_qs(urllib.parse.urlparse(redirect_res.url).query)
        
        if "request_token" in parsed:
            req_token = parsed["request_token"][0]
            print(f"[+] Automated request_token acquired successfully!")
            return req_token
        else:
            print(f"[-] Could not extract request_token from final redirect: {redirect_res.url}")
            return None

    except Exception as e:
        print(f"[-] Automated login error: {e}")
        return None

def manual_login():
    """Interactive web browser login fallback."""
    login_url = f"https://kite.trade/connect/login?v=3&api_key={config.KITE_API_KEY}"
    print("\n" + "="*70)
    print(" MANUAL KITE LOGIN")
    print("="*70)
    print("1. Open this login link in your browser:")
    print(f"\n   {login_url}\n")
    print("2. Log in with your Zerodha credentials and TOTP.")
    print("3. After login, your browser will redirect to a URL like:")
    print("   http://127.0.0.1/?action=login&status=success&request_token=xxxxxx...")
    print("="*70)

    user_input = input("\nPaste the redirected URL (or just the request_token): ").strip()
    if not user_input:
        print("[-] No input provided. Exiting.")
        sys.exit(1)

    if "request_token=" in user_input:
        parsed = urllib.parse.parse_qs(urllib.parse.urlparse(user_input).query)
        if "request_token" in parsed:
            return parsed["request_token"][0]
    return user_input

def save_access_token(access_token):
    """Sets KITE_ACCESS_TOKEN in .env, leaving every other line untouched (creates the file if missing)."""
    lines = []
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    new_line = f"KITE_ACCESS_TOKEN={access_token}"
    for i, line in enumerate(lines):
        if re.match(r"\s*(export\s+)?KITE_ACCESS_TOKEN\s*=", line):
            lines[i] = new_line
            break
    else:
        lines.append(new_line)
    with open(ENV_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def verify_and_save(kite, access_token):
    """Verifies the token via kite.profile(), then saves it to .env."""
    kite.set_access_token(access_token)
    profile = kite.profile()
    print("\n" + "=" * 70)
    print(" [SUCCESS] Authenticated successfully!")
    print(f" User: {profile.get('user_name', 'Kite Trader')} ({profile.get('user_id', 'Unknown')})")
    save_access_token(access_token)
    print(f" Saved KITE_ACCESS_TOKEN to: {ENV_FILE}")
    print(" Valid until: Tomorrow morning ~06:00 AM IST")
    print("=" * 70)
    print("\nYou can now start the terminal by running: python data_fetcher.py")


def use_existing_access_token(token):
    """Verify and save an access token supplied by the user. Exits with an error if it is invalid."""
    if not token:
        token = getpass.getpass("Paste access token (input hidden): ").strip()
    if not token:
        print("[-] No access token provided. Exiting.")
        sys.exit(1)
    try:
        verify_and_save(KiteConnect(api_key=config.KITE_API_KEY), token)
    except Exception as e:
        print(f"\n[-] Access token rejected by Kite: {e}")
        print("[-] .env was not changed.")
        sys.exit(1)


def require(name, value):
    if not value:
        print(f"[-] Please set {name} in .env (see .env.example) or as an environment variable.")
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Obtain a Kite access token and save it to .env")
    parser.add_argument("--access-token", nargs="?", const="", default=None, metavar="TOKEN",
                        help="use an existing access token (omit the value for a hidden prompt)")
    args = parser.parse_args()

    require("KITE_API_KEY", config.KITE_API_KEY)

    # Existing access token passed in: needs only the API key
    if args.access_token is not None:
        use_existing_access_token(args.access_token.strip())
        return

    # 1. Try automated login if credentials are provided
    req_token = automated_login()

    # 2. Otherwise ask how to proceed
    if not req_token:
        print("\n[1] Log in through the browser (paste redirect URL or request_token)")
        print("[2] Paste an existing access token")
        choice = input("Choose 1 or 2 [1]: ").strip() or "1"
        if choice == "2":
            use_existing_access_token("")
            return
        req_token = manual_login()

    # 3. Exchange request_token for access_token (needs API secret)
    require("KITE_API_SECRET", config.KITE_API_SECRET)
    print("\n[*] Exchanging request_token with Kite Connect API...")
    try:
        kite = KiteConnect(api_key=config.KITE_API_KEY)
        session_data = kite.generate_session(req_token, api_secret=config.KITE_API_SECRET)
        verify_and_save(kite, session_data["access_token"])
    except Exception as e:
        print(f"\n[-] Authentication failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
