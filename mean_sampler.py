import paho.mqtt.client as mqtt
import time
import json
import threading

# Configuration MQTT - Edge (Raspberry)
EDGE_BROKER = "localhost"  # Sur le Raspberry
EDGE_PORT = 1890  # Port du broker Edge
TOPIC_FROM_SENSOR = "iot/sensor/temperature"

# Configuration MQTT - Cloud (PC)
CLOUD_BROKER = "localhost"  # Remplacer par l'IP de votre PC
CLOUD_PORT = 1891  # Port du broker Cloud
TOPIC_TO_CLOUD = "iot/cloud/temperature"

# Configuration du filtrage
SAMPLING_PERIOD = 5  # Période d'échantillonnage en secondes

# Variables globales
data_buffer = []  # Buffer pour stocker les données reçues
buffer_lock = threading.Lock()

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
        # Décoder le message JSON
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


def process_and_forward(cloud_client):
    """
    Thread qui traite périodiquement les données et les envoie vers le cloud
    Calcule la moyenne des données dans le buffer et vide le buffer
    """
    print(f"\n🔄 Démarrage du traitement périodique (période: {SAMPLING_PERIOD}s)\n")
    
    while True:
        time.sleep(SAMPLING_PERIOD)
        
        with buffer_lock:
            if len(data_buffer) == 0:
                print("⚠️  Buffer vide, aucune donnée à envoyer")
                continue
            
            # Calculer la moyenne
            values = [data["value"] for data in data_buffer]
            mean_value = sum(values) / len(values)
            
            # Timestamp moyen
            timestamps = [data["timestamp"] for data in data_buffer]
            mean_timestamp = sum(timestamps) / len(timestamps)
            
            # Nombre de données agrégées
            num_samples = len(data_buffer)
            
            # Vider le buffer
            data_buffer.clear()
        
        # Créer le message agrégé pour le cloud
        aggregated_message = {
            "sensor_id": "temp_sensor_01",
            "timestamp": mean_timestamp,
            "mean_value": round(mean_value, 2),
            "num_samples": num_samples,
            "unit": "celsius",
            "aggregation": "simple_mean"
        }
        
        # Envoyer vers le cloud
        json_message = json.dumps(aggregated_message)
        cloud_client.publish(TOPIC_TO_CLOUD, json_message, qos=1)
        
        print(f"\n📤 Envoyé au cloud: {mean_value:.2f}°C "
              f"(moyenne de {num_samples} échantillons)")
        print(f"   Réduction: {num_samples} messages → 1 message "
              f"(ratio: {num_samples}:1)\n")


def main():
    """Fonction principale de l'application Edge"""
    print("=" * 60)
    print("APPLICATION EDGE - FILTRAGE ET RÉDUCTION DE DONNÉES")
    print("=" * 60)
    
    # Client MQTT pour recevoir du capteur (Edge broker)
    edge_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "EdgeReceiver")
    edge_client.on_connect = on_connect_edge
    edge_client.on_message = on_message
    
    # Client MQTT pour envoyer vers le cloud
    cloud_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "EdgeToCloud")
    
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
        
        # Démarrer le thread de traitement périodique
        processing_thread = threading.Thread(
            target=process_and_forward,
            args=(cloud_client,),
            daemon=True
        )
        processing_thread.start()
        
        print("✓ Application Edge en cours d'exécution...")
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