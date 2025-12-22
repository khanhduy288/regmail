import json
import time
import threading
from flask import Flask, jsonify, request, render_template
import random
import os
import shutil
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import StaleElementReferenceException
from selenium import webdriver
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import string

app = Flask(__name__)

# ================== GLOBAL ==================
SETTINGS = {"delay": 3, "headless": False}
PROXY_FILE = "proxies.json"
RESULT_FILE = "results.json"

TOOL_STATUS = {"running": False, "log": []}
CURRENT_ACCOUNT = {"email": None, "password": None}

FIRST_NAMES = ["Anh", "Binh", "Cuong", "Duy", "Hieu", "Khanh",
               "Long", "Minh", "Nam", "Phong", "Quan", "Tuan"]
LAST_NAMES = ["Nguyen", "Tran", "Le", "Pham", "Hoang", "Phan",
              "Vu", "Dang", "Bui", "Do"]
MONTHS = ["January", "February", "March", "April", "May", "June",
          "July", "August", "September", "October", "November", "December"]
GENDERS = ["Male", "Female"]

# ================== HELPERS ==================
def random_first_name(): return random.choice(FIRST_NAMES)
def random_last_name(): return random.choice(LAST_NAMES)
def random_month(): return random.choice(MONTHS)
def random_day(): return str(random.randint(1, 28))
def random_year(): return str(random.randint(1990, 2005))
def random_gender(): return random.choice(GENDERS)

def random_email():
    fn = random_first_name().lower()
    ln = random_last_name().lower()
    year = str(random.randint(1990, 2005))
    rand = ''.join(random.choices(string.ascii_lowercase + string.digits, k=4))
    return f"{fn}{ln}{year}{rand}"

def random_password():
    upper = random.choice(string.ascii_uppercase)
    lower = ''.join(random.choices(string.ascii_lowercase, k=5))
    digits = ''.join(random.choices(string.digits, k=4))
    return upper + lower + digits

def get_random_proxy(proxy_file="proxies.json"):
    with open(proxy_file, "r", encoding="utf-8") as f:
        proxies = json.load(f)
    if not proxies: raise Exception("❌ proxies.json rỗng")
    item = random.choice(proxies)
    return item["proxy"] if isinstance(item, dict) else item

def human_typing(el, text):
    for char in text:
        el.send_keys(char)
        time.sleep(random.uniform(0.05, 0.2))

# ================== SELENIUM ==================
def get_browser_ip(driver, timeout=10):
    try:
        driver.get("https://ipinfo.io/ip")
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.TAG_NAME, "body"))
        )
        ip = driver.find_element(By.TAG_NAME, "body").text.strip()
        return ip
    except:
        return None



def setup_chrome(proxy=None):
    options = ChromeOptions()

    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")

    # chống crash
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")

    # profile riêng mỗi lần
    profile_dir = os.path.abspath(
        f"chrome_profiles/{int(time.time()*1000)}"
    )
    options.add_argument(f"--user-data-dir={profile_dir}")

    # proxy qua extension
    if proxy:
        ext_path = create_proxy_extension(proxy)
        options.add_argument(f"--load-extension={ext_path}")

    driver = webdriver.Chrome(options=options)

    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {
            "source": "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
        }
    )

    return driver


