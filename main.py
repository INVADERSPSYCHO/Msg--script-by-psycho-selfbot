import os
import requests
import time
import random
import threading
from datetime import datetime

# ================= CONFIG =================
CHANNEL_ID = os.getenv("CHANNEL_ID", "1477203279028158515")

TOKENS = []
for i in range(1, 20):
    t = os.getenv(f"TOKEN{i}")
    if t and t.strip():
        TOKENS.append(t.strip())

if not TOKENS:
    raw = os.getenv("TOKENS", "")
    TOKENS = [t.strip() for t in raw.split(",") if t.strip()]

if not TOKENS:
    print("[!] No tokens found. Set TOKEN1, TOKEN2...")
    exit(1)

# ================= OPTIMIZED SETTINGS =================
MIN_DELAY = 6.0
MAX_DELAY = 15.0
THINKING_DELAY = 2.0
TYPING_MIN = 2.5
TYPING_MAX = 6.0
SLEEP_CHANCE = 0.01
GLOBAL_COOLDOWN = 4.0

# Auto-start: agar channel me koi message nahi, toh khud topic bheje
AUTO_START_TIMEOUT = 45      # seconds of silence before starting
AUTO_START_CHANCE = 0.5      # 50% chance per account to be the starter

# Starter questions
TOPIC_QUESTIONS = [
    "hey kya scene hai aaj?",
    "aaj kya kar raha hai yaar?",
    "server pe koi naya update aaya kya?",
    "kuch naya sunaya? kaam kaise chal raha hai?",
    "bhai koi accha game suggest kar na",
    "aaj ka din kaisa raha tera?",
    "kuch plan hai weekend ke liye?",
    "tera favourite Minecraft mod kaunsa hai?",
    "bhai coding seekh raha hai kya abhi?",
    "bore ho raha hoon, kuch karte hain?",
]

last_global_message = 0
global_lock = threading.Lock()

# ================= BROWSER HEADERS =================
def browser_headers(token):
    return {
        "Authorization": token,
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "*/*",
        "Accept-Language": "en-IN,en-GB;q=0.9,en-US;q=0.8,hi;q=0.7",
        "Origin": "https://discord.com",
        "Referer": "https://discord.com/channels/@me",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "X-Discord-Locale": "en-GB",
        "X-Discord-Timezone": "Asia/Calcutta",
        "X-Super-Properties": "eyJvcyI6IldpbmRvd3MiLCJicm93c2VyIjoiQ2hyb21lIiwiZGV2aWNlIjoiIiwic3lzdGVtX2xvY2FsZSI6ImVuLUdCIiwiaGFzX2NsaWVudF9tb2RzIjpmYWxzZSwiYnJvd3Nlcl91c2VyX2FnZW50IjoiTW96aWxsYS81LjAgKFdpbmRvd3MgTlQgMTAuMDsgV2luNjQ7IHg2NCkgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzEzMS4wLjAuMCBTYWZhcmkvNTM3LjM2IiwiYnJvd3Nlcl92ZXJzaW9uIjoiMTMxLjAuMC4wIiwib3NfdmVyc2lvbiI6IjEwIiwicm9sZXMiOltdfQ==",
    }

# ================= AI REPLY =================
def ai_generate_reply(bot_name, last_author, last_message, is_question=False, recent_msgs=None):
    context = ""
    if recent_msgs:
        context = " | ".join([f"{m['author']}: {m['content']}" for m in recent_msgs[:3]])

    if is_question:
        prompt = (
            f"You are {bot_name}, a casual Indian Discord user. "
            f"Recent chat: {context}. "
            f"{last_author} asked: \"{last_message}\". "
            "Reply genuinely in 1 short Hinglish sentence (max 80 chars). "
            "Casual, natural, don't sound like AI. No emojis."
        )
    else:
        prompt = (
            f"You are {bot_name}, a casual Indian Discord user chatting with {last_author}. "
            f"Recent chat: {context}. "
            f"{last_author} said: \"{last_message}\". "
            "Reply in 1 short Hinglish sentence (max 80 chars). "
            "Casual, friendly. Sometimes ask follow-up. No emojis."
        )

    try:
        r = requests.get(
            "https://text.pollinations.ai/" + requests.utils.quote(prompt),
            timeout=15
        )
        if r.status_code == 200:
            text = r.text.strip().strip('"').strip()
            text = text.replace("Reply:", "").strip()
            if 5 < len(text) < 200 and "AI" not in text.lower():
                return text
    except:
        pass

    return random.choice([
        "haan yaar sahi bola", "mujhe bhi wahi laga",
        "achha phir kya scene hai?", "bhai kuch naya bata",
    ])

# ================= DISCORD HELPERS =================
def validate_token(token):
    try:
        r = requests.get(
            "https://discord.com/api/v9/users/@me",
            headers=browser_headers(token), timeout=10
        )
        if r.status_code == 200:
            return True, r.json()
    except:
        pass
    return False, None

def get_last_messages(token, limit=5):
    try:
        r = requests.get(
            f"https://discord.com/api/v9/channels/{CHANNEL_ID}/messages?limit={limit}",
            headers=browser_headers(token), timeout=10
        )
        if r.status_code == 200:
            return r.json()
        if r.status_code == 429:
            time.sleep(8)
    except:
        pass
    return []

