import json
import time
import threading
from flask import Flask, jsonify, request
from flask import render_template
import os
from selenium import webdriver
from selenium.webdriver.edge.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

app = Flask(__name__)

# ================== GLOBAL ==================
SETTINGS = {
    "delay": 3,
    "headless": False
}


PROXY_FILE = "proxies.json"
RESULT_FILE = "results.json"

TOOL_STATUS = {
    "running": False,
    "log": []
}

# ================== UTILS ==================
def load_proxies():
    global PROXIES
    try:
        with open("proxies.json", "r", encoding="utf-8") as f:
            PROXIES = json.load(f)
    except:
        PROXIES = []

def parse_proxy(proxy):
    host, port, user, pwd = proxy.split(":")
    return host, port, user, pwd

def append_result(data):
    try:
        with open(RESULT_FILE, "r", encoding="utf-8") as f:
            arr = json.load(f)
    except:
        arr = []

    arr.append(data)
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump(arr, f, indent=2)

def load_workflow():
    with open("workflow.json", "r", encoding="utf-8") as f:
        return json.load(f).get("steps", [])

# ================== SELENIUM HELPERS ==================
def click_element(driver, by, value, timeout=20):
    by_map = {
        "id": By.ID,
        "name": By.NAME,
        "css": By.CSS_SELECTOR,
        "xpath": By.XPATH
    }
    WebDriverWait(driver, timeout).until(
        EC.element_to_be_clickable((by_map[by], value))
    ).click()

def input_text(driver, by, value, text, timeout=20):
    by_map = {
        "id": By.ID,
        "name": By.NAME,
        "css": By.CSS_SELECTOR,
        "xpath": By.XPATH
    }
    el = WebDriverWait(driver, timeout).until(
        EC.presence_of_element_located((by_map[by], value))
    )
    el.clear()
    el.send_keys(text)

# ================== WORKFLOW ENGINE ==================
def run_workflow(driver):
    steps = load_workflow()

    for idx, step in enumerate(steps, start=1):
        t = step.get("type")
        TOOL_STATUS["log"].append(f"→ Step {idx}: {t}")

        if t == "get":
            driver.get(step["url"])

        elif t == "click":
            click_element(driver, step["by"], step["value"])

        elif t == "input":
            input_text(
                driver,
                step["by"],
                step["value"],
                step.get("text", "")
            )

        elif t == "sleep":
            time.sleep(step.get("seconds", 1))

        else:
            raise Exception(f"Unknown step type: {t}")

# ================== MAIN WORKER ==================
def tool_worker():
    TOOL_STATUS["running"] = True
    TOOL_STATUS["log"].append("Tool started")

    idx = 0

    while TOOL_STATUS["running"]:
        load_proxies()
        if not PROXIES:
            TOOL_STATUS["log"].append("❌ No proxy available")
            break

        item = PROXIES[idx % len(PROXIES)]
        proxy = item.get("proxy")
        idx += 1

        try:
            host, port, user, pwd = parse_proxy(proxy)
            TOOL_STATUS["log"].append(f"Using proxy: {proxy}")

            edge_options = Options()
            edge_options.add_argument("--disable-blink-features=AutomationControlled")
            edge_options.add_argument("--start-maximized")
            if SETTINGS["headless"]:
                edge_options.add_argument("--headless=new")

            driver = webdriver.Edge(options=edge_options)

            ok = True
            try:
                run_workflow(driver)
                TOOL_STATUS["log"].append("✔ Workflow executed")
            except Exception as e:
                ok = False
                TOOL_STATUS["log"].append(f"❌ Workflow failed: {e}")

            time.sleep(SETTINGS["delay"])
            driver.quit()

            append_result({
                "timestamp": time.time(),
                "proxy": proxy,
                "status": "success" if ok else "failed"
            })

        except Exception as e:
            TOOL_STATUS["log"].append(f"❌ Error: {e}")
            append_result({
                "timestamp": time.time(),
                "proxy": proxy,
                "status": "error",
                "error": str(e)
            })

        time.sleep(1)

    TOOL_STATUS["running"] = False
    TOOL_STATUS["log"].append("Tool stopped")

# ================== FLASK API ==================

@app.route("/")
def index():
    return render_template("index.html", settings=SETTINGS)

@app.route("/settings", methods=["GET", "POST"])
def settings():
    global SETTINGS
    if request.method == "POST":
        data = request.json
        SETTINGS["delay"] = int(data.get("delay", SETTINGS["delay"]))
        SETTINGS["headless"] = bool(data.get("headless", SETTINGS["headless"]))
        return jsonify({"status": "saved"})
    return jsonify(SETTINGS)

@app.route("/start", methods=["POST"])
def start():
    if TOOL_STATUS["running"]:
        return jsonify({"status": "already running"})

    threading.Thread(target=tool_worker, daemon=True).start()
    return jsonify({"status": "started"})

@app.route("/stop", methods=["POST"])
def stop():
    TOOL_STATUS["running"] = False
    return jsonify({"status": "stopping"})

@app.route("/status")
def status():
    return jsonify(TOOL_STATUS)

@app.route("/proxies")
def get_proxies():
    proxies = []
    if os.path.exists(PROXY_FILE):
        with open(PROXY_FILE, "r", encoding="utf-8") as f:
            proxies = json.load(f)

    results = []
    if os.path.exists(RESULT_FILE):
        with open(RESULT_FILE, "r", encoding="utf-8") as f:
            results = json.load(f)

    result_map = {}
    for r in results:
        p = r.get("proxy")
        if p:
            result_map[p] = r

    for p in proxies:
        p["result"] = result_map.get(p.get("proxy"), {})

    return jsonify(proxies)

@app.route("/proxy", methods=["POST"])
def save_proxy():
    data = request.get_json()
    raw = data.get("proxies", "")

    proxies = []
    for line in raw.splitlines():
        line = line.strip()
        if line:
            proxies.append({
                "proxy": line,
                "status": "idle"
            })

    with open(PROXY_FILE, "w", encoding="utf-8") as f:
        json.dump(proxies, f, ensure_ascii=False, indent=2)

    return jsonify({"ok": True, "count": len(proxies)})


# ================== MAIN ==================
if __name__ == "__main__":
    app.run(debug=True)
