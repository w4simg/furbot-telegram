"""
Former Username Remover Tool - Modular Engine & CLI
by w4simg and tsukiziro
This tool helps users remove their former Instagram usernames by rapidly changing profile pictures.
"""

import os
import sys
import time
import random
import requests
import string
from io import BytesIO

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


DEFAULT_PFP_URLS = [
    'https://i.ibb.co/pvfHbkTJ/w4simz-1.jpg',
    'https://i.ibb.co/VW0tSZK9/w4simz-2.jpg',
    'https://i.ibb.co/k6QVHvV2/w4simz-3.jpg',
    'https://i.ibb.co/XfvMtDDS/w4simz-4.jpg'
]


def get_configured_pfp_urls():
    env_urls = os.getenv("PFP_URLS")
    if env_urls:
        parsed = [u.strip() for u in env_urls.split(",") if u.strip()]
        if parsed:
            return parsed
    return DEFAULT_PFP_URLS


class UsernameRemover:
    def __init__(self, total_changes=150, pfp_urls=None):
        self.total_changes = total_changes
        self.pfp_urls = pfp_urls or get_configured_pfp_urls()
        self.cached_images = []
        self.original_pfp_bytes = None
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        })

    def print_banner(self):
        print(r"""
====================================================
      FORMER USERNAME REMOVER
         by w4simg & tsukiziro
====================================================
        """)

    def generate_random_csrf(self):
        return ''.join(random.choices(string.ascii_letters + string.digits, k=32))

    def preload_images(self, progress_callback=None):
        """Pre-downloads images into memory (BytesIO) to optimize networking."""
        self.cached_images = []
        for i, url in enumerate(self.pfp_urls):
            try:
                res = self.session.get(url, timeout=15)
                res.raise_for_status()
                self.cached_images.append(res.content)
                if progress_callback:
                    progress_callback(i + 1, len(self.pfp_urls))
            except Exception as e:
                print(f"[WARN] Failed to pre-download image {url}: {e}")
        return len(self.cached_images) > 0

    def check_session(self, sessionid):
        """Validates sessionid and retrieves account username if possible."""
        try:
            url = "https://www.instagram.com/accounts/edit/"
            headers = {
                "Cookie": f"sessionid={sessionid}"
            }
            r = self.session.get(url, headers=headers, timeout=15)
            if r.status_code == 200:
                import re
                match = re.search(r'"username":"([^"]+)"', r.text)
                username = match.group(1) if match else None
                csrf = r.cookies.get("csrftoken") or self.generate_random_csrf()
                return True, username, csrf
            return False, None, None
        except Exception:
            return False, None, None

    def fetch_original_profile_picture(self, sessionid):
        """Backs up the account's current profile picture before starting rotation."""
        try:
            url = "https://www.instagram.com/accounts/edit/"
            headers = {"Cookie": f"sessionid={sessionid}"}
            r = self.session.get(url, headers=headers, timeout=15)
            if r.status_code == 200:
                import re
                match = re.search(r'"profile_pic_url":"([^"]+)"', r.text)
                if match:
                    pic_url = match.group(1).replace("\\u0026", "&")
                    img_res = self.session.get(pic_url, timeout=15)
                    if img_res.status_code == 200:
                        self.original_pfp_bytes = img_res.content
                        return True
        except Exception as e:
            print(f"[WARN] Could not backup original profile picture: {e}")
        return False

    def restore_original_profile_picture(self, sessionid):
        """Restores original profile picture if backup exists."""
        if not self.original_pfp_bytes:
            return False
        success, _ = self.change_profile_picture_bytes(sessionid, self.original_pfp_bytes)
        return success

    def change_profile_picture_bytes(self, sessionid, img_bytes, csrf_token=None):
        url = "https://www.instagram.com/accounts/web_change_profile_picture/"
        csrf = csrf_token or self.session.cookies.get("csrftoken") or self.generate_random_csrf()

        headers = {
            "X-Requested-With": "XMLHttpRequest",
            "X-IG-App-ID": "936535431",
            "Referer": "https://www.instagram.com/accounts/edit/",
            "X-CSRFToken": csrf,
            "Cookie": f"sessionid={sessionid}; csrftoken={csrf};"
        }

        try:
            files = {
                "profile_pic": ("profile.jpg", BytesIO(img_bytes), "image/jpeg")
            }
            r = self.session.post(url, headers=headers, files=files, timeout=20)
            if r.status_code == 200:
                try:
                    data = r.json()
                    if data.get("status") == "ok":
                        return True, "OK"
                    return False, f"Status: {data.get('status')} - {data.get('message', 'Failed')}"
                except Exception:
                    return True, "OK"
            return False, f"HTTP {r.status_code}"
        except Exception as e:
            return False, str(e)

    def change_profile_pictures(self, sessionid, progress_callback=None, stop_check=None, auto_restore=True):
        """
        Executes the rotation process.
        - progress_callback(change, total_changes, errors, username)
        - stop_check() -> bool (returns True to stop execution)
        """
        if not self.cached_images:
            if not self.preload_images():
                print("[ERROR] Failed to load rotation images.")
                return False

        valid, username, csrf = self.check_session(sessionid)
        if not valid:
            print("\n[ERROR] Invalid sessionid.")
            return False

        # Attempt to backup original profile picture if requested
        if auto_restore:
            self.fetch_original_profile_picture(sessionid)

        change = 0
        errors = 0
        img_index = 0
        last_error = None

        while change < self.total_changes:
            if stop_check and stop_check():
                print("\n[INFO] Stopped by user command.")
                break

            img_bytes = self.cached_images[img_index % len(self.cached_images)]
            success, err_reason = self.change_profile_picture_bytes(sessionid, img_bytes, csrf_token=csrf)

            if success:
                change += 1
                last_error = None
            else:
                errors += 1
                last_error = err_reason

            img_index += 1

            if progress_callback:
                progress_callback(change, self.total_changes, errors, username)
            else:
                progress = change / self.total_changes
                bar_length = 40
                filled = int(progress * bar_length)
                bar = "█" * filled + "░" * (bar_length - filled)
                percent = int(progress * 100)
                err_str = f" ({last_error})" if last_error else ""
                sys.stdout.write(
                    f"\r[{bar}] {percent}% | Changes: {change}/{self.total_changes} | Errors: {errors}{err_str}"
                )
                sys.stdout.flush()

            # Responsive sleep interval (checks stop signal every 0.2s)
            for _ in range(50):  # 50 * 0.2s = 10s
                if stop_check and stop_check():
                    break
                time.sleep(0.2)

        # Restore original profile picture if backup exists
        if auto_restore and self.original_pfp_bytes:
            print("\n[INFO] Restoring original profile picture...")
            self.restore_original_profile_picture(sessionid)

        if not progress_callback:
            print("\n\nProcess Completed Successfully!")
        return True

    def login_user(self):
        self.print_banner()
        print("Requirements:")
        print("  • Remove your current profile picture first")
        print("  • Process takes ~25 minutes (for 150 changes)")
        print("  • Do NOT interrupt\n")
        sessionid = input("Enter your Instagram sessionid: ").strip()

        if not sessionid:
            print("\n[ERROR] sessionid cannot be empty.")
            return None

        valid, username, csrf = self.check_session(sessionid)
        if valid:
            if username:
                print(f"\n[OK] Logged in as: @{username}")
            else:
                print("\n[OK] Login successful.")
            time.sleep(1)
            return sessionid
        else:
            print("\n[ERROR] Invalid sessionid.")
            return None

    def main_removing(self):
        sessionid = self.login_user()
        if sessionid:
            self.change_profile_pictures(sessionid)
        else:
            print("\nExiting.")


def main():
    tool = UsernameRemover()
    tool.main_removing()


if __name__ == "__main__":
    main()
