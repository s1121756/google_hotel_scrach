# -*- coding: utf-8 -*-
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.service import Service
from bs4 import BeautifulSoup
import time
import json
import re
from datetime import datetime, timedelta

# ==========================================
# 1. 設定區
# ==========================================
OUTPUT_FILE = "誠品行旅_評論.json"
CHROME_PATH = r"C:\Users\user\AppData\Local\Google\Chrome\Application\chrome.exe"
DRIVER_PATH = r"C:\Users\user\Desktop\新專題\chromedriver.exe"

SCROLL_TIMES = 5000          
MAX_EXPECTED_REVIEWS = 2300  

def calculate_estimated_date(date_text):
    if not date_text: return ""
    clean_text = date_text.split('(')[0].strip().split('\n')[0].strip()
    now = datetime.now()
    match = re.search(r'\d+', clean_text)
    if not match: return now.strftime("%Y-%m-%d")
    num = int(match.group())
    try:
        if "年" in clean_text: target_date = now - timedelta(days=num * 365)
        elif "個月" in clean_text or "月" in clean_text: target_date = now - timedelta(days=num * 30)
        elif "週" in clean_text or "星期" in clean_text: target_date = now - timedelta(weeks=num)
        elif "天" in clean_text or "日" in clean_text: target_date = now - timedelta(days=num)
        else: target_date = now
        return target_date.strftime("%Y-%m-%d")
    except: return ""

options = webdriver.ChromeOptions()
options.add_argument("--lang=zh-TW")
options.add_argument("--start-maximized")
options.add_argument("--disable-blink-features=AutomationControlled")
options.binary_location = CHROME_PATH

service = Service(executable_path=DRIVER_PATH)
driver = webdriver.Chrome(service=service, options=options)

final_html_snapshot = ""

try:
    driver.get("https://www.google.com/maps") 
    print("=" * 50)
    print("請手動操作至「評論」分頁，確認後按 Enter 開始...")
    input("=" * 50 + "\n")

    try:
        sort_btn = driver.find_element(By.CSS_SELECTOR, "button[aria-label*='排序']")
        driver.execute_script("arguments[0].click();", sort_btn)
        time.sleep(1.5)
        newest_option = driver.find_element(By.XPATH, "//div[contains(text(), '最新')]")
        driver.execute_script("arguments[0].click();", newest_option)
        time.sleep(3) 
    except: pass

    previous_count = 0
    try:
        for i in range(SCROLL_TIMES):
            final_html_snapshot = driver.page_source
            
            # 自動展開全文
            if i % 5 == 0:
                try:
                    more_btns = driver.find_elements(By.CSS_SELECTOR, "button[aria-label*='全文'], button[aria-label*='更多'], button[aria-label*='原文']")
                    for btn in more_btns[-10:]:
                        if btn.is_displayed():
                            driver.execute_script("arguments[0].click();", btn)
                except: pass

            current_reviews = driver.find_elements(By.CLASS_NAME, "jftiEf")
            current_count = len(current_reviews)
            if current_count >= MAX_EXPECTED_REVIEWS: break

            driver.execute_script("""
                var div = document.querySelector('div[role="main"] div[tabindex="-1"]');
                if (div) { div.scrollTop = div.scrollHeight; }
            """)
            
            if current_count == previous_count:
                driver.execute_script("""
                    var div = document.querySelector('div[role="main"] div[tabindex="-1"]');
                    if (div) { div.scrollTop -= 200; setTimeout(() => { div.scrollTop = div.scrollHeight; }, 100); }
                """)
                time.sleep(1.5)
            else:
                previous_count = current_count
                time.sleep(2.0) 
            
            if i % 10 == 0: print(f"   目前偵測到 {current_count} 則...")

    except KeyboardInterrupt:
        print("\n🛑 偵測到中斷！正在解析存檔...")

    soup = BeautifulSoup(final_html_snapshot, 'html.parser')
    items = soup.find_all("div", class_="jftiEf")
    reviews = []
    seen_fingerprints = set()

    for item in items:
        try:
            author_el = item.find("div", class_="d4r55")
            author = author_el.get_text().strip() if author_el else "匿名"

            text_el = item.find("span", class_="wiI7pd") or item.find("div", class_="MyEned")
            text = text_el.get_text().strip() if text_el else ""
            if text.endswith("更多"): text = text[:-2].strip()

            date_el = item.find("span", class_="xRkPPb") or item.find("span", class_="rsqaWe")
            date_raw = date_el.get_text().strip() if date_el else ""
            date_formatted = calculate_estimated_date(date_raw)

            fingerprint = f"{author}_{date_formatted}_{text[:20]}"
            if fingerprint in seen_fingerprints: continue
            seen_fingerprints.add(fingerprint)

            rating_el = item.find("span", class_="fontBodyLarge fzvQIb")
            rating = 0
            if rating_el:
                r_text = rating_el.get_text().strip()
                rating = int(r_text.split("/")[0]) if "/" in r_text else int(r_text[0])

            # 🌟 修正後的平台抓取邏輯
            platform = "Google"
            platform_el = item.find("span", class_="qmhsmd") or item.find("div", class_="qmhsmd")
            if platform_el:
                p_text = platform_el.get_text().strip()
                if p_text: platform = p_text

            photos = 0
            try:
                photo_btns = item.find_all("button", class_="Tya61d")
                photos = len(photo_btns)
                if photos > 0:
                    last_txt = photo_btns[-1].get_text().strip()
                    if "+" in last_txt:
                        extra = re.search(r'\d+', last_txt)
                        if extra: photos = (photos - 1) + int(extra.group())
            except: photos = 0

            reviews.append({
                "飯店名稱": "誠品行旅",
                "評論ID": author,
                "評論分數": rating,
                "評論內容": text,
                "評論日期": date_formatted,
                "哪個平台": platform,
                "圖片數量": photos,
                "是否有店家回覆": "是" if "業者" in item.get_text() else "否"
            })
        except: continue

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(reviews, f, ensure_ascii=False, indent=2)
    print(f"\n🎉 成功存儲 {len(reviews)} 筆評論。")

except Exception as e: print(f"❌ 錯誤: {e}")
finally:
    try: driver.quit()
    except: pass