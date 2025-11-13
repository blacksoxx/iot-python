# SENSOR SIMULATOR
import random
import math
import matplotlib.pyplot as plt
class Simulator:
    def __init__(self, seed, mean, standard_deviation):
        """
        Initialise le simulateur de capteur
        
        Args:
            seed: Graine pour le générateur aléatoire
            mean: Valeur moyenne des données
            standard_deviation: Écart-type des données
        """
        random.seed(seed)
        self._mean = mean
        self._standard_deviation = abs(standard_deviation)
        
        # Facteur de pas pour les changements de valeur
        self._step_size_factor = self._standard_deviation / 10
        
        # Valeur initiale légèrement différente de la moyenne
        self._value = self._mean - random.random()
        
        # Facteurs pour augmenter ou diminuer la valeur
        self._factors = [-1, 1]
    
    def calculate_next_value(self):
        """
        Calcule la prochaine valeur du capteur
        
        Returns:
            float: La nouvelle valeur simulée
        """
        # Calculer le changement de valeur
        value_change = random.random() * self._step_size_factor
        
        # Décider si on augmente ou diminue
        factor = self._factors[self._decide_factor()]
        
        # Appliquer le changement
        self._value += value_change * factor
        
        return self._value
    
    def _decide_factor(self):
        """
        Décide si la valeur doit augmenter ou diminuer
        en fonction de la distance à la moyenne
        
        Returns:
            int: Index du facteur (0 ou 1)
        """
        # Calculer la distance par rapport à la moyenne
        if self._value > self._mean:
            distance = self._value - self._mean
            continue_direction = 1
            change_direction = 0
        else:
            distance = self._mean - self._value
            continue_direction = 0
            change_direction = 1
        
        # Calculer la probabilité de continuer dans la même direction
        chance = (self._standard_deviation / 2) - (distance / 50)
        random_value = random.random() * self._standard_deviation
        
        # Décider de la direction
        if random_value < chance:
            return continue_direction
        else:
            return change_direction
    
    def generate_dataset(self, num_samples):
        """
        Génère un ensemble de données
        
        Args:
            num_samples: Nombre d'échantillons à générer
            
        Returns:
            list: Liste des valeurs générées
        """
        dataset = []
        for _ in range(num_samples):
            dataset.append(self.calculate_next_value())
        return dataset


def plot_dataset(dataset, title="Données du capteur simulé"):
    """
    Affiche le graphique du dataset
    
    Args:
        dataset: Liste des valeurs à afficher
        title: Titre du graphique
    """
    plt.figure(figsize=(12, 6))
    plt.plot(range(len(dataset)), dataset, linewidth=0.8)
    plt.xlabel('Échantillon')
    plt.ylabel('Valeur')
    plt.title(title)
    plt.grid(True, alpha=0.3)
    plt.show()


# Test du simulateur
if __name__ == "__main__":
    # Créer le simulateur (température en °C par exemple)
    sim = Simulator(seed=12345, mean=20, standard_deviation=5)
    
    # Générer un dataset
    num_samples = 1000
    dataset = sim.generate_dataset(num_samples)
    
    # Afficher les statistiques
    print(f"Nombre d'échantillons: {len(dataset)}")
    print(f"Moyenne: {sum(dataset)/len(dataset):.2f}")
    print(f"Min: {min(dataset):.2f}")
    print(f"Max: {max(dataset):.2f}")
    print(f"Premiers 10 échantillons: {[round(x, 2) for x in dataset[:10]]}")
    
    # Afficher le graphique
    plot_dataset(dataset)