def setup_edge(proxy=None):
    edge_options = EdgeOptions()
    edge_options.add_argument("--disable-blink-features=AutomationControlled")
    edge_options.add_argument("--start-maximized")
    edge_options.add_argument("--disable-gpu")                     # tắt GPU
    edge_options.add_argument("--disable-software-rasterizer")     # tắt software rasterizer
    edge_options.add_argument("--disable-extensions")              # tạm tắt extension khác
    edge_options.add_argument(
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36"
    )
    if SETTINGS["headless"]:
        edge_options.add_argument("--headless=new")
    if proxy:
        ext_path = create_proxy_extension(proxy)
        edge_options.add_argument(f"--load-extension={ext_path}")

    driver = webdriver.Edge(options=edge_options)

    # Ẩn navigator.webdriver và các dấu hiệu bot
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": """
        Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        window.navigator.chrome = {runtime: {}};
        Object.defineProperty(navigator, 'languages', {get: () => ['en-US','en']});
        Object.defineProperty(navigator, 'plugins', {get: () => [1,2,3,4,5]});
        """
    })
    return driver

def click_element_safe(driver, by, value, timeout=20, retries=5):
    by_map = {"id": By.ID, "name": By.NAME, "css": By.CSS_SELECTOR, "xpath": By.XPATH}
    for attempt in range(retries):
        try:
            el = WebDriverWait(driver, timeout).until(
                EC.element_to_be_clickable((by_map[by], value))
            )
            driver.execute_script("arguments[0].scrollIntoView(true);", el)
            ActionChains(driver).move_to_element(el).pause(0.2).perform()
            try: el.click()
            except: driver.execute_script("arguments[0].click();", el)
            return
        except: time.sleep(0.5)
    raise Exception(f"Cannot click element safely: {value}")

def input_text(driver, by, value, text, timeout=20):
    by_map = {"id": By.ID, "name": By.NAME, "css": By.CSS_SELECTOR, "xpath": By.XPATH}
    el = WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((by_map[by], value))
    )
    el.clear()
    human_typing(el, text)

def input_email_with_suggestion(driver, by, value, text, suggestion_xpath, timeout=10):
    try:
        suggestion = WebDriverWait(driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, suggestion_xpath))
        )
        ActionChains(driver).move_to_element(suggestion).click().perform()
        time.sleep(0.5)
        return
    except:
        input_text(driver, by, value, text)

def click_dropdown_option(driver, dropdown_xpath, option_text, timeout=15):
    """
    Click dropdown an toàn, scroll vào giữa, chờ animation,
    chọn option bằng text
    """
    dropdown = WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((By.XPATH, dropdown_xpath))
    )
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", dropdown)
    ActionChains(driver).move_to_element(dropdown).pause(0.3).click().perform()
    time.sleep(1)  # chờ dropdown render animation

    option_xpath = f"//li[@role='option' and normalize-space()='{option_text}']"
    option = WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((By.XPATH, option_xpath))
    )
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", option)
    ActionChains(driver).move_to_element(option).pause(0.2).click().perform()
    time.sleep(0.5)

# ================== WORKFLOW ==================
def resolve_text(text: str):
    if "{{random_first_name}}" in text: text = text.replace("{{random_first_name}}", random_first_name())
    if "{{random_last_name}}" in text: text = text.replace("{{random_last_name}}", random_last_name())
    if "{{random_month}}" in text: text = text.replace("{{random_month}}", random_month())
    if "{{random_day}}" in text: text = text.replace("{{random_day}}", random_day())
    if "{{random_year}}" in text: text = text.replace("{{random_year}}", random_year())
    if "{{random_gender}}" in text: text = text.replace("{{random_gender}}", random_gender())
    if "{{random_email}}" in text:
        if not CURRENT_ACCOUNT["email"]: CURRENT_ACCOUNT["email"] = random_email()
        text = text.replace("{{random_email}}", CURRENT_ACCOUNT["email"])
    if "{{random_password}}" in text:
        if not CURRENT_ACCOUNT["password"]: CURRENT_ACCOUNT["password"] = random_password()
        text = text.replace("{{random_password}}", CURRENT_ACCOUNT["password"])
    return text

def run_workflow(driver):
    steps = load_workflow()
    for idx, step in enumerate(steps, start=1):
        TOOL_STATUS["log"].append(f"→ Step {idx}: {step.get('type')}")
        t = step.get("type")
        if t == "get": driver.get(step["url"])
        elif t == "click":
            if step.get("dropdown") == "month":
                month_text = random_month()
                click_dropdown_option(driver, step["value"], month_text)
            elif step.get("dropdown") == "gender":
                click_dropdown_option(driver, step["value"], random_gender())

            else: click_element_safe(driver, step["by"], step["value"])
        elif t == "input":
            raw_text = step.get("text", "")
            text = resolve_text(raw_text)
            if "{{random_email}}" in raw_text:
                suggestion_xpath = "/html/body/div[2]/div[1]/div[1]/div[2]/c-wiz/main/div[2]/div/div/div/form/span/section/div/div/div[1]/div[1]/div/div[3]/div/div[2]/div[1]/div"
                input_email_with_suggestion(driver, step["by"], step["value"], text, suggestion_xpath)
            else: input_text(driver, step["by"], step["value"], text)
        elif t == "sleep": time.sleep(step.get("seconds", 1))
        else: raise Exception(f"Unknown step type: {t}")

# ================== PROXY EXT ==================
def create_proxy_extension(proxy):
    host, port, user, pwd = proxy.split(":")

    safe_name = proxy.replace(":", "_")
    ext_dir = os.path.abspath(f"proxy_ext/{safe_name}")
    os.makedirs(ext_dir, exist_ok=True)

    manifest_path = os.path.join(ext_dir, "manifest.json")
    bg_path = os.path.join(ext_dir, "background.js")

    if not os.path.exists(manifest_path):
        with open(manifest_path, "w", encoding="utf-8") as f:
            f.write("""{
  "version": "1.0",
  "manifest_version": 2,
  "name": "Proxy Auth Extension",
  "permissions": [
    "proxy",
    "tabs",
    "unlimitedStorage",
    "storage",
    "<all_urls>",
    "webRequest",
    "webRequestBlocking"
  ],
  "background": {
    "scripts": ["background.js"]
  }
}""")

    with open(bg_path, "w", encoding="utf-8") as f:
        f.write(f"""
