import paho.mqtt.client as mqtt
import matplotlib.pyplot as plt
import matplotlib.animation as animation
import json
from collections import deque
import time

# Configuration MQTT - Écouter les deux brokers
EDGE_BROKER = "localhost"
EDGE_PORT = 1890  # Port du broker Edge (données originales)
CLOUD_BROKER = "localhost"
CLOUD_PORT = 1891  # Port du broker Cloud (données réduites)

TOPIC_SENSOR = "iot/sensor/temperature"  # Données originales
TOPIC_CLOUD = "iot/cloud/temperature"    # Données réduites

# Configuration de l'affichage
MAX_POINTS_SENSOR = 200  # Plus de points pour les données originales
MAX_POINTS_CLOUD = 50    # Moins de points pour les données réduites

# Buffers pour les données
sensor_data = deque(maxlen=MAX_POINTS_SENSOR)
sensor_times = deque(maxlen=MAX_POINTS_SENSOR)
cloud_data = deque(maxlen=MAX_POINTS_CLOUD)
cloud_times = deque(maxlen=MAX_POINTS_CLOUD)

# Variables pour les statistiques
start_time = None
sensor_count = 0
cloud_count = 0


def on_connect_edge(client, userdata, flags, rc, properties=None):
    """Callback de connexion au broker Edge"""
    if rc == 0:
        print("✓ Connecté au broker Edge")
        client.subscribe(TOPIC_SENSOR)
        print(f"  Abonné au topic: {TOPIC_SENSOR}")
    else:
        print(f"✗ Échec de connexion Edge, code: {rc}")


def on_connect_cloud(client, userdata, flags, rc, properties=None):
    """Callback de connexion au broker Cloud"""
    if rc == 0:
        print("✓ Connecté au broker Cloud")
        client.subscribe(TOPIC_CLOUD)
        print(f"  Abonné au topic: {TOPIC_CLOUD}")
    else:
        print(f"✗ Échec de connexion Cloud, code: {rc}")


def on_message_edge(client, userdata, msg):
    """Callback pour les messages du capteur (Edge)"""
    global start_time, sensor_count
    
    if start_time is None:
        start_time = time.time()
        print("\n⏱️  Chronométrage démarré!")
    
    try:
        payload = json.loads(msg.payload.decode())
        value = payload.get("value")
        timestamp = payload.get("timestamp")
        
        if value is not None:
            sensor_data.append(value)
            sensor_times.append(time.time() - start_time)
            sensor_count += 1
            
            # Afficher seulement 1 message sur 10
            if sensor_count % 10 == 0:
                print(f"📡 Capteur [{sensor_count}]: {value:.2f}°C | Buffer: {len(sensor_data)} points")
        else:
            print(f"⚠️  Message Edge sans 'value': {payload}")
                
    except json.JSONDecodeError as e:
        print(f"❌ Erreur JSON Edge: {e} | Payload: {msg.payload.decode()[:50]}")
    except Exception as e:
        print(f"❌ Erreur traitement Edge: {e}")


def on_message_cloud(client, userdata, msg):
    """Callback pour les messages du Cloud"""
    global start_time, cloud_count
    
    if start_time is None:
        start_time = time.time()
        print("\n⏱️  Chronométrage démarré!")
    
    try:
        payload = json.loads(msg.payload.decode())
        value = payload.get("mean_value", payload.get("value"))
        num_samples = payload.get("num_samples", 1)
        
        if value is not None:
            cloud_data.append(value)
            cloud_times.append(time.time() - start_time)
            cloud_count += 1
            
            print(f"☁️  Cloud [{cloud_count}]: {value:.2f}°C ({num_samples} échantillons) | Buffer: {len(cloud_data)} points")
        else:
            print(f"⚠️  Message Cloud sans 'mean_value' ou 'value': {payload}")
                
    except json.JSONDecodeError as e:
        print(f"❌ Erreur JSON Cloud: {e} | Payload: {msg.payload.decode()[:50]}")
    except Exception as e:
        print(f"❌ Erreur traitement Cloud: {e}")


