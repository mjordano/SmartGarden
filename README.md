# Smart Garden (Pametna Bašta) 🌿🤖

[cite_start]**Smart Garden** is an IoT (Internet of Things) system designed for the intelligent management, automation, and monitoring of microclimatic conditions in indoor spaces, greenhouses, or gardens[cite: 7]. [cite_start]The primary objective of the system is to provide precise, real-time insights into the status of the plant and its surrounding environment, alongside immediate alerts during critical situations to ensure optimal growth conditions[cite: 8].

---

## 🛠️ Architecture and Functionalities

[cite_start]The system is built on a dual-layer architecture featuring a **hardware layer** (an Arduino Uno that collects sensor data and manages local hardware alerts) and a **software layer** (a Raspberry Pi running a Flask web server to process, visualize, and persist data)[cite: 20, 23, 28, 30].

### Key Features:
* [cite_start]**Real-Time Monitoring:** Continuous tracking of temperature, air humidity, soil moisture, ambient light intensity, and the presence of flammable or toxic gases[cite: 11].
* [cite_start]**Local Visual Display (LCD):** A 1602 LCD screen equipped with an I2C adapter automatically cycles through data pages every 3 seconds using non-blocking code (`millis()`) to eliminate screen flickering[cite: 12, 66].
* [cite_start]**Intelligent Alerts:** A multi-tiered audio-visual alarm system that triggers specific buzzer frequencies and fixed display messages based on the severity of the environmental threat[cite: 13, 14, 15, 16].
* [cite_start]**Web Dashboard:** A multithreaded Flask application that dynamically updates live charts and calculates solar radiation in $W/m^{2}$[cite: 18, 161].

---

## 📐 Hardware Specifications (Components)

| Component Name | Description | Quantity |
| :--- | :--- | :--- |
| **Arduino Uno** | [cite_start]Main microcontroller for data acquisition and hardware control[cite: 21]. | [cite_start]1 [cite: 21] |
| **Raspberry Pi B3** | [cite_start]Runs the Flask server, hosts the database, and processes serial data[cite: 23, 161]. | [cite_start]1 [cite: 23] |
| **DHT11 Sensor** | [cite_start]Measures ambient temperature and air humidity[cite: 22]. | [cite_start]1 [cite: 22] |
| **YL-69 Sensor** | [cite_start]Measures soil moisture levels[cite: 22]. | [cite_start]1 [cite: 22] |
| **MQ6 Sensor** | [cite_start]Detects smoke, flammable gases, and monitors general air quality[cite: 22]. | [cite_start]1 [cite: 22] |
| **BH1750 Sensor** | [cite_start]Measures ambient light intensity (Lux)[cite: 23]. | [cite_start]1 [cite: 23] |
| **LCD 1602 + I2C** | [cite_start]16-character, 2-row liquid crystal display with a blue LED backlight[cite: 22, 23]. | [cite_start]1 [cite: 22, 23] |
| **Buzzer** | [cite_start]Hardware acoustic alarm module[cite: 22]. | [cite_start]1 [cite: 22] |
| **Breadboard & Jumpers**| [cite_start]Used for prototyping and connecting electronic components[cite: 21]. | [cite_start]1 [cite: 21] |

---

## 🚦 Operational Scenarios & Alarm Logic

[cite_start]The system utilizes a strict safety hierarchy where **gas leak detection acts as an Absolute Priority** and overrides all other operational states[cite: 52].

### 1. Normal Operation (Stable System)
* [cite_start]**Condition:** Temperature $\le 35^{\circ}C$, Gas Level $\le 600$, and Soil Moisture $\le 780$ (raw value)[cite: 27].
* [cite_start]**Behavior:** The buzzer remains silent[cite: 28]. [cite_start]The LCD cycles through 3 distinct information pages (Temp & Humidity / Soil & Gas / Light Intensity) every 3 seconds[cite: 28, 144, 149, 154]. [cite_start]Data is transmitted via the serial port every 2 seconds[cite: 29].

### 2. Dry Soil (Watering Needed)
* [cite_start]**Condition:** Soil moisture value exceeds the threshold of 780[cite: 32].
* [cite_start]**Behavior:** The moment the dry threshold is crossed, the buzzer emits **a single** sharp acoustic alert (600Hz tone for 300ms) and then "locks" to avoid continuous disturbance[cite: 33, 34]. [cite_start]The LCD stops rotating and freezes on a flashing warning: `"PAZNJA! TREBA POLITI!"`[cite: 34, 35]. [cite_start]The Arduino automatically increases the serial data transmission rate to every 500ms[cite: 36].
* [cite_start]**Reset:** The alarm resets automatically once the plant is watered and the sensor value falls below 600[cite: 17, 39].