var config = {{
  mode: "fixed_servers",
  rules: {{
    singleProxy: {{
      scheme: "http",
      host: "{host}",
      port: parseInt({port})
    }}
  }}
}};
chrome.proxy.settings.set({{value: config, scope: "regular"}}, function() {{}});

chrome.webRequest.onAuthRequired.addListener(
  function(details) {{
    return {{
      authCredentials: {{
        username: "{user}",
        password: "{pwd}"
      }}
    }};
  }},
  {{urls: ["<all_urls>"]}},
  ["blocking"]
);
""")

    return ext_dir

# ================== TOOL WORKER ==================
def tool_worker():
    TOOL_STATUS["running"] = True
    TOOL_STATUS["log"].append("Tool started")

    while TOOL_STATUS["running"]:
        driver = None
        proxy = None
        try:
            proxy = get_random_proxy()
            TOOL_STATUS["log"].append(f"🧩 Try proxy: {proxy}")

            # === 1. MỞ CHROME CÓ PROXY ===
            driver = setup_chrome(proxy)
            ip = get_browser_ip(driver)

            TOOL_STATUS["log"].append(f"🌍 IP with proxy: {ip}")

            # === 2. PROXY FAIL → FALLBACK IP THẬT ===
            if not ip or ip.startswith("171."):
                TOOL_STATUS["log"].append("⚠️ Proxy failed → fallback REAL IP")
                try:
                    driver.quit()
                except:
                    pass

                driver = setup_chrome(proxy=None)
                ip = get_browser_ip(driver)

                TOOL_STATUS["log"].append(f"🌍 Fallback IP: {ip}")

            # === 3. CHROME LÚC NÀY CHẮC CHẮN ĐANG BẬT ===
            if not ip:
                TOOL_STATUS["log"].append("❌ Cannot detect IP → skip job")
                driver.quit()
                continue

            # === 4. RUN WORKFLOW ===
            run_workflow(driver)
            TOOL_STATUS["log"].append("✔ Workflow executed")

            append_result({
                "timestamp": time.time(),
                "proxy": proxy,
                "ip": ip,
                "email": CURRENT_ACCOUNT.get("email"),
                "password": CURRENT_ACCOUNT.get("password"),
                "status": "success"
            })

        except Exception as e:
            TOOL_STATUS["log"].append(f"❌ Error: {e}")

        finally:
            CURRENT_ACCOUNT["email"] = None
            CURRENT_ACCOUNT["password"] = None
            if driver:
                try:
                    driver.quit()
                except:
                    pass

        time.sleep(1)

    TOOL_STATUS["running"] = False
    TOOL_STATUS["log"].append("Tool stopped")

# ================== REST API ==================
@app.route("/")
def index(): return render_template("index.html", settings=SETTINGS)
@app.route("/settings", methods=["GET","POST"])
def settings():
    global SETTINGS
    if request.method=="POST":
        data = request.json
        SETTINGS["delay"]=int(data.get("delay", SETTINGS["delay"]))
        SETTINGS["headless"]=bool(data.get("headless", SETTINGS["headless"]))
        return jsonify({"status":"saved"})
    return jsonify(SETTINGS)
@app.route("/start", methods=["POST"])
def start():
    if TOOL_STATUS["running"]: return jsonify({"status":"already running"})
    threading.Thread(target=tool_worker, daemon=True).start()
    return jsonify({"status":"started"})
@app.route("/stop", methods=["POST"])
def stop():
    TOOL_STATUS["running"]=False
    return jsonify({"status":"stopping"})
@app.route("/status")
def status(): return jsonify(TOOL_STATUS)
@app.route("/proxies")
def get_proxies():
    proxies=[]
    if os.path.exists(PROXY_FILE):
        with open(PROXY_FILE,"r",encoding="utf-8") as f: proxies=json.load(f)
    return jsonify(proxies)
@app.route("/proxy", methods=["POST"])
def save_proxy():
    data=request.get_json()
    raw=data.get("proxies","")
    proxies=[{"proxy":line.strip(),"status":"idle"} for line in raw.splitlines() if line.strip()]
    with open(PROXY_FILE,"w",encoding="utf-8") as f: json.dump(proxies,f,ensure_ascii=False,indent=2)
    return jsonify({"ok":True,"count":len(proxies)})

# ================== RESULT & WORKFLOW ==================
def append_result(data):
    try:
        with open(RESULT_FILE,"r",encoding="utf-8") as f: arr=json.load(f)
    except: arr=[]
    arr.append(data)
    with open(RESULT_FILE,"w",encoding="utf-8") as f: json.dump(arr,f,indent=2)

def load_workflow():
    with open("workflow.json","r",encoding="utf-8") as f:
        return json.load(f).get("steps",[])

# ================== MAIN ==================
if __name__=="__main__":
    app.run(debug=True)