def update_plot(frame):
    """Fonction appelée périodiquement pour mettre à jour le graphique"""
    plt.clf()
    
    # Vérifier qu'on a des données
    has_sensor = len(sensor_data) > 0
    has_cloud = len(cloud_data) > 0
    
    if not has_sensor and not has_cloud:
        # Afficher un message d'attente avec plus d'infos
        elapsed = time.time() - start_time if start_time else 0
        plt.text(0.5, 0.5, 
                f'🔄 En attente de données...\n\n'
                f'Temps écoulé: {elapsed:.1f}s\n\n'
                f'Vérifiez que les applications sont lancées:\n'
                f'  1. mosquitto -p 1890 -v (Edge)\n'
                f'  2. mosquitto -p 1891 -v (Cloud)\n'
                f'  3. python edge_filter_simple.py\n'
                f'  4. python mqtt_publisher.py\n\n'
                f'Messages reçus: Capteur={sensor_count}, Cloud={cloud_count}',
                ha='center', va='center', fontsize=11, family='monospace',
                bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
        plt.xlim(0, 1)
        plt.ylim(0, 1)
        plt.axis('off')
        return
    
    # Graphique 1: Comparaison temporelle
    ax1 = plt.subplot(3, 1, 1)
    
    if has_sensor:
        ax1.plot(list(sensor_times), list(sensor_data), 
                'b-', linewidth=0.8, alpha=0.7, label='Données capteur (originales)')
    
    if has_cloud:
        ax1.plot(list(cloud_times), list(cloud_data), 
                'ro-', linewidth=2, markersize=6, label='Données Cloud (réduites)')
    
    ax1.set_xlabel('Temps (s)')
    ax1.set_ylabel('Température (°C)')
    ax1.set_title(f'Comparaison: Données Originales vs Données Réduites (temps réel) - {sensor_count} capteur, {cloud_count} cloud')
    ax1.grid(True, alpha=0.3)
    ax1.legend()
    
    # Graphique 2: Superposition sur indices
    ax2 = plt.subplot(3, 1, 2)
    
    if has_sensor:
        ax2.plot(list(sensor_data), 'b-', linewidth=0.8, alpha=0.6, 
                label=f'Capteur ({len(sensor_data)} points)')
    
    if has_cloud and has_sensor and len(sensor_data) > 0:
        # Interpoler pour afficher au même échelle
        cloud_indices = [i * (len(sensor_data) / len(cloud_data)) 
                        for i in range(len(cloud_data))]
        ax2.plot(cloud_indices, list(cloud_data), 
                'ro-', linewidth=2, markersize=6, 
                label=f'Cloud ({len(cloud_data)} points)')
    elif has_cloud:
        ax2.plot(list(cloud_data), 
                'ro-', linewidth=2, markersize=6, 
                label=f'Cloud ({len(cloud_data)} points)')
    
    ax2.set_xlabel('Échantillon')
    ax2.set_ylabel('Température (°C)')
    ax2.set_title('Superposition des données (échelle commune)')
    ax2.grid(True, alpha=0.3)
    ax2.legend()
    
    # Graphique 3: Statistiques de réduction
    ax3 = plt.subplot(3, 1, 3)
    
    if start_time and sensor_count > 0 and cloud_count > 0:
        elapsed = time.time() - start_time
        sensor_rate = sensor_count / elapsed if elapsed > 0 else 0
        cloud_rate = cloud_count / elapsed if elapsed > 0 else 0
        reduction_ratio = sensor_count / cloud_count if cloud_count > 0 else 0
        bandwidth_saved = (1 - cloud_count / sensor_count) * 100 if sensor_count > 0 else 0
        
        # Graphique en barres
        categories = ['Capteur\n(Edge)', 'Cloud\n(Réduit)']
        values = [sensor_count, cloud_count]
        colors = ['blue', 'red']
        
        bars = ax3.bar(categories, values, color=colors, alpha=0.6)
        
        # Ajouter les valeurs sur les barres
        for bar, val in zip(bars, values):
            height = bar.get_height()
            ax3.text(bar.get_x() + bar.get_width()/2., height,
                    f'{val} msg',
                    ha='center', va='bottom', fontweight='bold')
        
        ax3.set_ylabel('Nombre de messages')
        ax3.set_title('Statistiques de réduction')
        ax3.grid(True, alpha=0.3, axis='y')
        
        # Statistiques détaillées
        stats_text = (
            f'Taux Edge: {sensor_rate:.2f} msg/s | Taux Cloud: {cloud_rate:.2f} msg/s\n'
            f'Réduction: {reduction_ratio:.1f}:1 | Économie bande: {bandwidth_saved:.1f}%'
        )
        
        plt.figtext(0.5, 0.02, stats_text, fontsize=10, ha='center',
                   bbox=dict(boxstyle='round', facecolor='lightyellow', alpha=0.8))
    elif sensor_count > 0 or cloud_count > 0:
        # Afficher au moins ce qu'on a
        ax3.text(0.5, 0.5, 
                f'⏳ Collecte de données en cours...\n\n'
                f'Capteur: {sensor_count} messages\n'
                f'Cloud: {cloud_count} messages\n\n'
                f'Attendez quelques secondes pour voir les statistiques',
                ha='center', va='center', fontsize=12,
                bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.5))
        ax3.set_xlim(0, 1)
        ax3.set_ylim(0, 1)
        ax3.axis('off')


