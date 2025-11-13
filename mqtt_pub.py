# QUESTION 1.2
import paho.mqtt.client as mqtt
import time
import json
from sensor_simulator import Simulator
# Configuration MQTT
BROKER_ADDRESS = "localhost"  # Remplacer par l'IP de votre Raspberry
BROKER_PORT = 1890
TOPIC_SENSOR = "iot/sensor/temperature"

# Configuration du capteur
SENSOR_MEAN = 20  # Température moyenne en °C
SENSOR_STD_DEV = 5  # Écart-type
NUM_SAMPLES = 100  # Nombre de messages à publier
PUBLISH_INTERVAL = 1  # Intervalle en secondes entre les publications


def on_connect(client, userdata, flags, rc, properties=None):
    """Callback appelé lors de la connexion au broker"""
    if rc == 0:
        print("✓ Connecté au broker MQTT avec succès")
    else:
        print(f"✗ Échec de connexion, code: {rc}")


def on_publish(client, userdata, mid, reasonCode=None, properties=None):
    """Callback appelé après chaque publication"""
    print(f"  Message {mid} publié")


def publish_sensor_data():
    """
    Génère et publie périodiquement des données de capteur via MQTT
    """
    # Créer le client MQTT
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "SensorPublisher")
    client.on_connect = on_connect
    client.on_publish = on_publish
    
    # Connexion au broker
    try:
        print(f"Connexion au broker {BROKER_ADDRESS}:{BROKER_PORT}...")
        client.connect(BROKER_ADDRESS, BROKER_PORT, 60)
        client.loop_start()
        time.sleep(2)  # Attendre la connexion
    except Exception as e:
        print(f"Erreur de connexion: {e}")
        return
    
    # Créer le simulateur
    sim = Simulator(seed=12345, mean=SENSOR_MEAN, standard_deviation=SENSOR_STD_DEV)
    
    print(f"\n📡 Début de la publication sur le topic '{TOPIC_SENSOR}'")
    print(f"   Intervalle: {PUBLISH_INTERVAL}s, Nombre de messages: {NUM_SAMPLES}\n")
    
    # Publier les données périodiquement
    for i in range(NUM_SAMPLES):
        # Générer une nouvelle valeur
        value = sim.calculate_next_value()
        
        # Créer le message JSON
        message = {
            "sensor_id": "temp_sensor_01",
            "timestamp": time.time(),
            "value": round(value, 2),
            "unit": "celsius",
            "sequence": i
        }
        
        # Publier le message
        json_message = json.dumps(message)
        result = client.publish(TOPIC_SENSOR, json_message, qos=1)
        
        print(f"[{i+1}/{NUM_SAMPLES}] Publié: {value:.2f}°C (timestamp: {message['timestamp']:.2f})")
        
        # Attendre avant la prochaine publication
        time.sleep(PUBLISH_INTERVAL)
    
    print(f"\n✓ Publication terminée: {NUM_SAMPLES} messages envoyés")
    
    # Déconnexion
    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    publish_sensor_data()