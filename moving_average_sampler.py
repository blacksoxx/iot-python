import paho.mqtt.client as mqtt
import time
import json
import threading
from collections import deque

# Configuration MQTT - Edge (Raspberry)
EDGE_BROKER = "localhost"
EDGE_PORT = 1890
TOPIC_FROM_SENSOR = "iot/sensor/temperature"

# Configuration MQTT - Cloud (PC)
CLOUD_BROKER = "localhost"  # Remplacer par l'IP de votre PC
CLOUD_PORT = 1891
TOPIC_TO_CLOUD = "iot/cloud/temperature"

# Configuration du filtrage
SAMPLING_PERIOD = 5  # Période d'échantillonnage en secondes
WINDOW_SIZE = 5  # Taille de la fenêtre glissante (M = window_size/2)

# Variables globales
data_buffer = []  # Buffer pour stocker les données reçues
buffer_lock = threading.Lock()


def calculate_moving_average(data_list, window_size):
    """
    Calcule la moyenne mobile (moving average) avec une fenêtre glissante
    
    Args:
        data_list: Liste des valeurs
        window_size: Taille de la fenêtre
        
    Returns:
        list: Liste des moyennes mobiles
    """
    if len(data_list) < window_size:
        # Si pas assez de données, retourner la moyenne simple
        return [sum(data_list) / len(data_list)]
    
    moving_averages = []
    
    # Parcourir la liste avec une fenêtre glissante
    for i in range(len(data_list) - window_size + 1):
        # Extraire la fenêtre
        window = data_list[i:i + window_size]
        
        # Calculer la moyenne de la fenêtre
        window_average = sum(window) / window_size
        moving_averages.append(window_average)
    
    return moving_averages


def calculate_centered_moving_average(data_list, m):
    """
    Calcule la moyenne mobile centrée
    Formule: x̄ᵢ = (1/(2M+1)) * Σ(xᵢ₊ⱼ) pour j de -M à +M
    
    Args:
        data_list: Liste des valeurs
        m: Demi-taille de la fenêtre (M dans la formule)
        
    Returns:
        list: Liste des moyennes mobiles centrées avec leurs indices
    """
    n = len(data_list)
    centered_averages = []
    
    # Pour chaque point où on peut centrer une fenêtre
    for i in range(m, n - m):
        # Extraire la fenêtre centrée sur i
        window = data_list[i - m:i + m + 1]
        
        # Calculer la moyenne
        avg = sum(window) / len(window)
        centered_averages.append({
            'index': i,
            'value': avg
        })
    
    return centered_averages


def on_connect_edge(client, userdata, flags, rc, properties=None):
    """Callback de connexion au broker Edge"""
    if rc == 0:
        print("✓ Connecté au broker Edge (Raspberry)")
        client.subscribe(TOPIC_FROM_SENSOR)
        print(f"  Abonné au topic: {TOPIC_FROM_SENSOR}")
    else:
        print(f"✗ Échec de connexion Edge, code: {rc}")


def on_message(client, userdata, msg):
    """
    Callback appelé à la réception d'un message du capteur
    Ajoute les données au buffer
    """
    try:
        payload = json.loads(msg.payload.decode())
        value = payload.get("value")
        timestamp = payload.get("timestamp")
        
        # Ajouter au buffer de manière thread-safe
        with buffer_lock:
            data_buffer.append({
                "value": value,
                "timestamp": timestamp
            })
        
        print(f"📥 Reçu: {value:.2f}°C | Buffer size: {len(data_buffer)}")
        
    except Exception as e:
        print(f"Erreur lors du traitement du message: {e}")