def main():
    """Fonction principale"""
    print("=" * 70)
    print("APPLICATION CLOUD - COMPARAISON DONNÉES ORIGINALES VS RÉDUITES")
    print("=" * 70)
    print()
    
    # Client pour le broker Edge (données originales)
    edge_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "CloudViz_Edge")
    edge_client.on_connect = on_connect_edge
    edge_client.on_message = on_message_edge
    
    # Client pour le broker Cloud (données réduites)
    cloud_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, "CloudViz_Cloud")
    cloud_client.on_connect = on_connect_cloud
    cloud_client.on_message = on_message_cloud
    
    try:
        # Connexion aux deux brokers
        print(f"1. Connexion au broker Edge ({EDGE_BROKER}:{EDGE_PORT})...")
        edge_client.connect(EDGE_BROKER, EDGE_PORT, 60)
        
        print(f"2. Connexion au broker Cloud ({CLOUD_BROKER}:{CLOUD_PORT})...")
        cloud_client.connect(CLOUD_BROKER, CLOUD_PORT, 60)
        
        print("\n✓ Connexions établies")
        
        # Démarrer les boucles
        edge_client.loop_start()
        cloud_client.loop_start()
        
        print("\n✓ Application Cloud en cours d'exécution")
        print("  Le graphique va s'ouvrir dans une fenêtre séparée")
        print("  Fermez la fenêtre pour arrêter l'application\n")
        
        # Attendre un peu pour recevoir des données
        time.sleep(2)
        
        # Créer la figure matplotlib
        fig = plt.figure(figsize=(14, 12))
        
        # Animation qui met à jour le graphique toutes les secondes
        # cache_frame_data=False pour éviter le warning
        ani = animation.FuncAnimation(fig, update_plot, interval=1000, 
                                     cache_frame_data=False)
        
        plt.tight_layout()
        plt.show()
        
    except KeyboardInterrupt:
        print("\n\n⏹️  Arrêt de l'application...")
        
    except Exception as e:
        print(f"\n✗ Erreur: {e}")
        import traceback
        traceback.print_exc()
        
    finally:
        edge_client.loop_stop()
        cloud_client.loop_stop()
        edge_client.disconnect()
        cloud_client.disconnect()
        print("✓ Déconnexions terminées")


if __name__ == "__main__":
    main()