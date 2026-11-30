"""Windows toast + sound, no dependencies (same approach as room-scraper/roomscraper/notify.py).

The toast is raised through PowerShell with PowerShell's own AppUserModelID, so nothing has to be installed.
Clicking it opens the listing URL. Optional phone push through ntfy.sh when `ntfy_topic` is set in alerts.json.
Every function swallows its own errors: a failed notification must never break a run.
"""
import base64
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.request

_APP_ID = "{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe"
_TOAST = """
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType=WindowsRuntime] > $null
[Windows.UI.Notifications.ToastNotification, Windows.UI.Notifications, ContentType=WindowsRuntime] > $null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType=WindowsRuntime] > $null
$xml = @"
<toast activationType="protocol" launch="LAUNCH_URL" scenario="reminder">
  <visual><binding template="ToastGeneric"><text>TITLE</text><text>BODY</text></binding></visual>
  <actions><action content="Abrir anuncio" activationType="protocol" arguments="LAUNCH_URL"/></actions>
</toast>
"@
$doc = New-Object Windows.Data.Xml.Dom.XmlDocument
$doc.LoadXml($xml)
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("APP_ID").Show((New-Object Windows.UI.Notifications.ToastNotification $doc))
"""


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def sound():
    try:
        import winsound
        winsound.MessageBeep(winsound.MB_ICONASTERISK)
        return True
    except Exception:  # noqa: BLE001
        return False


def toast(title, body, url=""):
    try:
        ps = shutil.which("powershell") or shutil.which("pwsh")
        if not ps:
            return False
        script = (_TOAST.replace("TITLE", _esc(title)).replace("BODY", _esc(body))
                  .replace("LAUNCH_URL", _esc(url or "https://www.marktplaats.nl")).replace("APP_ID", _APP_ID))
        enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                           capture_output=True, timeout=20, check=False,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0
    except Exception:  # noqa: BLE001
        return False


TG_EMOJI = {"desktop_computer": "🖥️", "tv": "📺", "bike": "🚲", "speaker": "🔊"}


def _tg(method, payload):
    """One Telegram Bot API call (token from the TELEGRAM_BOT_TOKEN env/secret, never printed)."""
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not tok:
        return None
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/{method}", method="POST",
                                 data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:  # the API explains why in the body ("chat not found", "wrong file …")
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            return {"ok": False, "description": f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "description": type(e).__name__}


def _tg_upload(chat, photo_url, caption, extra):
    """sendPhoto with the image bytes themselves, for when Telegram's servers cannot fetch the Marktplaats URL."""
    tok = os.environ.get("TELEGRAM_BOT_TOKEN")
    try:
        req = urllib.request.Request(photo_url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=20) as r:
            img = r.read()
        b = "----tg" + base64.b16encode(os.urandom(8)).decode()
        fields = {"chat_id": str(chat), "caption": caption, "parse_mode": extra.get("parse_mode", "HTML")}
        if extra.get("reply_markup"):
            fields["reply_markup"] = json.dumps(extra["reply_markup"])
        data = b"".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8")
                        for k, v in fields.items())
        data += (f'--{b}\r\nContent-Disposition: form-data; name="photo"; filename="photo.jpg"\r\n'
                 f"Content-Type: image/jpeg\r\n\r\n").encode() + img + f"\r\n--{b}--\r\n".encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendPhoto", data=data, method="POST",
                                     headers={"Content-Type": f"multipart/form-data; boundary={b}"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            return json.loads(e.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            return {"ok": False, "description": f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "description": type(e).__name__}


def telegram(chat, title, body, url="", photo=None, tag=None):
    """Post to a Telegram channel: the listing's photo with the alert as caption (bold title) and an 'Open listing'
    button; plain text when there is no photo or Telegram cannot fetch it. Returns True when posted."""
    if not chat or not os.environ.get("TELEGRAM_BOT_TOKEN"):
        return False
    esc = lambda s: str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    head = (TG_EMOJI.get(tag, "🔔") + " ") if tag else ""
    text = f"{head}<b>{esc(title)}</b>\n{esc(body)}"
    extra = {"parse_mode": "HTML"}
    if url:
        extra["reply_markup"] = {"inline_keyboard": [[{"text": "Open listing", "url": url}]]}
    if photo:
        j = _tg("sendPhoto", {"chat_id": chat, "photo": photo, "caption": text[:1024], **extra})
        if j and j.get("ok"):
            return True
        j2 = _tg_upload(chat, photo, text[:1024], extra)  # Telegram could not fetch it: upload the bytes
        if j2.get("ok"):
            return True
        print(f"  telegram photo failed ({(j or {}).get('description')}; upload: {j2.get('description')}), sending text")
    j = _tg("sendMessage", {"chat_id": chat, "text": text[:4096], "link_preview_options": {"is_disabled": True}, **extra})
    if not (j and j.get("ok")):
        print(f"  telegram failed: {(j or {}).get('description')}")
    return bool(j and j.get("ok"))


def telegram_chats():
    """Channels and groups the bot was added to (from its recent updates): [(id, type, title)]. Private chats are
    left out so nobody's name ends up in the public run log."""
    j = _tg("getUpdates", {"allowed_updates": ["my_chat_member", "channel_post", "message"]}) or {}
    if not j.get("ok"):
        print("telegram:", j.get("description") or "TELEGRAM_BOT_TOKEN not set")
        return []
    out = {}
    for u in j.get("result") or []:
        for k in ("my_chat_member", "channel_post", "message"):
            c = (u.get(k) or {}).get("chat") or {}
            if c.get("type") in ("channel", "group", "supergroup"):
                out[c["id"]] = (c["id"], c["type"], c.get("title") or "")
    return list(out.values())


def ntfy(topic, title, body, url="", priority=4, tag="desktop_computer"):
    """Phone push via ntfy.sh (free app). Only listing data is sent, never personal data. `tag` is the icon the app
    shows before the title (desktop_computer = 🖥️, tv = 📺, None = no icon)."""
    if not topic:
        return False
    try:
        msg = {"topic": topic, "title": title, "message": body, "tags": [tag] if tag else [], "priority": priority}
        if url:
            msg["click"] = url
            msg["actions"] = [{"action": "view", "label": "Abrir anuncio", "url": url}]
        req = urllib.request.Request("https://ntfy.sh/", data=json.dumps(msg).encode("utf-8"), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False
