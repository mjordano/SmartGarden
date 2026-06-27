import sqlite3
import logging
from contextlib import contextmanager
from flask import Flask, render_template, jsonify
import serial
import threading
import time

DB_PATH = 'iot_baza.db'
SERIAL_PORT = '/dev/ttyACM0'
BAUD_RATE = 9600
LUX_PRAG = 30
LUX_U_W_M2 = 0.0079
ISTORIJA_LIMIT = 50

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[logging.StreamHandler()]
)
log = logging.getLogger(__name__)

app = Flask(__name__)

poslednje_ocitavanje = None
poslednje_ocitavanje_lock = threading.Lock()


@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def init_db():
    with get_db() as conn:
        conn.execute('''
            CREATE TABLE IF NOT EXISTS ocitavanja (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                vreme     DATETIME DEFAULT CURRENT_TIMESTAMP,
                temperatura       REAL,
                vlaga_vazduha     REAL,
                vlaga_zemljista   INTEGER,
                nivo_gasa         INTEGER,
                svetlost_lux      REAL,
                prisustvo_svetlosti TEXT,
                sunceva_radijacija  REAL
            )
        ''')
        conn.commit()
    log.info("Baza inicijalizovana.")


def snimi_u_bazu(temp, vlaga_vaz, vlaga_zem, gas, lux, prisustvo, radijacija):
    with get_db() as conn:
        conn.execute(
            '''INSERT INTO ocitavanja
               (temperatura, vlaga_vazduha, vlaga_zemljista, nivo_gasa,
                svetlost_lux, prisustvo_svetlosti, sunceva_radijacija)
               VALUES (?, ?, ?, ?, ?, ?, ?)''',
            (temp, vlaga_vaz, vlaga_zem, gas, lux, prisustvo, radijacija)
        )
        conn.commit()


def generisi_status_baste(temp, vlaga_zem, gas, lux):
    """Izračunava pametni status bašte na osnovu kombinacije svih senzora."""
    if gas and gas > 600:
        return "⚠️ Alarman nivo gasa!"
    if vlaga_zem and vlaga_zem > 700:
        return "🚿 Treba politi!"
    if lux is not None and lux < 100:
        return "☁️ Fali sunca!"
    if temp and temp > 38:
        return "🔥 Pretoplo je za biljke!"
    if temp and temp < 10:
        return "❄️ Prehladno je za biljke!"
    return "🌱 Sve je OK"


def ucitaj_sa_serije():
    global poslednje_ocitavanje
    while True:
        try:
            log.info(f"Pokušaj konekcije na {SERIAL_PORT}...")
            with serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=1) as ser:
                time.sleep(2)
                log.info("Serijska veza uspostavljena.")
                consecutive_timeouts = 0
                while True:
                    line = ser.readline().decode('utf-8', errors='ignore').strip()
                    
                    if not line:
                        consecutive_timeouts += 1
                        if consecutive_timeouts >= 15:
                            log.warning("Serijska veza je tiha već 15 sekundi. Pokušavam ponovno povezivanje...")
                            break
                        continue
                    
                    consecutive_timeouts = 0
                    
                    if line.startswith("Error"):
                        log.warning("Arduino je prijavio grešku sa senzorima (DHT11 greška).")
                        time.sleep(1)
                        continue

                    delovi = line.split(',')
                    if len(delovi) != 5:
                        log.warning(f"Neispravan format podataka (Očekivano 5, stiglo {len(delovi)}): '{line}'")
                        continue

                    try:
                        temp      = float(delovi[0])
                        vlaga_vaz = float(delovi[1])
                        vlaga_zem = int(delovi[2])
                        gas       = int(delovi[3])
                        lux       = float(delovi[4])
                    except ValueError as e:
                        log.warning(f"Greška pri konverziji podataka: {e} | Linija: '{line}'")
                        continue

                    if not (-40 <= temp <= 85):
                        log.warning(f"Temperatura {temp}°C je van validnog opsega (-40 do 85). Preskačem očitavanje.")
                        continue

                    prisustvo  = "Da" if lux > LUX_PRAG else "Ne"
                    radijacija = round(lux * LUX_U_W_M2, 2)

                    snimi_u_bazu(temp, vlaga_vaz, vlaga_zem, gas, lux, prisustvo, radijacija)

                    with poslednje_ocitavanje_lock:
                        poslednje_ocitavanje = {
                            "temperatura": temp,
                            "vlaga_vazduha": vlaga_vaz,
                            "vlaga_zemljista": vlaga_zem,
                            "nivo_gasa": gas,
                            "svetlost_lux": lux,
                            "prisustvo_svetlosti": prisustvo,
                            "sunceva_radijacija": radijacija,
                        }

                    log.info(f"Snimljeno: T={temp}°C Vh={vlaga_vaz}% Vz={vlaga_zem} Gas={gas} Lux={lux}")
                    time.sleep(2)

        except serial.SerialException as e:
            log.error(f"Serijska greška: {e}. Ponovni pokušaj za 10s...")
            time.sleep(10)
        except Exception as e:
            log.exception(f"Neočekivana greška u serijskoj niti: {e}")
            time.sleep(5)


@app.route('/')
def index():
    with get_db() as conn:
        trenutno  = conn.execute(
            "SELECT * FROM ocitavanja ORDER BY vreme DESC LIMIT 1"
        ).fetchone()
        istorija  = conn.execute(
            f"SELECT * FROM ocitavanja ORDER BY vreme DESC LIMIT {ISTORIJA_LIMIT}"
        ).fetchall()
    
    istorija_za_js = [list(r) for r in istorija]
    
    status_baste = "Nema očitavanja"
    if trenutno:
        status_baste = generisi_status_baste(trenutno[2], trenutno[4], trenutno[5], trenutno[6])
    
    return render_template('index.html', trenutno=trenutno, istorija=istorija, istorija_za_js=istorija_za_js, status_baste=status_baste)


@app.route('/api/trenutno')
def api_trenutno():
    with poslednje_ocitavanje_lock:
        data = poslednje_ocitavanje.copy() if poslednje_ocitavanje else None
    
    if data is None:
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM ocitavanja ORDER BY vreme DESC LIMIT 1"
            ).fetchone()
        if row:
            data = dict(row)
            
    if data:
        data["status_baste"] = generisi_status_baste(
            data.get("temperatura"), 
            data.get("vlaga_zemljista"), 
            data.get("nivo_gasa"), 
            data.get("svetlost_lux")
        )
        
    return jsonify(data or {})


@app.route('/api/istorija')
def api_istorija():
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT * FROM ocitavanja ORDER BY vreme DESC LIMIT {ISTORIJA_LIMIT}"
        ).fetchall()
    return jsonify([dict(r) for r in rows])


if __name__ == '__main__':
    init_db()
    t = threading.Thread(target=ucitaj_sa_serije, name="SerialThread", daemon=True)
    t.start()
    app.run(host='0.0.0.0', port=5000, debug=False)