### 3. Thermal Stress (High Temperature)
* [cite_start]**Condition:** Ambient temperature exceeds $35.0^{\circ}C$ while gas levels remain normal[cite: 45].
* [cite_start]**Behavior:** The LCD clears previous data and displays: `"ALARM! --- PREVRUCE: XX.XC"`[cite: 46]. [cite_start]The buzzer continuously emits long, high-pitched alert tones (1500Hz every 500ms) until the temperature drops back into the safe zone[cite: 47].

### 4. Critical Life Hazard (Gas Leak / Smoke) 🔥⚠️
* [cite_start]**Condition:** The MQ sensor registers a gas level above 600[cite: 52].
* [cite_start]**Behavior (ABSOLUTE PRIORITY):** The system immediately interrupts all active cycles[cite: 53]. [cite_start]The LCD locks onto `"!!! OPASNOST !!! GAS U VAZDUHU!"`[cite: 53]. [cite_start]The buzzer mimics a **police siren** by rapidly alternating between 1200Hz and 800Hz without interruption[cite: 54].

### 5. DHT Sensor Failure (Component Malfunction)
* [cite_start]**Condition:** The DHT11 sensor loses contact or begins sending `NaN` (Not a Number) readings[cite: 58].
* [cite_start]**Behavior:** The Arduino flags the invalid data, halts secondary sensor polling, displays `"Senzor greska!"` on the LCD, and streams a single keyword over the serial connection: `"Error"`[cite: 59, 60]. [cite_start]The Flask background script detects the `startswith("Error")` flag, ignores the packet to prevent polluting the SQLite database with corrupt rows, and maintains the last known healthy reading on the web dashboard[cite: 61, 62, 63].

---

## 💻 Software & Data Architecture

[cite_start]The backend infrastructure leverages a **multi-threaded Python Flask application**[cite: 161]:

1. [cite_start]**Serial Communication Thread:** Continuously listens to the designated serial port (e.g., `/dev/ttyACM0`), parses raw data, validates measurement boundaries (e.g., confirming temperature falls between $-40^{\circ}C$ and $85^{\circ}C$), converts Lux into solar radiation ($W/m^2 = \text{Lux} \times 0.0079$), and logs the entries to the database[cite: 170, 173, 238, 241].
2. [cite_start]**Web Application Thread:** Runs the core Flask server, renders the browser dashboard interface, and exposes internal JSON API endpoints[cite: 161, 165, 244, 245, 246].

[cite_start]A specific `time.sleep(0.5)` serial timeout defense is implemented within the Python script[cite: 49, 162]. [cite_start]This guarantees that prolonged hardware alarm delays on the Arduino do not block or freeze the main web server threads[cite: 48, 162].

### 🗄️ Database Schema (SQLite)
[cite_start]Data is structured inside `iot_baza.db` within the `ocitavanja` table using the following architecture[cite: 169, 193]:
* [cite_start]`id` (INTEGER, Primary Key Auto-increment) [cite: 195, 197]
* [cite_start]`vreme` (DATETIME, Defaults to Current Timestamp) [cite: 196, 197]
* [cite_start]`temperatura` (REAL) [cite: 198]
* [cite_start]`vlaga_vazduha` (REAL) [cite: 199]
* [cite_start]`vlaga_zemljista` (INTEGER) [cite: 200]
* [cite_start]`nivo_gasa` (INTEGER) [cite: 201]
* [cite_start]`svetlost_lux` (REAL) [cite: 203]
* [cite_start]`prisustvo_svetlosti` (TEXT) – Evaluates to `"Da"` or `"Ne"` based on a 30 lx threshold [cite: 172, 204, 241]
* [cite_start]`sunceva_radijacija` (REAL) – Calculated solar radiation metrics [cite: 205, 241]

---

## 🚀 Setup and Deployment

### Hardware Assembly
1. [cite_start]Connect the sensors to the Arduino Uno following the pin definitions declared in the source code (`DHTPIN = 2`, `SOIL_PIN = A0`, `MQ_PIN = A1`, `buzzerPin = 8`)[cite: 68].
2. [cite_start]Connect the Arduino Uno to your host deployment computer (e.g., Raspberry Pi) using a standard USB interface cable[cite: 60].

### Deploying the Flask Server
1. Ensure the required Python libraries are installed on the host system:
   ```bash
   pip install flask pyserial
Run the main server application script:Bashpython app.py
The script will automatically initialize the local SQLite database if it doesn't exist and expose the dashboard service at http://localhost:5000 or the device's local network IP.  🔌 API EndpointsGET / - Renders the main graphical user interface displaying current metrics and performance history.  GET /api/trenutno - Returns a JSON payload containing the most recent sensor read along with a computed textual health evaluation status.  GET /api/istorija - Serves a JSON array containing the historical log of the last 50 data points for live chart charting.  --- 

*(Note: If your main Python file is named something other than `app.py`, remember to adjust that filename in the execution steps!)*
