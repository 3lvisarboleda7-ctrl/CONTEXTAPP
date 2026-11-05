"""Los 6 algoritmos (PLAN §9.3), con una sola interfaz: `ajustar(X, y)` y `puntaje(X)`.

El puntaje crece con la probabilidad de que quien usa el celular NO sea el
dueño, en todos, para que los umbrales y las métricas no dependan del algoritmo.

- Supervisados (los exige el curso): aprenden dueño vs. impostores cruzados.
- Una clase (los realistas: en producción no hay datos del ladrón): aprenden
  solo con las filas del dueño (`y == 0`) e ignoran las demás.

El escalado va dentro de cada modelo y se ajusta con lo que recibe `ajustar`,
que es solo el entrenamiento (PLAN §9.5).
"""

from dataclasses import dataclass, field

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

SEMILLA = 0

SUPERVISADOS = ("regresion_logistica", "arbol", "bosque", "mlp")
UNA_CLASE = ("knn", "isolation_forest", "autoencoder")
ALGORITMOS = SUPERVISADOS + UNA_CLASE


def _clasificador(nombre: str):
    match nombre:
        case "regresion_logistica":
            return LogisticRegression(max_iter=2000, class_weight="balanced")
        case "arbol":
            return DecisionTreeClassifier(
                max_depth=8, min_samples_leaf=5, class_weight="balanced", random_state=SEMILLA
            )
        case "bosque":
            # Limitado para caber en la meta de 5 MiB (PLAN §9.8): con 200 árboles sin tope de
            # profundidad pesaba de 17 a 31 MiB y `exportar` lo rechazaba. Con datos inventados el
            # AUC no cambió; en dev, con un solo dueño, LTM bajó de 0,91 a 0,86 y LT quedó igual.
            # Volver a compararlo al congelar el dataset (docs/HALLAZGOS.md).
            return RandomForestClassifier(
                n_estimators=100,
                max_depth=12,
                min_samples_leaf=5,
                class_weight="balanced",
                n_jobs=-1,
                random_state=SEMILLA,
            )
        case "mlp":
            # Sin parada temprana: con las pocas semanas de un participante, el 10 % que
            # aparta para decidir cuándo parar es tan chico que corta casi al empezar.
            return MLPClassifier(
                hidden_layer_sizes=(32, 16), alpha=1e-3, max_iter=1000, random_state=SEMILLA
            )
    raise ValueError(f"algoritmo supervisado desconocido: {nombre}")


@dataclass
class Supervisado:
    nombre: str
    familia: str = "supervisado"
    tuberia: Pipeline | None = field(default=None, repr=False)

    def ajustar(self, X: np.ndarray, y: np.ndarray) -> "Supervisado":
        if len(np.unique(y)) < 2:
            raise ValueError(
                f"{self.nombre} necesita filas del dueño y de impostores para entrenar"
            )
        self.tuberia = make_pipeline(StandardScaler(), _clasificador(self.nombre)).fit(X, y)
        return self

    def puntaje(self, X: np.ndarray) -> np.ndarray:
        return self.tuberia.predict_proba(X)[:, 1]


def _del_dueno(X: np.ndarray, y: np.ndarray | None) -> np.ndarray:
    propios = X if y is None else X[np.asarray(y) == 0]
    if len(propios) == 0:
        raise ValueError("no hay filas del dueño para entrenar un modelo de una clase")
    return propios


@dataclass
class KVecinos:
    """Distancia media a los k vecinos del dueño más cercanos."""

    k: int = 5
    nombre: str = "knn"
    familia: str = "una_clase"

    def ajustar(self, X: np.ndarray, y: np.ndarray | None = None) -> "KVecinos":
        propios = _del_dueno(X, y)
        self.escala = StandardScaler().fit(propios)
        self.k_real = min(self.k, len(propios))
        self.vecinos = NearestNeighbors(n_neighbors=self.k_real).fit(self.escala.transform(propios))
        return self

    def puntaje(self, X: np.ndarray) -> np.ndarray:
        # El puntaje se calcula en doble precisión, incluso si Android entrega float32.
        consulta = np.asarray(X, dtype=np.float64)
        distancias, _ = self.vecinos.kneighbors(self.escala.transform(consulta))
        return distancias.mean(axis=1)


@dataclass
class BosqueAislamiento:
    nombre: str = "isolation_forest"
    familia: str = "una_clase"

    def ajustar(self, X: np.ndarray, y: np.ndarray | None = None) -> "BosqueAislamiento":
        propios = _del_dueno(X, y)
        self.tuberia = make_pipeline(
            StandardScaler(), IsolationForest(n_estimators=200, random_state=SEMILLA)
        ).fit(propios)
        return self

    def puntaje(self, X: np.ndarray) -> np.ndarray:
        return -self.tuberia.score_samples(X)


@dataclass
class Autoencoder:
    """Error de reconstrucción: lo que el dueño no hace se reconstruye peor."""

    oculta: int = 16
    cuello: int = 8
    epocas: int = 300
    nombre: str = "autoencoder"
    familia: str = "una_clase"

    def ajustar(self, X: np.ndarray, y: np.ndarray | None = None) -> "Autoencoder":
        import torch

        propios = _del_dueno(X, y)
        self.escala = StandardScaler().fit(propios)
        torch.manual_seed(SEMILLA)
        d = propios.shape[1]
        self.red = torch.nn.Sequential(
            torch.nn.Linear(d, self.oculta),
            torch.nn.ReLU(),
            torch.nn.Linear(self.oculta, self.cuello),
            torch.nn.ReLU(),
            torch.nn.Linear(self.cuello, self.oculta),
            torch.nn.ReLU(),
            torch.nn.Linear(self.oculta, d),
        )
        datos = torch.tensor(self.escala.transform(propios), dtype=torch.float32)
        optimizador = torch.optim.Adam(self.red.parameters(), lr=1e-3, weight_decay=1e-5)
        self.red.train()
        for _ in range(self.epocas):
            optimizador.zero_grad()
            perdida = torch.nn.functional.mse_loss(self.red(datos), datos)
            perdida.backward()
            optimizador.step()
        self.red.eval()
        return self

    def puntaje(self, X: np.ndarray) -> np.ndarray:
        import torch

        with torch.no_grad():
            datos = torch.tensor(self.escala.transform(X), dtype=torch.float32)
            return ((self.red(datos) - datos) ** 2).mean(dim=1).numpy().astype(float)


def crear(nombre: str):
    if nombre in SUPERVISADOS:
        return Supervisado(nombre)
    match nombre:
        case "knn":
            return KVecinos()
        case "isolation_forest":
            return BosqueAislamiento()
        case "autoencoder":
            return Autoencoder()
    raise ValueError(f"algoritmo desconocido: {nombre}")
