import os
import time
import sys
import smtplib
import json
from typing import Any
from email.mime.text import MIMEText
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from bs4 import BeautifulSoup
from dotenv import load_dotenv
load_dotenv()

# LCD Display

LCD_AVAILABLE = True
if LCD_AVAILABLE:
    sys.path.append("/home/dani/freenove/Freenove_Kit/Code/Python_GPIOZero_Code/20.1.1_I2CLCD1602")
    sys.path.append("/app/app/Freenove_Kit/Code/Python_GPIOZero_Code/20.1.1_I2CLCD1602")
    import smbus2
    from LCD1602 import CharLCD1602

    lcd1602 = CharLCD1602()
    lcd1602.init_lcd()
else:
    class DummyLCD1602:
        def init_lcd(self):
            pass
        def clear(self):
            pass
        def write(self, row, col, text):
            pass

    lcd1602 = DummyLCD1602()

def lcd_display(line1,line2):
    lcd1602.clear()
    lcd1602.write(0, 0, line1)
    lcd1602.write(0, 1, line2)

def lcd_destroy():
    lcd1602.clear()

# Startseite des Buchungsportals
START_URL = "https://termine.crossing.de/319833962/Appointment/Index/1"
PREFERRED_LOCATION_ID = "997" # 997/320 Ludwigsburg/Besigheim
CHECK_INTERVAL_SECONDS = 60  # Prüfintervall: 1 Minute
AUTO_BOOK = False  # Auf False setzen, wenn Sie nur benachrichtigt werden wollen
ALARM_ACTIVE = False  # Auf False setzen, wenn kein Warnton gewünscht ist

# -------------------------------------------------------------
# E-MAIL KONFIGURATION (Lokal auf Ihrem PC)
# -------------------------------------------------------------
EMAIL_SENDER = os.getenv("EMAIL_SENDER", "IhreAbsenderAdresse@gmail.com")      # Ihre Gmail-Adresse
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "Ihr16StelligesAppPasswort")      # Ihr Google App-Passwort (ohne Leerzeichen)
EMAIL_RECEIVER = os.getenv("EMAIL_RECEIVER", "IhreAbsenderAdresse@gmail.com")  # Ihre Empfänger-Adresse (kann dieselbe sein)
# -------------------------------------------------------------

def play_alarm():
    """Erzeugt einen lauten Warnton auf Ihrem PC."""
    for _ in range(8):
        if sys.platform == "win32":
            import winsound
            winsound.Beep(1500, 400)
        else:
            print("\a", end="", flush=True)
        time.sleep(0.3)

def send_email_notification(subject, body):
    """Sendet eine E-Mail-Benachrichtigung."""
    if EMAIL_SENDER == "IhreAbsenderAdresse@gmail.com" or EMAIL_PASSWORD == "Ihr16StelligesAppPasswort":
        print("⚠️ E-Mail nicht konfiguriert. Bitte tragen Sie Ihre Daten im Skript ein!")
        return

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = EMAIL_SENDER
    msg["To"] = EMAIL_RECEIVER

    try:
        print("Sende E-Mail...")
        server = smtplib.SMTP("smtp.gmail.com", 587)
        server.starttls()
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, EMAIL_RECEIVER, msg.as_string())
        server.quit()
        print("📧 E-Mail erfolgreich gesendet!")
    except Exception as e:
        print(f"Fehler beim E-Mail-Versand: {e}")

