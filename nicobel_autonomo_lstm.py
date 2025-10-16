import os, requests, csv, random, time, statistics
from datetime import datetime
import numpy as np
from tensorflow.keras.models import Sequential, load_model
from tensorflow.keras.layers import LSTM, Dense
from tensorflow.keras.utils import to_categorical

# 🗂️ Crear carpetas si no existen
for carpeta in ["datos", "bots", "memoria", "registros", "alertas", "ranking"]:
    os.makedirs(carpeta, exist_ok=True)

# 🔐 Telegram
TELEGRAM_TOKEN = "8449444481:AAHf9aaey5Sy-5tHfdi5NT5yDkSKBD6sxko"
TELEGRAM_CHAT_ID = "6245526310"

def enviar_alerta_telegram(mensaje):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    data = {"chat_id": TELEGRAM_CHAT_ID, "text": mensaje}
    try:
        requests.post(url, data=data)
    except Exception as e:
        print("Error Telegram:", e)

def registrar(texto):
    with open("registros/registro_evolutivo.txt", "a") as f:
        f.write(f"{datetime.now()} - {texto}\n")
# 📡 Binance
def par_binance_existe(simbolo):
    try:
        r = requests.get("https://api.binance.com/api/v3/exchangeInfo")
        return any(s["symbol"] == simbolo for s in r.json()["symbols"])
    except:
        return False

def descargar_binance(simbolo, inicio, fin, archivo):
    if not par_binance_existe(simbolo): return
    url = "https://api.binance.com/api/v3/klines"
    intervalo = "1d"
    limite = 1000
    precios = []
    inicio_ts = int(inicio.timestamp() * 1000)

    while True:
        params = {"symbol": simbolo, "interval": intervalo, "startTime": inicio_ts, "limit": limite}
        r = requests.get(url, params=params)
        datos = r.json()
        if not datos or isinstance(datos, dict): break
        for d in datos:
            precios.append(float(d[4]))
        inicio_ts = datos[-1][0] + 86400000
        if inicio_ts > int(fin.timestamp() * 1000): break
        time.sleep(0.2)

    with open(archivo, "w") as f:
        for p in precios: f.write(str(p) + "\n")

def cargar_precios_csv(ruta):
    try:
        with open(ruta, "r") as f:
            return [float(line.strip()) for line in f if line.strip()]
    except:
        return []
# 🧬 Subcolonia
class Subcolonia:
    def __init__(self, id, precios, estrategia=None):
        self.id = id
        self.precios = precios
        self.saldo = 100.0
        self.posicion = 0.0
        self.estrategia = estrategia if estrategia else [random.choice(["compra", "venta", "espera"]) for _ in range(10)]

    def evolucionar(self):
        for i in range(10, len(self.precios)):
            actual = self.precios[i]
            accion = self.estrategia[i % 10]
            if accion == "compra" and self.saldo >= actual:
                self.posicion += self.saldo / actual
                self.saldo = 0.0
            elif accion == "venta" and self.posicion > 0:
                self.saldo += self.posicion * actual
                self.posicion = 0.0
        if self.posicion > 0:
            self.saldo += self.posicion * self.precios[-1]
            self.posicion = 0.0

    def exportar(self, simbolo):
        nombre = f"bots/{simbolo}_bot{self.id}.txt"
        with open(nombre, "w") as f:
            f.write(f"Bot {self.id} - Saldo final: ${round(self.saldo,2)}\n")
            f.write("Estrategia: " + ",".join(self.estrategia) + "\n")

# 🧠 Guardar en memoria
def guardar_en_memoria(simbolo, id_bot, saldo, estrategia):
    with open("memoria/memoria_evolutiva.csv", "a") as f:
        f.write(f"{datetime.now()},{simbolo},{id_bot},{saldo},{','.join(estrategia)}\n")
# 🔮 Entrenar modelo LSTM
def entrenar_modelo_lstm():
    try:
        df = []
        with open("memoria/memoria_evolutiva.csv", "r") as f:
            for line in f:
                partes = line.strip().split(",")
                if len(partes) >= 14:
                    estrategia = partes[4:]
                    saldo = float(partes[3])
                    df.append((estrategia, saldo))
        if len(df) < 20: return None

        mapa = {"compra": 0, "venta": 1, "espera": 2}
        X_raw = [[mapa.get(a, 2) for a in e] for e, _ in df]
        X = to_categorical(X_raw, num_classes=3)
        X = np.array(X).reshape((len(X), 10, 3))
        y = np.array([s for _, s in df])

        model = Sequential()
        model.add(LSTM(64, input_shape=(10, 3)))
        model.add(Dense(32, activation='relu'))
        model.add(Dense(1))
        model.compile(optimizer='adam', loss='mse')
        model.fit(X, y, epochs=30, batch_size=16, verbose=0)
        model.save("memoria/modelo_lstm.h5")
        return model
    except:
        return None

# 🔮 Predicción
def predecir_saldo_lstm(modelo, estrategia):
    mapa = {"compra": 0, "venta": 1, "espera": 2}
    codificada = [mapa.get(a, 2) for a in estrategia]
    onehot = np.eye(3)[codificada].reshape((1, 10, 3))
    return modelo.predict(onehot)[0][0]
# 🚀 Simulación principal
inicio = datetime(2022, 1, 1)
fin = datetime.now()
criptos = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "ADAUSDT", "DOGEUSDT", "AVAXUSDT", "DOTUSDT", "MATICUSDT"]

from tensorflow.keras.models import load_model
modelo_lstm = load_model("memoria/modelo_lstm.h5")

for simbolo in criptos:
    registrar(f"🔍 Analizando {simbolo}...")
    ruta = f"datos/{simbolo}.txt"
    descargar_binance(simbolo, inicio, fin, ruta)
    precios = cargar_precios_csv(ruta)
    if len(precios) < 100: continue

    resultados_top = []
    for i in range(100):
        estrategia = [random.choice(["compra", "venta", "espera"]) for _ in range(10)]
        if modelo_lstm:
            predicho = predecir_saldo_lstm(modelo_lstm, estrategia)
            if predicho < 100: continue

        bot = Subcolonia(i, precios, estrategia)
        bot.evolucionar()
        bot.exportar(simbolo)
        resultados_top.append((i, bot.saldo, estrategia))

    if not resultados_top: continue

    top_bot = max(resultados_top, key=lambda x: x[1])
    guardar_en_memoria(simbolo, top_bot[0], top_bot[1], top_bot[2])
    registrar(f"✅ {simbolo}_bot{top_bot[0]} → ${round(top_bot[1],2)}")

    if top_bot[1] > 120:
        mensaje = f"🚀 {simbolo}_bot{top_bot[0]} superó los $120 → ${round(top_bot[1],2)}"
        enviar_alerta_telegram(mensaje)
        with open(f"alertas/alerta_{datetime.now().strftime('%Y%m%d_%H%M')}.txt", "w") as f:
            f.write(mensaje)

    with open("ranking/ranking_global.csv", "a") as f:
        f.write(f"{datetime.now()},{simbolo}_bot{top_bot[0]},{round(top_bot[1],2)}\n")