def send_message(token, content):
    global last_global_message

    with global_lock:
        now = time.time()
        elapsed = now - last_global_message
        if elapsed < GLOBAL_COOLDOWN:
            time.sleep(GLOBAL_COOLDOWN - elapsed)
        last_global_message = time.time()

    try:
        r = requests.post(
            f"https://discord.com/api/v9/channels/{CHANNEL_ID}/messages",
            headers=browser_headers(token),
            json={"content": content},
            timeout=10
        )
        if r.status_code == 200:
            return True
        if r.status_code == 429:
            retry_after = r.json().get("retry_after", 5)
            print(f"[!] Rate limited. Waiting {retry_after}s...")
            time.sleep(retry_after)
        if r.status_code == 401:
            print("[!] Token invalid/expired")
        return False
    except Exception as e:
        print(f"[!] Send error: {e}")
        return False

def send_typing(token):
    try:
        requests.post(
            f"https://discord.com/api/v9/channels/{CHANNEL_ID}/typing",
            headers=browser_headers(token), timeout=5
        )
    except:
        pass

def is_question(text):
    return "?" in text or any(w in text.lower() for w in ["kya", "kaise", "kaisa", "kab", "kaha", "kyu", "kaun"])

def is_short_ack(text):
    t = text.lower().strip()
    return t in ["haan", "ok", "hmm", "achha", "sahi", "theek hai", "done", "hn", "yep", "yes"]

# ================= SAFETY TRACKING =================
recent_sent = {}
recent_lock = threading.Lock()

def is_repetitive(text):
    with recent_lock:
        for msgs in recent_sent.values():
            if text.lower() in [m.lower() for m in msgs[-5:]]:
                return True
    return False

def track_message(user_name, text):
    with recent_lock:
        recent_sent.setdefault(user_name, []).append(text)
        recent_sent[user_name] = recent_sent[user_name][-20:]

# ================= GLOBAL ACTIVITY TRACKER =================
last_activity_time = time.time()
activity_lock = threading.Lock()

def update_activity():
    global last_activity_time
    with activity_lock:
        last_activity_time = time.time()

def should_auto_start():
    with activity_lock:
        return (time.time() - last_activity_time) > AUTO_START_TIMEOUT

# ================= WORKER =================
running = True
starter_lock = threading.Lock()
starter_in_progress = False

def account_worker(token, user):
    global starter_in_progress
    name = user.get("username", "User")
    print(f"[+] {name} started")

    while running:
        try:
            # ============ AUTO-STARTER ============
            if should_auto_start() and random.random() < AUTO_START_CHANCE:
                with starter_lock:
                    if not starter_in_progress and should_auto_start():
                        starter_in_progress = True
                        topic = random.choice(TOPIC_QUESTIONS)
                        send_typing(token)
                        time.sleep(random.uniform(2.5, 5.0))
                        if send_message(token, topic):
                            print(f"[{name}] -> {topic} (AUTO-START)")
                            track_message(name, topic)
                            update_activity()
                        starter_in_progress = False
                        time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))
                        continue

            # Random sleep
            if random.random() < SLEEP_CHANCE:
                sleep_time = random.uniform(30, 90)
                print(f"[{name}] sleeping {int(sleep_time)}s...")
                time.sleep(sleep_time)
                continue

            msgs = get_last_messages(token)
            if not msgs:
                time.sleep(6); continue

            last = msgs[0]
            last_author = last.get("author", {}).get("username", "")
            last_text = last.get("content", "")

            # Update global activity if someone else spoke recently
            update_activity()

            if last_author == name:
                time.sleep(4); continue
            if is_short_ack(last_text):
                time.sleep(5); continue

            recent_context = [
                {"author": m.get("author", {}).get("username", ""), "content": m.get("content", "")}
                for m in msgs[1:4]
            ]

            reply = ai_generate_reply(
                name, last_author, last_text,
                is_question(last_text), recent_context
            )

            if is_repetitive(reply):
                reply = random.choice(["haan bilkul", "sahi hai yaar", "achha phir kya"])

            send_typing(token)
            typing_time = min(len(reply) * 0.08, TYPING_MAX)
            time.sleep(max(typing_time, TYPING_MIN))

            if send_message(token, reply):
                print(f"[{name}] -> {reply}")
                track_message(name, reply)
                update_activity()

            delay = random.uniform(MIN_DELAY, MAX_DELAY)
            if is_question(last_text):
                delay += THINKING_DELAY
            time.sleep(delay)

        except Exception as e:
            print(f"[!] {name} error: {e}")
            time.sleep(15)

# ================= MAIN =================
if __name__ == "__main__":
    print("=" * 55)
    print("   RAILWAY AUTO-CHAT SCRIPT")
    print("   Dev: psychopathmc | TG: @psychoxdevs")
    print("=" * 55)

    print(f"[*] Channel ID: {CHANNEL_ID}")
    print(f"[*] Tokens loaded: {len(TOKENS)}")

    accounts = []
    for i, t in enumerate(TOKENS, 1):
        ok, u = validate_token(t)
        if ok:
            print(f"[+] {u['username']} ({u['id']}) valid")
            accounts.append((t, u))
        else:
            print(f"[!] Token {i} invalid — skip")

    if len(accounts) < 2:
        print("[!] Need at least 2 valid tokens")
        exit(1)

    threads = []
    for t, u in accounts:
        th = threading.Thread(target=account_worker, args=(t, u), daemon=True)
        threads.append(th)
        th.start()

    print(f"\n[*] {len(accounts)} accounts running. AUTO-START enabled.\n")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n[!] Stopping...")
        running = False