def process_and_forward_with_moving_average(cloud_client):
    """
    Thread qui traite périodiquement les données avec Moving Average
    et les envoie vers le cloud
    """
    print(f"\n🔄 Démarrage du traitement avec Moving Average")
    print(f"   Période: {SAMPLING_PERIOD}s")
    print(f"   Taille de fenêtre: {WINDOW_SIZE}\n")
    
    while True:
        time.sleep(SAMPLING_PERIOD)
        
        with buffer_lock:
            if len(data_buffer) < WINDOW_SIZE:
                print(f"⚠️  Buffer insuffisant ({len(data_buffer)} < {WINDOW_SIZE}), "
                      f"attente de plus de données...")
                continue
            
            # Extraire les valeurs
            values = [data["value"] for data in data_buffer]
            timestamps = [data["timestamp"] for data in data_buffer]
            
            # Calculer le Moving Average
            moving_averages = calculate_moving_average(values, WINDOW_SIZE)
            
            # Prendre la dernière valeur du moving average (la plus récente)
            if moving_averages:
                ma_value = moving_averages[-1]
            else:
                ma_value = sum(values) / len(values)
            
            # Statistiques
            num_samples = len(data_buffer)
            simple_mean = sum(values) / len(values)
            
            # Vider le buffer
            data_buffer.clear()
        
        # Créer le message agrégé pour le cloud
        aggregated_message = {
            "sensor_id": "temp_sensor_01",
            "timestamp": timestamps[-1],  # Timestamp le plus récent
            "mean_value": round(ma_value, 2),
            "simple_mean": round(simple_mean, 2),
            "num_samples": num_samples,
            "unit": "celsius",
            "aggregation": "moving_average",
            "window_size": WINDOW_SIZE
        }
        
        # Envoyer vers le cloud
        json_message = json.dumps(aggregated_message)
        cloud_client.publish(TOPIC_TO_CLOUD, json_message, qos=1)
        
        print(f"\n📤 Envoyé au cloud:")
        print(f"   Moving Average: {ma_value:.2f}°C")
        print(f"   Moyenne simple: {simple_mean:.2f}°C")
        print(f"   Différence: {abs(ma_value - simple_mean):.2f}°C")
        print(f"   Échantillons: {num_samples}")
        print(f"   Réduction: {num_samples}:1\n")


def main():
    """Fonction principale de l'application Edge avec Moving Average"""
    print("=" * 70)
    print("APPLICATION EDGE - FILTRAGE AVEC MOVING AVERAGE")
    print("=" * 70)
    
    # Client MQTT pour recevoir du capteur (Edge broker)
    edge_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "EdgeReceiverMA")
    edge_client.on_connect = on_connect_edge
    edge_client.on_message = on_message
    
    # Client MQTT pour envoyer vers le cloud
    cloud_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "EdgeToCloudMA")
    
    try:
        # Connexion au broker Edge
        print(f"\n1. Connexion au broker Edge ({EDGE_BROKER})...")
        edge_client.connect(EDGE_BROKER, EDGE_PORT, 60)
        
        # Connexion au broker Cloud
        print(f"2. Connexion au broker Cloud ({CLOUD_BROKER})...")
        cloud_client.connect(CLOUD_BROKER, CLOUD_PORT, 60)
        
        print("✓ Connexions établies\n")
        
        # Démarrer les boucles MQTT
        edge_client.loop_start()
        cloud_client.loop_start()
        
        # Démarrer le thread de traitement périodique avec Moving Average
        processing_thread = threading.Thread(
            target=process_and_forward_with_moving_average,
            args=(cloud_client,),
            daemon=True
        )
        processing_thread.start()
        
        print("✓ Application Edge avec Moving Average en cours d'exécution...")
        print("  Appuyez sur Ctrl+C pour arrêter\n")
        
        # Maintenir le programme en vie
        while True:
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Arrêt de l'application Edge...")
        
    except Exception as e:
        print(f"\n✗ Erreur: {e}")
        
    finally:
        edge_client.loop_stop()
        cloud_client.loop_stop()
        edge_client.disconnect()
        cloud_client.disconnect()
        print("✓ Déconnexion terminée")


if __name__ == "__main__":
    main()