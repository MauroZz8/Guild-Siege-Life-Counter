# -*- coding: utf-8 -*-
import cv2
import numpy as np
import mss
import pytesseract
from PIL import Image, ImageOps
import time
import re
from fuzzywuzzy import fuzz
from fuzzywuzzy import process

# Funzione per selezionare la regione del monitor manualmente con il mouse
def select_region_with_mouse(monitor_index):
    """Permette di selezionare una regione con il mouse sul monitor specifico."""
    with mss.mss() as sct:
        monitors = sct.monitors
        if monitor_index > len(monitors) - 1:
            raise ValueError("Monitor index out of range!")
        
        # Cattura tutto il monitor selezionato
        monitor = monitors[monitor_index]
        screenshot = sct.grab(monitor)
        img = np.array(screenshot)
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        # Variabili per selezione rettangolo
        region = {"x1": 0, "y1": 0, "x2": 0, "y2": 0}
        selecting = [False]

        def mouse_callback(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:  # Inizio selezione
                region["x1"], region["y1"] = x, y
                selecting[0] = True
            elif event == cv2.EVENT_MOUSEMOVE and selecting[0]:  # Durante il drag
                temp_img = img.copy()
                cv2.rectangle(temp_img, (region["x1"], region["y1"]), (x, y), (0, 255, 0), 2)
                cv2.imshow("Seleziona la regione", temp_img)
            elif event == cv2.EVENT_LBUTTONUP:  # Fine selezione
                region["x2"], region["y2"] = x, y
                selecting[0] = False
                cv2.destroyWindow("Seleziona la regione")

        # Mostra la finestra per selezione
        cv2.imshow("Seleziona la regione", img)
        cv2.setMouseCallback("Seleziona la regione", mouse_callback)
        cv2.waitKey(0)

        # Restituisci la regione selezionata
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
        
        # Ottieni la regione del monitor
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
def images_are_similar(img1, img2, threshold=0.9):
    """Confronta due immagini e restituisce True se sono simili, altrimenti False."""
    # Converte le immagini in scala di grigi
    img1_gray = cv2.cvtColor(np.array(img1), cv2.COLOR_BGR2GRAY)
    img2_gray = cv2.cvtColor(np.array(img2), cv2.COLOR_BGR2GRAY)

    # Calcola la differenza tra le due immagini
    diff = cv2.absdiff(img1_gray, img2_gray)
    
    # Calcola una soglia per decidere se le immagini sono abbastanza simili
    non_zero_count = np.count_nonzero(diff)
    total_pixels = diff.size
    similarity = 1 - (non_zero_count / total_pixels)

    # Se la somiglianza è maggiore della soglia, le immagini sono simili
    return similarity >= threshold

# Funzione per monitorare continuamente la regione
def monitor_screen_with_region(monitor_index, region, interval=1, time_threshold=5):
    """Monitora continuamente una regione specifica con un controllo basato sul tempo."""
    
    gilde = {}  # Dizionario per memorizzare le gilde con vite iniziali
    previous_screenshot = None  # Variabile per memorizzare lo screenshot precedente
    last_event_time = 0  # Tempo dell'ultimo evento processato
    
    while True:
        try:
            current_time = time.time()  # Tempo attuale
            screenshot = capture_monitor_region(monitor_index, region)

            # Esegui il controllo solo se è passato abbastanza tempo dall'ultimo evento
            if current_time - last_event_time >= time_threshold:
                # Se ci sono differenze significative tra lo screenshot corrente e quello precedente
                if previous_screenshot is None or not images_are_similar(previous_screenshot, screenshot):
                    gilde = process_screenshot(screenshot, gilde)
                    print_gilde_lives_in_console(gilde)  # Visualizza lo stato delle gilde nella console

                    # Registra il tempo dell'ultimo evento e salva lo screenshot attuale
                    last_event_time = current_time
                    previous_screenshot = screenshot

            # Attendi l'intervallo prima di monitorare nuovamente
            time.sleep(interval)
        
        except KeyboardInterrupt:
            print("Monitoraggio interrotto.")
            break

# Funzione per processare lo screenshot e estrarre le informazioni
def process_screenshot(screenshot, gilde):
    """Processa lo screenshot per OCR."""
    image = Image.frombytes("RGB", screenshot.size, screenshot.rgb)

    # Convertilo in scala di grigi
    gray_image = ImageOps.grayscale(image)
    
    # Estrai il testo usando pytesseract
    text = pytesseract.image_to_string(gray_image)
    
    # Pulizia del testo (sostituire errori comuni di OCR)
    text = text.replace("{", "[")  # Correggi `{` con `[`
    text = text.replace("paints", "points")  # Correggi "paints" con "points"
    
    print("Testo estratto:", text)  # Log di debug per vedere cosa viene estratto
    gilde = process_text(text, gilde)
    return gilde

# Funzione per estrarre informazioni dal testo
def process_text(text, gilde):
    """Estrai informazioni dal testo catturato e aggiorna le vite delle gilde."""
    # Pattern per estrarre le informazioni sul killer, la vittima e le gilde
    pattern = r"\[([^\]]+)\]\s*\[([^\]]+)\]\s+has\s+killed\s*\[([^\]]+)\]\s*\[([^\]]+)\].*?(\d+)\s+points?"
    
    matches = re.findall(pattern, text)
    
    if not matches:
        print("Nessuna corrispondenza trovata, utilizzo della logica fuzzy per recuperare il testo.")
        
        # Usa logica fuzzy per cercare un testo simile
        lines = text.split("\n")
        for line in lines:
            if fuzz.partial_ratio("has killed", line) > 80:  # Soglia di tolleranza
                print(f"Corrispondenza fuzzy trovata: {line}")
                # Prova a estrarre informazioni dalla linea fuzzy
                parsed_line = re.findall(pattern, line)
                if parsed_line:
                    matches.extend(parsed_line)

    for match in matches:
        gilda_attaccante = match[0]  # Gilda che ha ucciso
        giocatore_attaccante = match[1]
        gilda_vittima = match[2]  # Gilda che è stata uccisa
        giocatore_vittima = match[3]
        punti_guadagnati = int(match[4])

        # Stampa informazioni dell'uccisione
        print(f"{giocatore_attaccante} ({gilda_attaccante}) ha ucciso {giocatore_vittima} ({gilda_vittima}) e ha guadagnato {punti_guadagnati} punti.")

        # Aggiorna le vite della gilda vittima
        if gilda_vittima in gilde:
            gilde[gilda_vittima] -= 1
        else:
            gilde[gilda_vittima] = 2  # Valore iniziale se la gilda non è ancora nel dizionario

    return gilde

# Funzione per stampare lo stato delle vite delle gilde
def print_gilde_lives_in_console(gilde):
    """Mostra nella console lo stato attuale delle vite delle gilde."""
    print("\nSTATO VITE DELLE GILDE:")
    for gilda, lives in gilde.items():
        print(f"Gilda: {gilda}, Vite
