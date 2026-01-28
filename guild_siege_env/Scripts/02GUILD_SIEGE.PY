# -*- coding: utf-8 -*-
import cv2
import numpy as np
import mss
import pytesseract
from PIL import Image, ImageOps
import time
import re
from rapidfuzz import fuzz, process

# Funzione per selezionare la regione del monitor manualmente con il mouse
def select_region_with_mouse(monitor_index):
    """Permette di selezionare una regione con il mouse sul monitor specifico."""
    with mss.mss() as sct:
        monitors = sct.monitors
        if monitor_index > len(monitors) - 1:
            raise ValueError("Monitor index out of range!")
        
        monitor = monitors[monitor_index]
        screenshot = sct.grab(monitor)
        img = np.array(screenshot)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        region = {"x1": 0, "y1": 0, "x2": 0, "y2": 0}
        selecting = [False]

        def mouse_callback(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:
                region["x1"], region["y1"] = x, y
                selecting[0] = True
            elif event == cv2.EVENT_MOUSEMOVE and selecting[0]:
                temp_img = img.copy()
                cv2.rectangle(temp_img, (region["x1"], region["y1"]), (x, y), (0, 255, 0), 2)
                cv2.imshow("Seleziona la regione", temp_img)
            elif event == cv2.EVENT_LBUTTONUP:
                region["x2"], region["y2"] = x, y
                selecting[0] = False
                cv2.destroyWindow("Seleziona la regione")

        cv2.imshow("Seleziona la regione", img)
        cv2.setMouseCallback("Seleziona la regione", mouse_callback)
        cv2.waitKey(0)

        x1, y1 = region["x1"], region["y1"]
        x2, y2 = region["x2"], region["y2"]
        return (x1, y1, x2, y2)

# Funzione per catturare la regione del monitor
def capture_monitor_region(monitor_index, region):
    """Cattura una regione specifica di un monitor."""
    with mss.mss() as sct:
        monitors = sct.monitors
        if monitor_index > len(monitors) - 1:
            raise ValueError("Monitor index out of range!")
        
        monitor = monitors[monitor_index]
        region_to_capture = {
            "top": monitor["top"] + region[1],
            "left": monitor["left"] + region[0],
            "width": region[2] - region[0],
            "height": region[3] - region[1],
        }
        
        screenshot = sct.grab(region_to_capture)
        return screenshot

# Funzione per confrontare due immagini
def images_are_similar(img1, img2, threshold=0.95):
    """Confronta due immagini e restituisce True se sono simili, altrimenti False."""
    img1_gray = cv2.cvtColor(np.array(img1), cv2.COLOR_BGR2GRAY)
    img2_gray = cv2.cvtColor(np.array(img2), cv2.COLOR_BGR2GRAY)

    diff = cv2.absdiff(img1_gray, img2_gray)
    non_zero_count = np.count_nonzero(diff)
    total_pixels = diff.size
    similarity = 1 - (non_zero_count / total_pixels)

    return similarity >= threshold

# Funzione per monitorare continuamente la regione
def monitor_screen_with_region(monitor_index, region, interval=1, time_threshold=5):
    """Monitora continuamente una regione specifica con un controllo basato sul tempo."""
    gilde = {}
    previous_screenshot = None
    last_event_time = 0
    processed_events = set()  # Per evitare eventi duplicati

    while True:
        try:
            current_time = time.time()
            screenshot = capture_monitor_region(monitor_index, region)

            if previous_screenshot is None or not images_are_similar(previous_screenshot, screenshot):
                extracted_text = process_screenshot(screenshot)

                if extracted_text:
                    gilde = process_text(extracted_text, gilde, processed_events)
                    print_gilde_lives_in_console(gilde)
                    last_event_time = current_time

                previous_screenshot = screenshot

            time.sleep(interval)
        
        except KeyboardInterrupt:
            print("Monitoraggio interrotto.")
            break

# Funzione per processare lo screenshot e estrarre il testo
def process_screenshot(screenshot):
    """Processa lo screenshot per OCR."""
    image = Image.frombytes("RGB", screenshot.size, screenshot.rgb)
    gray_image = ImageOps.grayscale(image)

    text = pytesseract.image_to_string(gray_image)
    text = clean_extracted_text(text)
    return text

# Funzione per pulire il testo estratto
def clean_extracted_text(text):
    """Applica correzioni al testo estratto dall'OCR."""
    corrections = {
        "{": "[",
        "paints": "points",
    }

    for wrong, correct in corrections.items():
        text = text.replace(wrong, correct)

    return text

# Funzione per estrarre informazioni dal testo
def process_text(text, gilde, processed_events):
    """Estrai informazioni dal testo catturato e aggiorna le vite delle gilde."""
    pattern = r"\[([^\]]+)\]\s*\[([^\]]+)\]\s+has\s+killed\s*\[([^\]]+)\]\s*\[([^\]]+)\].*?(\d+)\s+points?"
    matches = re.findall(pattern, text)

    if not matches:
        print("Nessuna corrispondenza trovata.")

    for match in matches:
        gilda_attaccante, giocatore_attaccante, gilda_vittima, giocatore_vittima, punti_guadagnati = match

        event_key = f"{gilda_attaccante}-{giocatore_attaccante}-{gilda_vittima}-{giocatore_vittima}-{punti_guadagnati}"
        if event_key in processed_events:
            continue

        processed_events.add(event_key)
        print(f"{giocatore_attaccante} ({gilda_attaccante}) ha ucciso {giocatore_vittima} ({gilda_vittima}) e ha guadagnato {punti_guadagnati} punti")

        if gilda_attaccante not in gilde:
            gilde[gilda_attaccante] = 150
        if gilda_vittima not in gilde:
            gilde[gilda_vittima] = 150

        gilde = aggiorna_vite_gilde(gilde, gilda_vittima)

    return gilde

# Funzione per aggiornare le vite delle gilde
def aggiorna_vite_gilde(gilde, gilda_vittima):
    """Aggiorna le vite della gilda vittima."""
    if gilda_vittima in gilde:
        gilde[gilda_vittima] -= 1
        if gilde[gilda_vittima] < 0:
            gilde[gilda_vittima] = 0
    return gilde

# Funzione per visualizzare le vite delle gilde nella console
def print_gilde_lives_in_console(gilde):
    """Visualizza lo stato delle gilde nella console in formato tabellare."""
    print("\nStato attuale delle gilde:")
    print(f"{'Gilda':<20} {'Vite':<5}")
    print("-" * 30)
    for gilda, vite in gilde.items():
        print(f"{gilda:<20} {vite:<5}")

# Esegui il monitoraggio della schermata
# Esegui il monitoraggio della schermata
monitor_index = 2  # Indice del monitor su cui monitorare
region = select_region_with_mouse(monitor_index)  # Seleziona la regione manualmente
print(f"Regione selezionata: {region}")

# Avvia il monitoraggio delle uccisioni
monitor_screen_with_region(monitor_index, region)



