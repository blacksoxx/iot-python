import paho.mqtt.client as mqtt
import time
import math
import random
import json
from sensor_simulator import Simulator

# Configuration MQTT
BROKER_ADDRESS = "localhost"  # Pour tests locaux sur Windows
BROKER_PORT = 1890 
TOPIC_SENSOR = "iot/sensor/temperature"

# Configuration du capteur
SENSOR_MEAN = 20
SENSOR_STD_DEV = 5

# Configuration du processus de Poisson
LAMBDA_RATE = 10  # lambda: nombre moyen de messages par seconde
NUM_MESSAGES = 100


def next_time_interval(lmbda):
    """
    Calcule le prochain intervalle de temps selon une distribution exponentielle
    (pour un processus de Poisson)
    
    Args:
        lmbda: Taux d'arrivée (lambda) en messages par seconde
        
    Returns:
        float: Intervalle de temps en secondes
    """
    n = random.random()
    inter_event_time = -math.log(1.0 - n) / lmbda
    return inter_event_time


def on_connect(client, userdata, flags, rc, properties=None):
    """Callback appelé lors de la connexion au broker"""
    if rc == 0:
        print("✓ Connecté au broker MQTT avec succès")
    else:
        print(f"✗ Échec de connexion, code: {rc}")


def publish_poisson_sensor_data(client, lmbda, num_messages, simulator):
    """
    Publie des données de capteur avec des arrivées Poissoniennes
    
    Args:
        client: Client MQTT
        lmbda: Taux d'arrivée moyen (messages par seconde)
        num_messages: Nombre total de messages à publier
        simulator: Instance du simulateur de capteur
    """
    total_time = 0
    
    print(f"\n📡 Publication avec processus de Poisson")
    print(f"   Lambda (λ): {lmbda} messages/seconde")
    print(f"   Nombre de messages: {num_messages}")
    print(f"   Intervalle moyen: {1/lmbda:.3f} secondes\n")
    
    for i in range(num_messages):
        # Calculer l'intervalle de temps aléatoire
        interval = next_time_interval(lmbda)
        
        # Attendre
        time.sleep(interval)
        total_time += interval
        
        # Générer une nouvelle valeur du capteur
        value = simulator.calculate_next_value()
        
        # Créer le message JSON
        message = {
            "sensor_id": "temp_sensor_01",
            "timestamp": time.time(),
            "value": round(value, 2),
            "unit": "celsius",
            "sequence": i,
            "interval": round(interval, 4)
        }
        
        # Publier le message
        json_message = json.dumps(message)
        result = client.publish(TOPIC_SENSOR, json_message, qos=1)
        
        print(f"[{i+1:3d}/{num_messages}] t={total_time:7.3f}s | "
              f"Δt={interval:.4f}s | Valeur: {value:.2f}°C")
    
    print(f"\n✓ Publication terminée")
    print(f"   Temps total: {total_time:.2f} secondes")
    print(f"   Taux réel: {num_messages/total_time:.2f} messages/seconde")
    print(f"   Intervalle moyen réel: {total_time/num_messages:.4f} secondes")


def main():
    """Fonction principale"""
    # Créer le client MQTT
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "PoissonPublisher")
    client.on_connect = on_connect
    
    # Connexion au broker
    try:
        print(f"Connexion au broker {BROKER_ADDRESS}:{BROKER_PORT}...")
        client.connect(BROKER_ADDRESS, BROKER_PORT, 60)
        client.loop_start()
        time.sleep(2)  # Attendre la connexion
    except Exception as e:
        print(f"Erreur de connexion: {e}")
        return
    
    # Créer le simulateur de capteur
    sim = Simulator(seed=12345, mean=SENSOR_MEAN, standard_deviation=SENSOR_STD_DEV)
    
    # Publier avec processus de Poisson
    publish_poisson_sensor_data(client, LAMBDA_RATE, NUM_MESSAGES, sim)
    
    # Déconnexion
    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    main()