def run_navigation_and_check():
    chrome_options = Options()

    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    
    driver = webdriver.Chrome(options=chrome_options)
    wait = WebDriverWait(driver, 15)

    try:
        # === SCHRITT 1: STARTSEITE AUFRUFEN & DIENSTLEISTUNG WÄHLEN ===
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Lade Startseite und analysiere freie Zeitfenster")
        driver.get(START_URL)
        
        try:
            cookie_btn = wait.until(EC.presence_of_element_located((By.XPATH, "//button[contains(text(), 'Einverstanden') or contains(text(), 'Akzeptieren') or contains(text(), 'Zustimmen')]")))
            driver.execute_script("arguments[0].click();", cookie_btn)
            time.sleep(1)
        except Exception:
            pass

        # Dienstleistung "+" anklicken (concern-119)
        plus_button = wait.until(EC.presence_of_element_located((By.XPATH, "//button[@data-type='plus' and @data-field='concern-119']")))
        driver.execute_script("arguments[0].click();", plus_button)
        time.sleep(1)

        # Weiter zur Standortauswahl
        standort_waehlen_btn = wait.until(EC.presence_of_element_located((By.XPATH, "//a[contains(@class, 'btn-next') or contains(text(), 'Standort auswählen')]")))
        driver.execute_script("arguments[0].click();", standort_waehlen_btn)
        time.sleep(2)

        # === SCHRITT 2: DROP-DOWN "FAHRERLAUBNIS" WÄHLEN ===
        select_element = wait.until(EC.presence_of_element_located((By.ID, "customerID")))
        dropdown = Select(select_element)
        dropdown.select_by_value(PREFERRED_LOCATION_ID)
        time.sleep(2)

        # === SCHRITT 3: WEITER ZUR DATUMSAUSWAHL ===
        datum_auswahl_btn = wait.until(EC.presence_of_element_located((By.ID, "submitButton")))
        driver.execute_script("arguments[0].click();", datum_auswahl_btn)
        time.sleep(4)

        # === SCHRITT 4: KALENDER ANALYSIEREN ===
        soup = BeautifulSoup(driver.page_source, 'html.parser')
        time_buttons = soup.find_all('button', class_='btn-time-selector')
        
        available_slots = []
        for button in time_buttons:
            is_success = 'btn-success' in (button.get('class') or [])
            is_disabled = button.has_attr('disabled')
            
            if is_success and not is_disabled: 
                slot_time_str = button.get('value', button.text.strip())
                available_slots.append(slot_time_str)
        
        if not available_slots:
            print(f"[{datetime.now().strftime('%H:%M:%S')}] Keine freien Termine (alle rot/deaktiviert).")
            lcd_display(f"[{datetime.now().strftime('%H:%M:%S')}]", "Keine Termine")
            return False

        # === TERMINE GEFUNDEN! ===
        print(f"\n🎉 TREFFER: {len(available_slots)} freie(r) Termin(e) gefunden!")
        for slot in available_slots:
            print(f"   👉 {slot}")
        lcd_display(f"[{datetime.now().strftime('%H:%M:%S')}]", "Termin gefunden!!!")

        # Finde den frühesten Termin heraus:
        # Datumsformat: "DD.MM.YYYY HH:MM:SS" (z.B. "18.12.2026 08:45:00")
        earliest_slot_str = min(available_slots, key=lambda d: datetime.strptime(d, "%d.%m.%Y %H:%M:%S"))
        print(f"Der früheste Termin ist: {earliest_slot_str}")

        if not AUTO_BOOK:
            # Nur Benachrichtigung
            if ALARM_ACTIVE:
                play_alarm()
            subject = "⚠️ Freier Termin im Landratsamt Ludwigsburg!"
            body = f"Hallo,\n\nes wurden freie Termine zur Abholung Ihres Führerscheins gefunden!\n\n"
            body += "Folgende Uhrzeiten sind aktuell buchbar:\n"
            for slot in available_slots:
                body += f" - 🗓️ {slot}\n"
            body += f"\n👉 Schnell sein! Direkt-Link zum Buchen: {START_URL}\n\nViele Grüße,\nDein Termin-Checker-Bot"
            send_email_notification(subject, body)
            return True

        # === SCHRITT 5: AUTOMATISCHE BUCHUNG STARTEN ===
        print(f"Starte Buchungsprozess für: {earliest_slot_str}...")
        
        # Den Button des frühesten Termins per XPath im Browser finden und anklicken
        earliest_button = wait.until(EC.presence_of_element_located((By.XPATH, f"//button[@value='{earliest_slot_str}']")))
        driver.execute_script("arguments[0].click();", earliest_button)
        time.sleep(3)

        # === SCHRITT 6: FORMULAR AUSFÜLLEN ===
        print("Fülle Kontaktdaten aus...")
        
        first_name_input = wait.until(EC.presence_of_element_located((By.ID, "FirstName")))
        first_name_input.clear()
        first_name_input.send_keys(os.getenv("FIRST_NAME", ""))

        last_name_input = driver.find_element(By.ID, "LastName")
        last_name_input.clear()
        last_name_input.send_keys(os.getenv("LAST_NAME", ""))

        email_input = driver.find_element(By.ID, "Email")
        email_input.clear()
        email_input.send_keys(os.getenv("EMAIL", ""))

        phone_input = driver.find_element(By.ID, "Phone")
        phone_input.clear()
        phone_input.send_keys(os.getenv("PHONE", ""))

        # DSGVO-Checkbox anklicken
        print("Bestätige DSGVO-Richtlinien...")
        dsgvo_checkbox = driver.find_element(By.ID, "DSGVO")
        driver.execute_script("arguments[0].click();", dsgvo_checkbox)
        time.sleep(1)

        # Buchungs-Button absenden
        print("Sende Buchung ab!")
        buchungs_submit_btn = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@type='submit' and contains(@class, 'btn-success') and @value='Diesen Termin buchen']")))
        driver.execute_script("arguments[0].click();", dsgvo_checkbox) # Sicherstellen, dass angehakt
        driver.execute_script("arguments[0].click();", buchungs_submit_btn)
        time.sleep(5) # Warten auf Bestätigungsseite

        # Erfolgs-E-Mail senden
        subject = f"✅ ERFOLG: Termin am {earliest_slot_str} wurde für Sie gebucht!"
        body = f"Hallo Akos,\n\nder Termin-Checker-Bot hat soeben erfolgreich folgenden Termin für Sie gebucht:\n\n🗓️ {earliest_slot_str}\n\nBitte prüfen Sie Ihr Postfach auf die offizielle Bestätigung des Landratsamtes.\n\nViele Grüße,\nDein Buchungs-Bot"
        send_email_notification(subject, body)
        if ALARM_ACTIVE:
            play_alarm()

        print("=== BUCHUNG ERFOLGREICH ABGESCHLOSSEN! BEENDE SKRIPT ===")
        sys.exit(0) # Beendet das Skript vollständig

    except SystemExit:
        # Gewolltes Beenden bei Erfolg abfangen
        raise
    except Exception as e:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Fehler im Ablauf: {e}")
        return False
    finally:
        driver.quit()

if __name__ == "__main__":
    print("====================================================")
    print("       BUCHUNGS-BOT (LUDWIGSBURG) GESTARTET         ")
    print("====================================================")
    print(f"Prüfung läuft alle {CHECK_INTERVAL_SECONDS} Sekunden.")
    print(f"Automatische Buchung ist: {'AKTIVIERT' if AUTO_BOOK else 'DEAKTIVIERT'}")
    print("Beenden mit: STRG + C\n")
    
    try:
        while True:
            found = run_navigation_and_check()
            if found and not AUTO_BOOK:
                # Ohne Auto-Book nach einem Fund 10 Min pausieren
                print("Warte 10 Minuten bis zur nächsten Abfrage...")
                time.sleep(600)
            else:
                time.sleep(CHECK_INTERVAL_SECONDS)
    except KeyboardInterrupt:
        print("\nÜberwachung durch Benutzer beendet.")
        lcd_destroy()